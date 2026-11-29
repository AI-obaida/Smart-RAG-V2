"""Run with python -m unittest discover -s tests/retrieval -p test_txt_lexical_search.py."""

import csv
import re
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "services" / "txt"))
from lexical_search import TxtSearchEngine, load_documents


class TestTxtSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = ROOT / "knowledge_base"
        cls.docs = load_documents(cls.kb / "metadata.csv", cls.kb / "txt")
        cls.engine = TxtSearchEngine(cls.docs)

    def test_corpus_ids_and_sources(self):
        self.assertEqual([d.doc_id for d in self.docs], [f"Doc_{n:02d}" for n in range(1, 31)])
        for doc in self.docs:
            raw = (self.kb / "txt" / doc.file_name).read_text(encoding="utf-8-sig")
            title, rest = raw.split("\n", 1)
            body, separator, footer = rest.partition("\nSource:")
            self.assertTrue(separator)
            self.assertEqual((doc.title, doc.text), (title, body.strip()))
            self.assertEqual(list(doc.source_urls), re.findall(r"https?://\S+", footer))

    def test_postings_match_all_document_bodies(self):
        analyze = self.engine.vectorizer.build_analyzer()
        expected = {}
        for doc in self.docs:
            for term in set(analyze(doc.text)):
                expected.setdefault(term, []).append(doc.doc_id)
        self.assertEqual(self.engine.inverted_index, expected)
        self.assertEqual(self.engine.inverted_index["clustering"], ["Doc_20", "Doc_21"])
        self.assertEqual(set(expected), set(self.engine.vectorizer.get_feature_names_out()))

    def test_benchmark_ranks_scores_and_source_trace(self):
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform(d.text for d in self.docs)
        with (ROOT / "Evaluation" / "txt_phase2_questions.csv").open(encoding="utf-8") as stream:
            questions = list(csv.DictReader(stream))
        self.assertEqual([q["question_id"] for q in questions], [f"Q{n:02d}" for n in range(1, 11)])
        for item in questions:
            query = item["question"]
            with self.subTest(query=query):
                scores = cosine_similarity(vectorizer.transform([query]), matrix)[0]
                top = np.argsort(-scores, kind="stable")[:5]
                hits = self.engine.search(query)
                self.assertEqual([hit["rank"] for hit in hits], list(range(1, 6)))
                self.assertEqual([hit["doc_id"] for hit in hits], [self.docs[i].doc_id for i in top])
                np.testing.assert_allclose([hit["score"] for hit in hits], scores[top], atol=1e-12)
                for hit, i in zip(hits, top):
                    self.assertEqual(hit["source_urls"], list(self.docs[i].source_urls))
                    self.assertEqual(hit["text"], self.docs[i].text)

    def test_empty_queries_and_result_count(self):
        for query in ["", "the is what", "zzzxxyy"]:
            self.assertEqual(self.engine.search(query), [])
        self.assertEqual(self.engine.search("learning", k=0), [])
        self.assertEqual(len(self.engine.search("learning", k=100)), 30)
        self.assertEqual(len(self.engine.search("learning", k=3)), 3)

    def test_equal_scores_use_document_id(self):
        doc = self.docs[0]
        first = replace(doc, doc_id="Doc_01", text="neural network")
        second = replace(doc, doc_id="Doc_02", text="neural network")
        engine = TxtSearchEngine([second, first])
        hits = engine.search("network")
        self.assertEqual([hit["doc_id"] for hit in hits], ["Doc_01", "Doc_02"])
        self.assertEqual(hits[0]["score"], hits[1]["score"])


if __name__ == "__main__":
    unittest.main()
