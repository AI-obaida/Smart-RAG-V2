# Smart-RAG-V2 — Phase 2 TXT evaluation

## Verified retrieval results

The ten original questions (Q01–Q10) and Jameel's frozen Top-5 rankings were retained unchanged.
Yazan's original relevance judgments were retained unchanged. Recalculation confirms
21 relevant result slots out of 50, or mean Precision@5 = **0.4200**.
All questions have at least one judged-relevant result in their Top-5 (Hit@5 = 10/10).
Hit@1 = 8/10 under these labels. Precision@5 is not answer accuracy.

| Question | Precision@5 |
|---|---:|
| Q01 | 0.40 |
| Q02 | 0.20 |
| Q03 | 0.20 |
| Q04 | 0.40 |
| Q05 | 0.60 |
| Q06 | 0.60 |
| Q07 | 0.60 |
| Q08 | 0.60 |
| Q09 | 0.20 |
| Q10 | 0.40 |

## Judgment scope and limitations

The submitted labels are selective, not an exhaustive independently adjudicated
relevance set. For example, Doc_07 directly defines ML but is not labeled relevant
for Q02. This may undercount relevant results. The original labels are preserved
to avoid post-hoc changes to the milestone score. Doc_28 and Doc_29 overlap in
topic but are distinct documents: Doc_28 covers train/test splitting; Doc_29
adds validation, hyperparameter selection and cross-validation.

## Top-3 vs without documents

Yazan's submitted answers are retained as `chatbot_comparison_submitted.csv`.
They are illustrative comparison records: their generic model label
`project_default_llm` and lack of invocation logs do not independently establish
a live inference experiment. No quantitative improvement is claimed from them.

The paired live experiment was executed on the project machine: all 20 requests completed normally. It uses the same model, temperature,
seed, prompt template, output budget, and question in both conditions, changing
only the supplied context. It saves actual model outputs and raw response
evidence. The `grounded_better` field is initially PENDING_REVIEW. Review
answer relevance, factual correctness, and citation support before claiming
which method performs better. The original generated CSV and JSON are kept unchanged;
the separate `chatbot_comparison_review.csv` records a manual review of the actual outputs.

### Observed live comparison and manual review

- Model: qwen2.5:3b; recorded Ollama version: 0.40.19; temperature 0, seed 42.
- Completed: 20/20 requests, 10 in each condition; CSV responses match the raw response evidence.
- Core questions answered correctly: Top-3 10/10, without docs 9/10 correct plus one partial (Q06 lacks an explicit labeled-data definition).
- Context answers generally include more source-specific detail, but some phrasing needs care (e.g. Q05: backpropagation computes gradients; the optimizer updates parameters).
- Explicit document citations in the free-text Top-3 answers: 0/10. Thus this experiment does not establish citation-grounded accuracy. The integrated TXT answer endpoint uses structured document IDs and separate validators; it is not the same free-text experiment.
- This is a descriptive manual review of a small, fixed English benchmark, not a blind or statistically representative comparison. No general accuracy improvement or 100% grounded accuracy is claimed.

## Reproduction

From the repository root:

```sh
python Evaluation/txt_phase2/evaluate_retrieval.py
python Evaluation/txt_phase2/run_chatbot_comparison.py --model qwen2.5:3b
```

Expected retrieval output: 21/50, mean Precision@5 0.4200.
The evaluation does not change the retrieval engine, document corpus, questions,
or labels. Live comparison requires a working local Ollama server and the model.
