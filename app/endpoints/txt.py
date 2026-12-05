"""Independent TXT API; no PDF upload, embedding model or database required."""
from functools import lru_cache
from pathlib import Path
from urllib.error import URLError

from flask import Blueprint, current_app, jsonify, request

from app.endpoints.ask import _thinking_options
from app.services.citation_entailment_validator import CitationEntailmentValidator
from app.services.question_relevance_guard import QuestionRelevanceGuard
from app.services.search_query_translator import SearchQueryTranslator
from app.services.txt.lexical_search import TxtSearchEngine, load_documents
from app.services.txt.rag import IncompleteTxtResponse, TxtAnswerGenerator, TxtRAGService

txt_bp = Blueprint("txt", __name__, url_prefix="/api/txt")
KB = Path(__file__).resolve().parents[2] / "knowledge_base"


@lru_cache(maxsize=1)
def get_txt_engine():
    return TxtSearchEngine(load_documents(KB / "metadata.csv", KB / "txt"))


def get_service(generate=False):
    config = current_app.config
    kwargs = {}
    if generate:
        kwargs = {
            "generator": TxtAnswerGenerator(model=config.get("RAG_TXT_GENERATION_MODEL") or config["RAG_GENERATION_MODEL"]),
            "citation_validator": CitationEntailmentValidator(
                model=config["RAG_CITATION_MODEL"], **_thinking_options("RAG_CITATION_THINK")),
            "relevance_guard": QuestionRelevanceGuard(
                model=config["RAG_RELEVANCE_MODEL"], **_thinking_options("RAG_RELEVANCE_THINK")),
        }
    return TxtRAGService(get_txt_engine(), translator=SearchQueryTranslator(), **kwargs)


def handle(generate=False):
    if not request.is_json:
        return jsonify(error="Content-Type must be application/json"), 415
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Invalid JSON object"), 400
    question = data.get("question")
    if not isinstance(question, str) or not question.strip() or len(question.strip()) > 2000:
        return jsonify(error="question must contain 1 to 2000 characters"), 400
    try:
        service = get_service(generate)
        result = service.ask(question.strip()) if generate else service.search(question.strip())
        return jsonify(result)
    except IncompleteTxtResponse:
        current_app.logger.exception("TXT generation did not finish after retry")
        return jsonify(error="AI model did not complete the response"), 502
    except (ConnectionError, TimeoutError, URLError):
        current_app.logger.exception("TXT model service unavailable")
        return jsonify(error="AI model service unavailable"), 503
    except Exception:
        current_app.logger.exception("TXT request failed")
        return jsonify(error="Unable to process the TXT request"), 500


@txt_bp.post("/search")
def search():
    return handle()


@txt_bp.post("/ask")
def ask():
    return handle(generate=True)
