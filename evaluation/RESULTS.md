# Evaluation results

- Resumes: 40 across 5 jobs, 20 positives (grade >= 2)
- Semantic backend: `tfidf`
- Extraction: heuristic only (no LLM) so the run is deterministic
- Weights were fixed before evaluation (not tuned on this set)

| Scorer | Spearman | NDCG | P@3 | AUC | P/R/F1 @ shortlist thr | best-thr F1 (thr) |
|---|---|---|---|---|---|---|
| Keyword baseline (original) | 0.542 | 0.867 | 0.867 | 0.766 | 0.8/0.6/0.686 | 0.766 (50) |
| Skills only (synonyms, exact) | 0.621 | 0.939 | 0.8 | 0.792 | 0.778/0.7/0.737 | 0.8 (58.3333) |
| Skills + semantic | 0.587 | 0.834 | 0.667 | 0.788 | 0.786/0.55/0.647 | 0.818 (48.5945) |
| Hybrid (full) | 0.693 | 0.903 | 0.8 | 0.82 | 0.778/0.7/0.737 | 0.762 (55) |

### Held-out check (threshold calibrated on 3 jobs, evaluated on the 2 unseen jobs)

| Scorer | dev thr | test P | test R | test F1 | test AUC |
|---|---|---|---|---|---|
| Keyword baseline (original) | 50.0 | 0.75 | 0.75 | 0.75 | 0.797 |
| Skills only (synonyms, exact) | 58.3 | 0.75 | 0.75 | 0.75 | 0.797 |
| Skills + semantic | 48.6 | 0.75 | 0.75 | 0.75 | 0.828 |
| Hybrid (full) | 55.0 | 0.833 | 0.625 | 0.714 | 0.859 |

AUC difference hybrid - baseline: 0.053 (bootstrap 95% CI -0.096 to 0.205)

Spearman, NDCG and P@3 are computed per job and averaged. AUC and F1 are pooled over all resumes.

## Limitations
- Synthetic resumes written and labelled by the project author: results are optimistic and not evidence of real-world accuracy.
- Small sample (CI above is wide). Replace `dataset.json` with real, consented, anonymised resumes labelled by several recruiters.
- The LLM extraction path is not evaluated here.
