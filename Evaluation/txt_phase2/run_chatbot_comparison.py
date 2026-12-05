"""Live, paired Top-3 vs no-document experiment, using the local Ollama server.

This measures generation, not the PDF guards or a separate relevance judgment.
No answer is automatically labeled better. Review the generated answers manually.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
sys.path.insert(0, str(ROOT / "app" / "services" / "txt"))
from lexical_search import TxtSearchEngine, load_documents
from evaluate_retrieval import evaluate, read_csv

SYSTEM = ("Answer the question in English concisely. If document context is supplied, "
          "use only that context, and cite supporting document IDs in square brackets. "
          "If the supplied context is insufficient, say so. If no context is supplied, "
          "answer from general knowledge and do not invent citations.")

def request_json(url, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=180) as response:
        return json.loads(response.read())

def generate(base_url, model, question, context):
    start = time.perf_counter()
    payload = {"model": model, "stream": False,
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": f"Question: {question}\n\nDocument context:\n{context}"}],
               "options": {"temperature": 0.0, "seed": 42, "num_ctx": 8192, "num_predict": 512}}
    res = request_json(base_url + "/api/chat", payload)
    content = res.get("message", {}).get("content", "").strip()
    if not res.get("done") or res.get("done_reason") != "stop" or not content:
        raise RuntimeError(f"Incomplete/empty response: {res.get('done_reason')}")
    return content, time.perf_counter()-start, res

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="qwen2.5:3b")
    p.add_argument("--url", default="http://127.0.0.1:11434")
    p.add_argument("--output", type=Path, default=BASE/"chatbot_comparison.csv")
    args = p.parse_args()
    endpoint = args.url.rstrip("/")
    tags = request_json(endpoint+"/api/tags")
    found = [m for m in tags.get("models", []) if args.model in (m.get("name"), m.get("model"))]
    if not found:
        raise RuntimeError(f"Model not installed: {args.model}")
    digest = found[0].get("digest", "")
    version = request_json(endpoint+"/api/version").get("version", "")
    qfile = BASE.parent/"txt_phase2_questions.csv"
    expected = evaluate(BASE/"top5_results.csv", BASE/"relevance_judgments.csv", qfile)
    kb = ROOT/"knowledge_base"
    engine = TxtSearchEngine(load_documents(kb/"metadata.csv", kb/"txt"))
    rows, evidence = [], []
    for row in expected:
        qid, question = row["question_id"], row["question"]
        hits = engine.search(question, k=5)
        ids = [h["doc_id"] for h in hits]
        if ids != row["top5_docs"].split(";"):
            raise ValueError(f"{qid}: runtime ranking differs from frozen results")
        if len(hits) != 5 or any(h["score"] <= 0 for h in hits[:3]):
            raise ValueError(f"{qid}: insufficient usable Top-3")
        top3 = hits[:3]
        context = "\n\n".join(f"[{h['doc_id']}] {h['title']}\n{h['text']}" for h in top3)
        with_docs, t1, r1 = generate(endpoint, args.model, question, context)
        without_docs, t2, r2 = generate(endpoint, args.model, question, "(none)")
        rows.append(dict(question_id=qid, question=question, top3_docs=";".join(ids[:3]),
                         model_name=args.model, model_digest=digest, ollama_version=version,
                         temperature=0.0, seed=42, context_tokens=8192, max_output_tokens=512,
                         answer_with_top3=with_docs, answer_without_docs=without_docs,
                         latency_with_top3_s=f"{t1:.4f}", latency_without_docs_s=f"{t2:.4f}",
                         grounded_better="PENDING_REVIEW", notes=""))
        evidence.append(dict(question_id=qid, top3_docs=ids[:3], document_context=context,
                             with_docs=r1, without_docs=r2))
        print(f"{qid} PASS: both completed, {t1:.2f}s / {t2:.2f}s", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    raw = args.output.with_name(args.output.stem+"_evidence.json")
    raw.write_text(json.dumps({"system_prompt": SYSTEM, "model": args.model, "digest": digest,
                               "ollama_version": version, "temperature": 0.0, "seed": 42,
                               "num_ctx": 8192, "num_predict": 512, "runs": evidence},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Completed {len(rows)*2}/20 model requests. Manual review still required: {args.output}")
    print(f"Raw evidence: {raw}")

if __name__ == "__main__":
    main()
