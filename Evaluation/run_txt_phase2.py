"""Regenerate the Phase 2 inverted index and the 50 benchmark results."""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Allow this standalone command to run without initializing the Flask application.
sys.path.insert(0, str(ROOT / "app" / "services" / "txt"))
from lexical_search import TxtSearchEngine, load_documents


def read_questions(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return [(row["question_id"], row["question"]) for row in csv.DictReader(stream)]


def export_results(engine, questions, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "inverted_index.json").open("w", encoding="utf-8") as stream:
        json.dump(engine.inverted_index, stream, sort_keys=True, indent=2)
        stream.write("\n")

    rows = []
    for question_id, question in questions:
        for hit in engine.search(question, k=5):
            rows.append({
                "question_id": question_id,
                "question": question,
                "rank": hit["rank"],
                "doc_id": hit["doc_id"],
                "score": format(hit["score"], ".12f"),
                "title": hit["title"],
                "file_name": hit["file_name"],
                "source_name": hit["source_name"],
                "source_urls": ";".join(hit["source_urls"]),
            })
    fields = ["question_id", "question", "rank", "doc_id", "score",
              "title", "file_name", "source_name", "source_urls"]
    with (output_dir / "top5_results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--knowledge-base", type=Path, default=ROOT / "knowledge_base")
    parser.add_argument("--questions", type=Path, default=Path(__file__).with_name("txt_phase2_questions.csv"))
    parser.add_argument("--output", type=Path, default=Path("phase2_results"))
    args = parser.parse_args()
    kb = args.knowledge_base
    engine = TxtSearchEngine(load_documents(kb / "metadata.csv", kb / "txt"))
    rows = export_results(engine, read_questions(args.questions), args.output)
    print(f"{len(engine.documents)} documents | {len(engine.inverted_index)} terms | {len(rows)} ranked rows")
    print(f"Saved results in {args.output}")


if __name__ == "__main__":
    main()
