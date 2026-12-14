"""Evaluate scorers on the labelled set.   python -m evaluation.run_eval

Compares the ORIGINAL keyword scorer (baseline) against the hybrid scorer and a few
ablations. Deterministic and offline: heuristic extraction, no LLM. Weights are NOT tuned
on this data. Writes evaluation/results.json and evaluation/RESULTS.md.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from config import settings
from genai.extraction import extract_resume_profile
from services import embeddings
from services.scoring import JobSpec, baseline_keyword_score, hybrid_score

HERE = Path(__file__).parent
POSITIVE_GRADE = 2


def load():
    data = json.loads((HERE / "dataset.json").read_text())
    return data["jobs"], data["resumes"]


def score_all(jobs, resumes):
    """Return {scorer_name: np.array of scores aligned with resumes}."""
    out = {k: [] for k in ("keyword_baseline", "skills_only", "skills_plus_semantic", "hybrid_full")}
    for r in resumes:
        spec = JobSpec(**jobs[r["job"]])
        profile = extract_resume_profile(r["text"], use_llm=False)
        res = hybrid_score(r["text"], profile, spec)
        c = res.components

        out["keyword_baseline"].append(baseline_keyword_score(r["text"], spec.required_skills))

        # ablation: only the two skill components (renormalised)
        sk = [v for k, v in c.items() if k in ("must_have_skills", "nice_to_have_skills") and v["applicable"]]
        w = sum(v["weight"] for v in sk)
        out["skills_only"].append(100 * sum(v["weight"] * v["ratio"] for v in sk) / w if w else 0)

        sm = [v for k, v in c.items() if k in ("must_have_skills", "nice_to_have_skills", "semantic_similarity") and v["applicable"]]
        w = sum(v["weight"] for v in sm)
        out["skills_plus_semantic"].append(100 * sum(v["weight"] * v["ratio"] for v in sm) / w if w else 0)

        out["hybrid_full"].append(res.total)
    return {k: np.array(v, dtype=float) for k, v in out.items()}


def ndcg(scores, grades):
    order = np.argsort(-scores, kind="stable")
    gains = (2.0 ** grades[order] - 1)
    disc = 1 / np.log2(np.arange(2, len(grades) + 2))
    ideal = (2.0 ** np.sort(grades)[::-1] - 1)
    return float((gains * disc).sum() / (ideal * disc).sum()) if ideal.sum() else 0.0


def prf(scores, y, thr):
    pred = scores >= thr
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def best_threshold(scores, y):
    best = (0, 0, 0, 0)
    for thr in sorted(set(scores)):
        p, r, f = prf(scores, y, thr)
        if f > best[3]:
            best = (thr, p, r, f)
    return best


def evaluate(scores, resumes):
    jobs_of = np.array([r["job"] for r in resumes])
    grades = np.array([r["grade"] for r in resumes], dtype=float)
    y = (grades >= POSITIVE_GRADE).astype(int)

    per_job_rho, per_job_ndcg, per_job_p3 = [], [], []
    for job in sorted(set(jobs_of)):
        m = jobs_of == job
        rho = spearmanr(scores[m], grades[m]).statistic
        per_job_rho.append(0.0 if np.isnan(rho) else float(rho))
        per_job_ndcg.append(ndcg(scores[m], grades[m]))
        top = np.argsort(-scores[m], kind="stable")[:3]
        per_job_p3.append(float((grades[m][top] >= POSITIVE_GRADE).mean()))

    thr, bp, br, bf = best_threshold(scores, y)
    fp_, fr_, ff_ = prf(scores, y, settings.SHORTLIST_THRESHOLD)
    return {
        "spearman_mean": round(float(np.mean(per_job_rho)), 3),
        "ndcg_mean": round(float(np.mean(per_job_ndcg)), 3),
        "precision_at_3_mean": round(float(np.mean(per_job_p3)), 3),
        "auc_pooled": round(float(roc_auc_score(y, scores)), 3),
        "fixed_thr": settings.SHORTLIST_THRESHOLD,
        "fixed_precision": round(fp_, 3), "fixed_recall": round(fr_, 3), "fixed_f1": round(ff_, 3),
        "best_thr": float(thr), "best_precision": round(bp, 3), "best_recall": round(br, 3), "best_f1": round(bf, 3),
    }


DEV_JOBS = ("ml_engineer", "backend_dev", "data_analyst")  # thresholds are calibrated here
TEST_JOBS = ("frontend_dev", "hr_coordinator")              # and reported here (held out)


def dev_test_split(scores, resumes):
    jobs_of = np.array([r["job"] for r in resumes])
    y = np.array([int(r["grade"] >= POSITIVE_GRADE) for r in resumes])
    dev = np.isin(jobs_of, DEV_JOBS)
    thr, dp, dr, df = best_threshold(scores[dev], y[dev])
    tp, tr, tf = prf(scores[~dev], y[~dev], thr)
    return {"dev_threshold": round(float(thr), 1), "dev_f1": round(df, 3),
            "test_precision": round(tp, 3), "test_recall": round(tr, 3), "test_f1": round(tf, 3),
            "test_auc": round(float(roc_auc_score(y[~dev], scores[~dev])), 3)}


def bootstrap_auc_diff(a, b, y, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() == y[idx].max():
            continue
        diffs.append(roc_auc_score(y[idx], a[idx]) - roc_auc_score(y[idx], b[idx]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return round(float(np.mean(diffs)), 3), round(float(lo), 3), round(float(hi), 3)


def main():
    jobs, resumes = load()
    scores = score_all(jobs, resumes)
    metrics = {k: evaluate(v, resumes) for k, v in scores.items()}
    for k, v in scores.items():
        metrics[k]["held_out"] = dev_test_split(v, resumes)
    y = np.array([int(r["grade"] >= POSITIVE_GRADE) for r in resumes])
    diff = bootstrap_auc_diff(scores["hybrid_full"], scores["keyword_baseline"], y)

    results = {
        "n_resumes": len(resumes), "n_jobs": len(jobs), "positives": int(y.sum()),
        "embedding_backend": embeddings.backend_name(),
        "metrics": metrics,
        "auc_diff_hybrid_minus_baseline": {"mean": diff[0], "ci95": [diff[1], diff[2]]},
        "per_resume": [
            {"id": r["id"], "grade": r["grade"], "baseline": float(scores["keyword_baseline"][i]),
             "hybrid": float(scores["hybrid_full"][i])} for i, r in enumerate(resumes)
        ],
    }
    (HERE / "results.json").write_text(json.dumps(results, indent=1))
    (HERE / "RESULTS.md").write_text(render_markdown(results))
    print(render_markdown(results))


def render_markdown(res):
    names = {"keyword_baseline": "Keyword baseline (original)", "skills_only": "Skills only (synonyms, exact)",
             "skills_plus_semantic": "Skills + semantic", "hybrid_full": "Hybrid (full)"}
    lines = [
        "# Evaluation results", "",
        f"- Resumes: {res['n_resumes']} across {res['n_jobs']} jobs, {res['positives']} positives (grade >= 2)",
        f"- Semantic backend: `{res['embedding_backend']}`",
        "- Extraction: heuristic only (no LLM) so the run is deterministic",
        "- Weights were fixed before evaluation (not tuned on this set)", "",
        "| Scorer | Spearman | NDCG | P@3 | AUC | P/R/F1 @ shortlist thr | best-thr F1 (thr) |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, label in names.items():
        m = res["metrics"][key]
        lines.append(
            f"| {label} | {m['spearman_mean']} | {m['ndcg_mean']} | {m['precision_at_3_mean']} | {m['auc_pooled']} | "
            f"{m['fixed_precision']}/{m['fixed_recall']}/{m['fixed_f1']} | {m['best_f1']} ({m['best_thr']:g}) |")
    lines += ["", "### Held-out check (threshold calibrated on 3 jobs, evaluated on the 2 unseen jobs)", "",
              "| Scorer | dev thr | test P | test R | test F1 | test AUC |", "|---|---|---|---|---|---|"]
    for key, label in names.items():
        h = res["metrics"][key]["held_out"]
        lines.append(f"| {label} | {h['dev_threshold']} | {h['test_precision']} | {h['test_recall']} | {h['test_f1']} | {h['test_auc']} |")
    d = res["auc_diff_hybrid_minus_baseline"]
    lines += ["", f"AUC difference hybrid - baseline: {d['mean']} (bootstrap 95% CI {d['ci95'][0]} to {d['ci95'][1]})", "",
              "Spearman, NDCG and P@3 are computed per job and averaged. AUC and F1 are pooled over all resumes.", "",
              "## Limitations",
              "- Synthetic resumes written and labelled by the project author: results are optimistic and not evidence of real-world accuracy.",
              "- Small sample (CI above is wide). Replace `dataset.json` with real, consented, anonymised resumes labelled by several recruiters.",
              "- The LLM extraction path is not evaluated here."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
