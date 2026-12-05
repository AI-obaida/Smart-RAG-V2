"""Regression coverage for observed live generation and translation failures."""
import io
import json
from unittest.mock import Mock, patch

import pytest

from app.services.citation_entailment_validator import CitationEntailmentValidator
from app.services.txt.rag import TxtAnswerGenerator, TxtRAGService
from app.endpoints.txt import get_txt_engine


@pytest.mark.parametrize("claim,source,expected", [
    ("نموذج التجميع المستخدم لتوليد الإجابات هو qwen2.5:3b.",
     "Answers are generated using qwen2.5:3b.", "INSUFFICIENT"),
    ("التعلم العميق أفضل من الروبوتات التقليدية.",
     "Deep learning can outperform traditional machine learning.", "INSUFFICIENT"),
    ("يستخدم النظام نموذج التجميع.",
     "The system uses a clustering model.", "SUPPORTED"),
    ("تستخدم المنصة الروبوتات.",
     "The platform uses robots.", "SUPPORTED"),
    ("يستخدم التطبيق PostgreSQL كقاعدة بيانات.",
     "The application uses PostgreSQL as its database.", "SUPPORTED"),
])
def test_explicit_technical_concepts_preserved(claim, source, expected):
    response = {"done_reason": "stop", "message": {"content": '{"verdict":"SUPPORTED"}'}}
    with patch("app.services.citation_entailment_validator.urllib.request.urlopen",
               return_value=io.BytesIO(json.dumps(response).encode())):
        result = CitationEntailmentValidator().evaluate(claim, source)
    assert result["verdict"] == expected
    assert result["verified"] is (expected == "SUPPORTED")


def test_translation_veto_does_not_override_explicit_contradiction():
    response = {"done_reason": "stop", "message": {"content": '{"verdict":"CONTRADICTED"}'}}
    with patch("app.services.citation_entailment_validator.urllib.request.urlopen",
               return_value=io.BytesIO(json.dumps(response).encode())):
        result = CitationEntailmentValidator().evaluate("تستخدم المنصة الروبوتات.", "The platform uses no automated devices.")
    assert result["verdict"] == "CONTRADICTED"


def test_retry_keeps_identical_context_and_validates_every_fact():
    question = "What is the purpose of training and testing datasets?"
    engine = get_txt_engine()
    generator = Mock(model="test-model")
    generator.generate.side_effect = [
        [{"fact": "Unrelated fact", "doc_id": "Doc_29"}],
        [{"fact": "The training set fits model parameters.", "doc_id": "Doc_29"},
         {"fact": "The testing set provides unbiased final evaluation.", "doc_id": "Doc_29"},
         {"fact": "Invented statement", "doc_id": "Doc_29"}],
    ]
    citation = Mock()
    citation.evaluate.side_effect = [
        {"verdict": "SUPPORTED"}, {"verdict": "SUPPORTED"},
        {"verdict": "SUPPORTED"}, {"verdict": "INSUFFICIENT"},
    ]
    relevance = Mock()
    relevance.evaluate.side_effect = [
        {"verdict": "IRRELEVANT"}, {"verdict": "RELEVANT"}, {"verdict": "RELEVANT"}
    ]
    result = TxtRAGService(engine, generator, citation, relevance).ask(question)
    assert result["status"] == "answered"
    assert result["context_doc_ids"] == ["Doc_29", "Doc_30", "Doc_27"]
    assert len(result["items"]) == 2
    assert result["rejected_count"] == 2
    first, second = generator.generate.call_args_list
    assert first.args == second.args
    assert second.kwargs == {"retry": True}
    assert citation.evaluate.call_count == 4
    assert relevance.evaluate.call_count == 3


def test_retry_is_bounded_and_fail_closed():
    generator = Mock(model="test-model")
    generator.generate.return_value = [{"fact": "Bad claim", "doc_id": "Doc_29"}]
    citation = Mock()
    citation.evaluate.return_value = {"verdict": "INSUFFICIENT"}
    relevance = Mock()
    result = TxtRAGService(get_txt_engine(), generator, citation, relevance).ask(
        "What is the purpose of training and testing datasets?")
    assert generator.generate.call_count == 2
    assert result["status"] == "no_supported_answer"
    assert result["items"] == []
    relevance.evaluate.assert_not_called()


