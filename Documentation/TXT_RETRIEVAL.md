# TXT retrieval for Smart-RAG-V2

This module reads the document catalog from `knowledge_base/metadata.csv` and the reviewed files in `knowledge_base/txt/`. It works as a standalone Python command and as an import in the existing Flask project. Build the engine once when loading the knowledge base, then reuse it for each query.

## Try one query

From the repository root, in a Python environment with scikit-learn installed, run

```sh
python app/services/txt/lexical_search.py "What is Deep Learning?"
```

For integration in the application, use

```python
from pathlib import Path
from app.services.txt.lexical_search import TxtSearchEngine, load_documents

kb = Path("knowledge_base")
engine = TxtSearchEngine(load_documents(kb / "metadata.csv", kb / "txt"))

hits = engine.search("What is Deep Learning?")
first = hits[0] if hits else None
documents_with_clustering = engine.inverted_index.get("clustering", [])
```

Each hit has `rank`, `doc_id`, `score`, `title`, `file_name`, `source_name`, `source_urls`, and the clean body in `text`. The integration layer can pass `text` to the answer generator and cite `doc_id` with `source_urls`.

## How the search works

- The loader reads the UTF-8 CSV with BOM and matches each record to its TXT file by stable ID. It checks for duplicate IDs, missing files, title mismatches, and extra TXT files.
- Each whole document produces one vector. The loader separates the title and the source footer from the body. It keeps every source URL in the catalog available for citation.
- The inverted index uses the same analyzer as the TF-IDF vectors. It lowercases text, tokenizes it and removes English stop words. A document occurs once per term in the posting list.
- As in the course starter, `TfidfVectorizer(stop_words="english")` fits on the collection. Its default L2 normalization makes the dot product with the transformed query a cosine similarity. Ranking uses full-precision scores. Equal scores are ordered by ascending document ID.
- The default is five results for a query with vocabulary overlap, capped at the corpus size. For a rare term the tail of the list can have zero scores. An empty query, all stop words, or no overlap returns an empty list. The CLI and API use the same ranking.

## Reproduce the handoff

The benchmark uses the ten questions in the team's Phase 1 proposal, in their original order.

```sh
python Evaluation/run_txt_phase2.py --output phase2_results
python -m unittest discover -s tests/retrieval -p test_txt_lexical_search.py -v
```

The runner writes all postings to `inverted_index.json` and one row per question/rank to `top5_results.csv`. The CSV retains original IDs and all source URLs. Each of the ten benchmark questions yields five results. Similarity scores are retrieval scores. Evaluating relevance and Precision@5 is a separate team task.

The handoff was verified with the reviewed corpus in PR #1 at commit `d481f78b91bbc296b0e46cb303c43936dba83548`. The Git feature changes depend on that corpus and use it in place. Apply the feature on the team's integration branch through a pull request.

The checked-in run is under `Evaluation/txt_phase2/`. It includes the captured notebook output, the complete index and the ranked CSV. The handoff also includes a self-contained Colab notebook and the course copies named `doc01.txt` through `doc30.txt`.
