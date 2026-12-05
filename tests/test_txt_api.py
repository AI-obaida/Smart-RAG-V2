import io
import json
from unittest.mock import Mock, patch
from urllib.error import URLError

import pytest

from app import create_app
from app.endpoints.txt import get_txt_engine
from app.services.txt.rag import TxtAnswerGenerator, TxtRAGService


@pytest.fixture
def client():
    app = create_app(test_config={"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()


QUESTION = "What is Deep Learning?"


def test_unified_home(client):
    html = client.get("/").get_data(as_text=True)
    for fragment in ("pdfPanel", "txtPanel", "/api/txt/", "/api/ask", "Search Top-5", "Ask with Top-3"):
        assert fragment in html


@pytest.mark.parametrize("path", ["/api/txt/search", "/api/txt/ask"])
@pytest.mark.parametrize("payload", [{}, [], {"question": ""}, {"question": 3}, {"question": "x"*2001}])
def test_invalid(client, path, payload):
    assert client.post(path, json=payload).status_code == 400


def test_invalid_content_type(client):
    assert client.post("/api/txt/search", data="hello").status_code == 415


def test_search_real_corpus_independent_of_database(client):
    with patch("app.endpoints.ask.get_embedding_model", side_effect=AssertionError("PDF dependency")):
        response = client.post("/api/txt/search", json={"question": QUESTION})
    assert response.status_code == 200
    data = response.get_json()
    assert [r["doc_id"] for r in data["results"]] == ["Doc_10", "Doc_11", "Doc_12", "Doc_25", "Doc_07"]
    assert data["results"][0]["source_urls"]
    assert all(r["score"] > 0 for r in data["results"])


def test_no_overlap_does_not_generate(client):
    with patch("app.services.txt.rag.TxtAnswerGenerator.generate") as gen:
        result = client.post("/api/txt/ask", json={"question": "zxqqqqzzxx"})
    assert result.status_code == 200
    assert result.get_json()["status"] == "no_context"
    gen.assert_not_called()


def test_arabic_translation(client):
    with patch("app.endpoints.txt.SearchQueryTranslator") as t:
        t.return_value.translate.return_value = QUESTION
        response = client.post("/api/txt/search", json={"question": "ما هو التعلم العميق؟"})
    assert response.status_code == 200
    assert response.get_json()["search_question"] == QUESTION


def test_ask_returns_verified_document_links(client):
    with (
        patch("app.services.txt.rag.TxtAnswerGenerator.generate", return_value=[
            {"fact": "Deep learning uses neural networks.", "doc_id": "Doc_10"},
            {"fact": "Incorrect claim", "doc_id": "Doc_11"},
            {"fact": "Not in top three", "doc_id": "Doc_25"},
        ]) as gen,
        patch("app.services.citation_entailment_validator.CitationEntailmentValidator.evaluate",
              side_effect=[{"verdict": "SUPPORTED"}, {"verdict": "INSUFFICIENT"}]),
        patch("app.services.question_relevance_guard.QuestionRelevanceGuard.evaluate",
              return_value={"verdict": "RELEVANT"}),
    ):
        response = client.post("/api/txt/ask", json={"question": QUESTION})
    assert response.status_code == 200
    result = response.get_json()
    assert result["context_doc_ids"] == ["Doc_10", "Doc_11", "Doc_12"]
    assert len(gen.call_args.args[1]) == 3
    assert result["status"] == "answered" and result["rejected_count"] == 2
    assert len(result["items"]) == 1
    assert result["items"][0]["doc_id"] == "Doc_10"
    assert result["items"][0]["source_urls"]
    assert "page_number" not in result["items"][0]


def test_relevance_guard_rejects(client):
    with (
        patch("app.services.txt.rag.TxtAnswerGenerator.generate", return_value=[
            {"fact": "Background", "doc_id": "Doc_10"}]),
        patch("app.services.citation_entailment_validator.CitationEntailmentValidator.evaluate", return_value={"verdict": "SUPPORTED"}),
        patch("app.services.question_relevance_guard.QuestionRelevanceGuard.evaluate", return_value={"verdict": "IRRELEVANT"}),
    ):
        data = client.post("/api/txt/ask", json={"question": QUESTION}).get_json()
    assert data["status"] == "no_supported_answer"
    assert data["items"] == []


def test_model_unavailable(client):
    with patch("app.services.txt.rag.TxtAnswerGenerator.generate", side_effect=URLError("private detail")):
        response = client.post("/api/txt/ask", json={"question": QUESTION})
    assert response.status_code == 503
    assert b"private detail" not in response.data


@pytest.mark.parametrize("items", [
    [{"fact": "claim", "doc_id": "Doc_30"}],
    [{"fact": "", "doc_id": "Doc_10"}],
    [{"fact": "claim", "doc_id": "Doc_10", "page_number": 1}],
    "invalid",
])
def test_generator_rejects_invalid_model_output(items):
    hits = get_txt_engine().search(QUESTION, k=3)
    raw = {"done_reason": "stop", "message": {"content": json.dumps({"items": items})}}
    with patch("app.services.txt.rag.urlopen", return_value=io.BytesIO(json.dumps(raw).encode())):
        with pytest.raises(ValueError):
            TxtAnswerGenerator().generate(QUESTION, hits)


def test_generator_valid_schema_and_payload():
    hits = get_txt_engine().search(QUESTION, k=3)
    items = [{"fact": "Deep learning uses neural networks.", "doc_id": "Doc_10"}]
    raw = {"done_reason": "stop", "message": {"content": json.dumps({"items": items})}}
    with patch("app.services.txt.rag.urlopen", return_value=io.BytesIO(json.dumps(raw).encode())) as call:
        assert TxtAnswerGenerator().generate(QUESTION, hits) == items
    payload = json.loads(call.call_args.args[0].data)
    assert payload["format"]["properties"]["items"]["items"]["properties"]["doc_id"]["enum"] == ["Doc_10", "Doc_11", "Doc_12"]


def test_zero_score_filter_preserves_engine():
    engine = Mock()
    engine.search.return_value = [{"score": 1}, {"score": 0}]
    assert TxtRAGService(engine).search("x")["results"] == [{"score": 1}]
    engine.search.assert_called_once_with("x", k=5)