def test_retry_prompt_prioritizes_direct_purpose():
    question = "What is the purpose of training and testing datasets?"
    hits = get_txt_engine().search(question, k=3)
    reply = {"done_reason": "stop", "message": {"content": '{"items":[]}'}}
    with patch("app.services.txt.rag.urlopen",
               return_value=io.BytesIO(json.dumps(reply).encode())) as call:
        assert TxtAnswerGenerator().generate(question, hits, retry=True) == []
    payload = json.loads(call.call_args.args[0].data)
    prompt = payload["messages"][0]["content"]
    assert "each requested" in prompt
    assert "not merely when" in prompt
    assert "previous attempt" in prompt


def test_incomplete_generation_retries_once_with_larger_budget():
    from app.services.txt.rag import IncompleteTxtResponse
    question = "What is the purpose of training and testing datasets?"
    hits = get_txt_engine().search(question, k=3)
    generator = TxtAnswerGenerator()
    response = {"done_reason": "length", "message": {"content": '{"items":['}}
    finished = {"done_reason": "stop", "message": {"content": json.dumps({"items": [
        {"fact": "The training set fits model parameters.", "doc_id": "Doc_29"},
        {"fact": "The testing set provides unbiased final evaluation.", "doc_id": "Doc_29"}]})}}
    citation = Mock()
    citation.evaluate.return_value = {"verdict": "SUPPORTED"}
    relevance = Mock()
    relevance.evaluate.return_value = {"verdict": "RELEVANT"}
    with patch("app.services.txt.rag.urlopen", side_effect=[
        io.BytesIO(json.dumps(response).encode()), io.BytesIO(json.dumps(finished).encode())
    ]) as call:
        result = TxtRAGService(get_txt_engine(), generator, citation, relevance).ask(question)
    assert result["status"] == "answered"
    assert len(result["items"]) == 2
    assert citation.evaluate.call_count == 2
    assert relevance.evaluate.call_count == 2
    first, second = [json.loads(c.args[0].data) for c in call.call_args_list]
    assert first["messages"][1] == second["messages"][1]
    assert second["options"]["num_predict"] > first["options"]["num_predict"]
    assert second["format"] == first["format"]


def test_incomplete_twice_never_accepts_partial_json():
    from app.services.txt.rag import IncompleteTxtResponse
    response = {"done_reason": "length", "message": {"content": '{"items":[]}' }}
    citation = Mock()
    with patch("app.services.txt.rag.urlopen", side_effect=[
        io.BytesIO(json.dumps(response).encode()), io.BytesIO(json.dumps(response).encode())
    ]) as call:
        with pytest.raises(IncompleteTxtResponse):
            TxtRAGService(get_txt_engine(), TxtAnswerGenerator(), citation, Mock()).ask(
                "What is Deep Learning?")
    assert call.call_count == 2
    citation.evaluate.assert_not_called()


def test_txt_model_selection_independent_of_pdf():
    from app import create_app
    from app.endpoints.txt import get_service
    app = create_app(test_config={"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                                  "RAG_GENERATION_MODEL": "qwen2.5:3b",
                                  "RAG_TXT_GENERATION_MODEL": "qwen2.5:7b"})
    with app.app_context():
        assert get_service(generate=True).generator.model == "qwen2.5:7b"
        assert app.config["RAG_GENERATION_MODEL"] == "qwen2.5:3b"


def test_incomplete_model_returns_safe_502():
    from app import create_app
    from app.services.txt.rag import IncompleteTxtResponse
    app = create_app(test_config={"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with patch("app.services.txt.rag.TxtAnswerGenerator.generate",
               side_effect=IncompleteTxtResponse("private detail")) as gen:
        response = app.test_client().post("/api/txt/ask", json={"question": "What is Deep Learning?"})
    assert response.status_code == 502
    assert b"private detail" not in response.data
    assert gen.call_count == 2
