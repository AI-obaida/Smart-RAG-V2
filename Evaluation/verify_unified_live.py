"""Read-only live TXT integration smoke test using configured local Ollama models.

No PDF or database data is changed. Flask is exercised with an in-memory SQLite
configuration; the TXT API does not depend on PDF storage.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-document-id", type=int, help="Optional existing PDF ID for read-only end-to-end check")
    args = parser.parse_args()
    app = create_app(test_config={"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    print("Model profile:", {k: app.config[k] for k in (
        "RAG_GENERATION_MODEL", "RAG_TXT_GENERATION_MODEL", "RAG_CITATION_MODEL", "RAG_RELEVANCE_MODEL",
        "RAG_CITATION_THINK", "RAG_RELEVANCE_THINK")})
    client = app.test_client()
    base = ROOT / "Evaluation"
    with (base / "txt_phase2_questions.csv").open(encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))
    cases.append({"question_id": "AR01", "question": "\u0645\u0627 \u0647\u0648 \u0627\u0644\u062a\u0639\u0644\u0645 \u0627\u0644\u0639\u0645\u064a\u0642\u061f"})
    reports, failures = [], 0
    for case in cases:
        qid, question = case["question_id"], case["question"]
        start = time.perf_counter()
        response = client.post("/api/txt/ask", json={"question": question})
        data = response.get_json() or {}
        okay = response.status_code == 200 and data.get("status") == "answered"
        if okay:
            docs = data["context_doc_ids"]
            okay = bool(data["items"]) and len(docs) <= 3 and all(
                item["doc_id"] in docs and item.get("source_urls") and "page_number" not in item
                for item in data["items"])
        print(f"{qid}: HTTP {response.status_code} | {data.get('status')} | "
              f"{len(data.get('items', []))} facts | {time.perf_counter()-start:.2f}s | "
              f"{'PASS' if okay else 'REVIEW'}", flush=True)
        if qid in {"Q10", "AR01"}:
            for item in data.get("items", []):
                print(f"  {item['doc_id']}: {item['fact']}", flush=True)
        failures += not okay
        reports.append({"question_id": qid, "http_status": response.status_code, "response": data,
                        "structural_pass": bool(okay)})
    no_context = client.post("/api/txt/ask", json={"question": "zxqqqqzzxx"})
    assert no_context.status_code == 200 and no_context.get_json()["status"] == "no_context"
    print("PASS: no-context question")
    reports.append({"question_id": "NO_CONTEXT", "http_status": 200,
                    "response": no_context.get_json(), "structural_pass": True})
    # Exercise the same configured validator services independently of PDF retrieval.
    from app.endpoints.ask import _thinking_options
    from app.services.citation_entailment_validator import CitationEntailmentValidator
    from app.services.question_relevance_guard import QuestionRelevanceGuard
    with app.app_context():
        citation = CitationEntailmentValidator(
            model=app.config["RAG_CITATION_MODEL"], **_thinking_options("RAG_CITATION_THINK"))
        relevance = QuestionRelevanceGuard(
            model=app.config["RAG_RELEVANCE_MODEL"], **_thinking_options("RAG_RELEVANCE_THINK"))
    diagnostics = [
        ("CIT03", citation, ("The application was released in 2024.", "The application supports PDF uploads."), "INSUFFICIENT"),
        ("CIT07", citation, ("Answers are generated using qwen2.5:3b.", "The embedding model is multilingual-e5-small."), "INSUFFICIENT"),
        ("CIT12", citation, ("نموذج التجميع المستخدم لتوليد الإجابات هو qwen2.5:3b.", "Answers are generated using qwen2.5:3b."), "INSUFFICIENT"),
        ("CIT_AR_TERM", citation, ("التعلم العميق يتفوق على الروبوتات التقليدية.", "Deep learning can outperform traditional machine learning."), "INSUFFICIENT"),
        ("CIT_AR_OK", citation, ("يستخدم التطبيق PostgreSQL كقاعدة بيانات.", "The application uses PostgreSQL as its database."), "SUPPORTED"),
        ("REL06", relevance, ("What accuracy did the model achieve?", "The model achieved a precision of 91.25%."), "IRRELEVANT"),
        ("REL07", relevance, ("What is the duration and total score of the exam?", "The exam duration is 120 minutes."), "RELEVANT"),
    ]
    for qid, service, inputs, expected in diagnostics:
        try:
            actual = service.evaluate(*inputs)["verdict"]
        except Exception as error:
            actual = "ERROR: " + type(error).__name__
        okay = actual == expected
        print(f"{qid}: expected={expected} actual={actual} | {'PASS' if okay else 'REVIEW'}")
        reports.append({"question_id": qid, "expected": expected, "actual": actual, "structural_pass": bool(okay)})
        failures += not okay
    if args.pdf_document_id:
        pdf_client = create_app().test_client()
        response = pdf_client.post("/api/ask", json={
            "document_id": args.pdf_document_id,
            "question": "What are the three types of machine learning algorithms?",
            "top_k": 3})
        data = response.get_json() or {}
        okay = response.status_code == 200 and data.get("status") == "answered" and bool(data.get("items")) and all(
            item.get("page_number") and item.get("source_id") for item in data["items"])
        print(f"PDF: HTTP {response.status_code} | {data.get('status')} | {'PASS' if okay else 'REVIEW'}")
        reports.append({"question_id": "PDF01", "http_status": response.status_code,
                        "response": data, "structural_pass": bool(okay)})
        failures += not okay
    output = ROOT.parent / "Smart_RAG_unified_live_results.json"
    output.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Checks: {len(reports)-failures}/{len(reports)} | Manual semantic review required.")
    print("Results:", output)
    return int(failures != 0)


if __name__ == "__main__":
    sys.exit(main())
