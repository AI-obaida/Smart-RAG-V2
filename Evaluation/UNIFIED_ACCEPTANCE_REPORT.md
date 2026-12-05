# Smart-RAG-V2 — Integrated acceptance report

**Test date:** 5 December 2026.
**Environment:** Windows, local PostgreSQL/pgvector, Ollama; verified profile below.

## Functional results

| Check | Result |
|---|---:|
| Automated regression suite | 270/270 (1.91 s on the project machine) |
| Live structural/functional checks | 20/20 |
| English TXT questions with accepted facts | 10/10 |
| Arabic TXT generation | 1/1 |
| Citation diagnostic cases | 5/5 |
| Relevance diagnostic cases | 2/2 |
| No-context handling | 1/1 |
| Existing PDF question with page citation | 1/1 |
| Frozen course Precision@5 | 0.4200 (21/50) |
| Frozen course Hit@5 | 10/10 |

The final live script exited with code 0. The 20 checks are 11 TXT answer
checks, 1 no-context case, 7 validation diagnostics, and 1 PDF check.
They do not measure comprehensive factual accuracy.

The selected evidence is stored in `unified_live_reviewed.json`. Its recorded
SHA-256 identifies the original user-provided JSON. Full retrieved text and local
database identifiers are omitted; the JSON is an evidence extract, not a rerun.

## Manually reviewed English TXT answers

The accepted facts were compared with their cited knowledge-base documents.
Core coverage assesses whether the central question is answered, rather than
the completeness of every supplementary detail.

| Question | Core coverage | Source review |
|---|---|---|
| Q01 AI | Complete | Doc_01 supports definition and subfields. |
| Q02 ML | Complete | Doc_04 directly supports definition. |
| Q03 AI vs ML | Complete | Doc_07 supports the hierarchy; Doc_09 gives a rule-based architecture example, not a universal division of AI and ML roles. |
| Q04 Deep Learning | Complete | Doc_10 supports definition and representation learning; “require manual feature engineering” overstates “rely heavily.” |
| Q05 Neural Network | Complete | Doc_13 supports definition. |
| Q06 Supervised Learning | Complete | Doc_16 supports labeled training and prediction. |
| Q07 Unsupervised Learning | Complete | Doc_19 supports definition and uses; Doc_20 describes three primary categories, not an exhaustive taxonomy. |
| Q08 Classification vs Regression | Complete | Doc_22 supports output distinction; Doc_23 supports common losses and metrics, whose applicability depends on the task. |
| Q09 Overfitting | Complete | Doc_25 supports definition, generalization failure and typical causes. |
| Q10 Training and Testing | Partial | Doc_29 supports unbiased final testing, but the answer omits training-set purpose. |

**Core coverage: 9 complete, 1 partial (10 English questions).**
This is a descriptive review of a small fixed set, not a representative
accuracy estimate. Do not equate accepted model verdicts with guaranteed truth.

The Arabic live answer is broadly supported by Doc_10, with awkward phrasing.
The PDF answer names the three common learning paradigms and includes page 4;
the original page was not attached for independent review.

## Browser acceptance

User-provided screenshots show:
- Both modes can be selected and the existing PDF list loads.
- English and Arabic TXT search shows five ranked results with scores and links.
- TXT generation shows document citations and marks Top-3 context.
- Arabic query translation and Arabic answer display work. One comparison
  overstates deep learning's superiority; its cited source describes strengths
  for unstructured data rather than universal superiority.
- PDF question answering from an existing 26-page document returns a page-2
  citation. New upload was not exercised in this browser session.

## Verified demo configuration

```dotenv
RAG_GENERATION_MODEL=qwen2.5:3b
RAG_TXT_GENERATION_MODEL=qwen2.5:7b
RAG_CITATION_MODEL=qwen3:4b
RAG_RELEVANCE_MODEL=qwen2.5:7b
RAG_CITATION_THINK=false
RAG_RELEVANCE_THINK=default
```

All three Ollama models must be available locally. The final live run reported
approximately 13.69–17.19 seconds per English/Arabic TXT question.
The smaller single-model configuration remains possible, but it is not the
profile used in this acceptance run.

## Release limitations

This is a local academic demonstration, not a production deployment.
Precision@5 remains the original selective human-judgment score.
The separate free-text Top-3 versus no-document experiment retains its own
model, evidence, and limitations (see `txt_phase2/EVALUATION_REPORT.md`).
No corpus, frozen ranking or relevance labels were changed. Model output can
vary and incomplete or unsupported facts may be rejected.
