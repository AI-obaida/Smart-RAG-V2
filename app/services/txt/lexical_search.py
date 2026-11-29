"""Document-level lexical retrieval over the reviewed Smart-RAG TXT collection."""

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer


@dataclass(frozen=True)
class Document:
    doc_id: str
    file_name: str
    title: str
    source_name: str
    source_urls: tuple[str, ...]
    text: str


def load_documents(metadata_file, text_dir, *, course_filenames=False):
    """Read canonical Doc_XX files, or the course copies named docXX.txt."""
    text_dir = Path(text_dir)
    documents = {}
    expected_files = set()
    with Path(metadata_file).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            doc_id = row["doc_id"].strip()
            if not re.fullmatch(r"Doc_[0-9]{2}", doc_id) or doc_id in documents:
                raise ValueError(f"Invalid or duplicate document ID: {doc_id!r}")
            original_name = row["file_name"].strip()
            if original_name != f"{doc_id}.txt":
                raise ValueError(f"{doc_id}: unexpected catalog filename {original_name!r}")

            name = f"doc{doc_id[4:]}.txt" if course_filenames else original_name
            expected_files.add(name)
            lines = (text_dir / name).read_text(encoding="utf-8-sig").strip().splitlines()
            title = row["title"].strip()
            if not lines or lines[0].strip() != title:
                raise ValueError(f"{doc_id}: title differs from the catalog")

            body_lines = []
            for line in lines[1:]:
                if line.lstrip().lower().startswith("source:"):
                    break
                body_lines.append(line)
            body = "\n".join(body_lines).strip()
            urls = tuple(url.strip() for url in row["source_url"].split(";") if url.strip())
            if not body or not urls:
                raise ValueError(f"{doc_id}: missing document body or source URL")
            documents[doc_id] = Document(
                doc_id, original_name, title, row["source_name"].strip(), urls, body
            )

    actual_files = {path.name for path in text_dir.glob("*.txt")}
    if actual_files != expected_files:
        raise ValueError(f"TXT files and catalog disagree: {sorted(actual_files ^ expected_files)}")
    if not documents:
        raise ValueError("The document catalog is empty.")
    return [documents[doc_id] for doc_id in sorted(documents)]


class TxtSearchEngine:
    def __init__(self, documents):
        self.documents = sorted(documents, key=lambda document: document.doc_id)
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.matrix = self.vectorizer.fit_transform([doc.text for doc in self.documents])

        analyze = self.vectorizer.build_analyzer()
        self.inverted_index = {}
        for doc in self.documents:
            for term in set(analyze(doc.text)):
                self.inverted_index.setdefault(term, []).append(doc.doc_id)

    def search(self, question, k=5):
        """Rank documents by cosine similarity. Return source-linked hits in rank order."""
        if k <= 0 or not question.strip():
            return []
        query = self.vectorizer.transform([question])
        if query.nnz == 0:
            return []

        scores = (self.matrix @ query.T).toarray().ravel()
        # The documents are in ID order. A stable sort breaks exact ties by Doc_XX.
        ranked = sorted(range(len(scores)), key=lambda i: -scores[i])
        hits = []
        for rank, i in enumerate(ranked[:k], start=1):
            doc = self.documents[i]
            hits.append({
                "rank": rank,
                "doc_id": doc.doc_id,
                "score": float(scores[i]),
                "title": doc.title,
                "file_name": doc.file_name,
                "source_name": doc.source_name,
                "source_urls": list(doc.source_urls),
                "text": doc.text,
            })
        return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--knowledge-base", type=Path, default=Path("knowledge_base"))
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    kb = args.knowledge_base
    engine = TxtSearchEngine(load_documents(kb / "metadata.csv", kb / "txt"))
    print(json.dumps(engine.search(args.question, args.top_k), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
