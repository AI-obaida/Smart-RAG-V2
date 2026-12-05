"""Phase 2 evaluation on the original frozen TF-IDF benchmark."""
import argparse
import csv
import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
EXPECTED_SHA256 = "0eb022e1387cf7ec805562438d695b087511c2d6e4393b0880c8656df5b4e5ed"
QIDS = [f"Q{i:02d}" for i in range(1, 11)]
DOCS = {f"Doc_{i:02d}" for i in range(1, 31)}

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def evaluate(top5_path, judgments_path, questions_path):
    ranked = read_csv(top5_path)
    judgments = read_csv(judgments_path)
    questions = read_csv(questions_path)
    require([r["question_id"] for r in questions] == QIDS, "Unexpected benchmark IDs")
    require([r["question_id"] for r in judgments] == QIDS, "Missing, duplicate or unordered judgments")
    require(len(ranked) == 50, "Expected exactly 50 ranked results")
    require({r["question_id"] for r in ranked} == set(QIDS), "Unexpected ranking question IDs")
    rows = []
    for q, j in zip(questions, judgments):
        qid, question = q["question_id"], q["question"]
        require(j["question"] == question, f"{qid}: judgment question mismatch")
        hits = sorted((r for r in ranked if r["question_id"] == qid), key=lambda r: int(r["rank"]))
        require([int(r["rank"]) for r in hits] == list(range(1, 6)), f"{qid}: invalid ranks")
        require(all(r["question"] == question for r in hits), f"{qid}: ranked question mismatch")
        ids = [r["doc_id"] for r in hits]
        require(len(set(ids)) == 5 and set(ids) <= DOCS, f"{qid}: invalid document IDs")
        rel = [s.strip() for s in j["relevant_docs"].split(";") if s.strip()]
        require(bool(rel) and set(rel) <= DOCS and len(set(rel)) == len(rel), f"{qid}: invalid relevance IDs")
        found = [d for d in ids if d in rel]
        rows.append(dict(question_id=qid, question=question, top5_docs=";".join(ids),
                         relevant_docs=";".join(sorted(rel)), relevant_found_in_top5=";".join(found),
                         relevant_count_in_top5=len(found), precision_at_5=f"{len(found)/5:.2f}"))
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top5", type=Path, default=BASE/"top5_results.csv")
    parser.add_argument("--judgments", type=Path, default=BASE/"relevance_judgments.csv")
    parser.add_argument("--questions", type=Path, default=BASE.parent/"txt_phase2_questions.csv")
    parser.add_argument("--output", type=Path, default=BASE/"precision_at_5_results.csv")
    args = parser.parse_args()
    rows = evaluate(args.top5, args.judgments, args.questions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    total = sum(r["relevant_count_in_top5"] for r in rows)
    print(f"Relevant results: {total}/50 | Mean Precision@5: {total/50:.4f}")
    digest = hashlib.sha256(args.top5.read_bytes()).hexdigest()
    print(f"Top-5 SHA256: {digest}")
    if digest != EXPECTED_SHA256:
        print("NOTE: byte hash differs from Jameel's submitted CSV; check line endings and ranked content.")
    for r in rows:
        print(r["question_id"], r["precision_at_5"])

if __name__ == "__main__":
    main()
