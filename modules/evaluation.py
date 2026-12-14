import json
from pathlib import Path

import pandas as pd
import streamlit as st

RESULTS = Path(__file__).resolve().parent.parent / "evaluation" / "results.json"
LABELS = {"keyword_baseline": "Keyword baseline (original)", "skills_only": "Skills only",
          "skills_plus_semantic": "Skills + semantic", "hybrid_full": "Hybrid (full)"}


def show_evaluation_page():
    st.header("Model Evaluation")
    st.caption("Keyword baseline vs hybrid scorer on a labelled resume set. "
               "Run `python -m evaluation.run_eval` to regenerate.")

    if not RESULTS.exists():
        st.warning("No results yet. Run `python -m evaluation.run_eval`.")
        return
    res = json.loads(RESULTS.read_text())

    st.write(f"**{res['n_resumes']} resumes**, {res['n_jobs']} jobs, {res['positives']} positives | "
             f"semantic backend: `{res['embedding_backend']}`")

    rows = []
    for key, label in LABELS.items():
        m = res["metrics"][key]
        rows.append({"Scorer": label, "Spearman": m["spearman_mean"], "NDCG": m["ndcg_mean"],
                     "P@3": m["precision_at_3_mean"], "AUC": m["auc_pooled"],
                     "Best F1": m["best_f1"], "Held-out F1": m["held_out"]["test_f1"],
                     "Held-out AUC": m["held_out"]["test_auc"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.bar_chart(pd.DataFrame(rows).set_index("Scorer")[["Spearman", "NDCG", "AUC"]])

    d = res["auc_diff_hybrid_minus_baseline"]
    st.info(f"AUC difference (hybrid - baseline): **{d['mean']}**, bootstrap 95% CI {d['ci95'][0]} to {d['ci95'][1]}. "
            "A confidence interval that includes 0 means the improvement is not statistically established.")
    st.warning("Synthetic, author-labelled data: treat as a smoke test of the method, not real-world accuracy.")

    with st.expander("Per-resume scores (baseline vs hybrid vs human grade)"):
        st.dataframe(pd.DataFrame(res["per_resume"]), hide_index=True, use_container_width=True)
