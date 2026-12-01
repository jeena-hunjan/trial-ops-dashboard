"""Page 3: early-termination risk. All numbers come from models/metrics.json, written by train_model.py."""

import json

import altair as alt
import joblib
import pandas as pd
import streamlit as st

from src.db import PHASE_LABELS, ROOT
from src.model_data import CATEGORICAL

MODELS_DIR = ROOT / "models"
# Readable labels for API codes (display only; the model still sees the original codes)
LABELS = {**PHASE_LABELS, "NA": "Not applicable (single group)", "RANDOMIZED": "Randomised",
          "NON_RANDOMIZED": "Non-randomised"}


def label(code):
    return LABELS.get(code, code.replace("_", " ").capitalize())


def feature_label(name):
    """'allocation_NA' -> 'Allocation: Not applicable (single group)'."""
    for col in CATEGORICAL:
        if name.startswith(col + "_"):
            return f"{col.replace('_', ' ').capitalize()}: {label(name[len(col) + 1:])}"
    return {"n_arms": "Number of arms", "has_dmc": "Has a data monitoring committee"}.get(name, name)


@st.cache_resource  # load the model once, not on every click
def load_model():
    return joblib.load(MODELS_DIR / "termination_model.joblib")


@st.cache_data
def load_metrics():
    return json.loads((MODELS_DIR / "metrics.json").read_text(encoding="utf-8"))


model, m = load_model(), load_metrics()
train_rate = m["train_prevalence"]

st.title("Early-termination risk")
st.warning("Exploratory model trained on public registry data. Not a clinical or operational decision tool.")
st.caption("The sidebar filters do not apply to this page.")

# --- Prediction form: one input per allowed design feature ---
st.subheader("Estimate the risk for a trial design")
with st.form("predict"):
    cols = st.columns(3)
    inputs = {}
    for i, col in enumerate(CATEGORICAL):
        options = [o for o in m["input_options"][col] if o != "MISSING"]
        inputs[col] = cols[i % 3].selectbox(col.replace("_", " ").capitalize(), options, format_func=label)
    inputs["n_arms"] = cols[0].number_input("Number of arms", min_value=1, max_value=16, value=2)
    dmc = cols[1].selectbox("Data monitoring committee", ["Yes", "No", "Not stated"])
    inputs["has_dmc"] = {"Yes": 1.0, "No": 0.0, "Not stated": None}[dmc]  # None is filled in by the model
    submitted = st.form_submit_button("Predict")

if submitted:
    row = pd.DataFrame([inputs])[m["main_features"]]  # same columns, same order as training
    risk = model.predict_proba(row)[0, 1]
    word = "higher" if risk > train_rate else "lower"
    st.metric("Estimated chance of termination", f"{risk:.1%}")
    st.write(f"This is **{word}** than the average termination rate in the training trials "
             f"({train_rate:.1%}, started {m['train_years'][0]}–{m['train_years'][1]}).")
    st.caption("In the test years the model's estimates were too low overall (see the calibration plot below), "
               "so treat this as a ranking of designs rather than an exact chance.")

# --- How good is this model? ---
st.subheader("How good is this model?")
st.write(f"Trained on {m['n_train']:,} trials started {m['train_years'][0]}–{m['train_years'][1]} "
         f"({m['n_train_terminated']} terminated); tested once on {m['n_test']:,} trials started "
         f"{m['test_years'][0]}–{m['test_years'][1]} ({m['n_test_terminated']} terminated, "
         f"{m['test_prevalence']:.1%}).")
results = pd.DataFrame([{"Model": name, "Test AUROC": r["test_auroc"],
                         "95% CI": f"{r['test_auroc_ci95'][0]:.3f}–{r['test_auroc_ci95'][1]:.3f}",
                         "Avg precision": r["test_average_precision"], "Brier score": r["test_brier"],
                         "CV AUROC (train)": r["cv_auroc"]} for name, r in m["results"].items()])
st.dataframe(results, hide_index=True)
st.caption(f"AUROC: 0.5 = chance, 1.0 = perfect ranking. Average precision should be compared with the "
           f"test prevalence ({m['test_prevalence']:.1%}). Brier score: lower is better. "
           f"A tree-based model was also tried (CV AUROC {m['tree_model']['cv_auroc']:.3f}) and not kept.")

col1, col2 = st.columns(2)
with col1:
    st.markdown("**Calibration (test set, 5 groups)**")
    cal = pd.DataFrame(m["calibration"])
    diagonal = alt.Chart(pd.DataFrame({"x": [0, 0.25], "y": [0, 0.25]})).mark_line(
        color="#9c9c9c", strokeDash=[4, 4]).encode(x="x:Q", y="y:Q")
    points = alt.Chart(cal).mark_line(point=alt.OverlayMarkDef(size=80), color="#257de0").encode(
        x=alt.X("predicted:Q", title="Predicted chance of termination", axis=alt.Axis(format="%")),
        y=alt.Y("observed:Q", title="Observed share terminated", axis=alt.Axis(format="%")),
        tooltip=[alt.Tooltip("predicted:Q", format=".1%"), alt.Tooltip("observed:Q", format=".1%")])
    st.altair_chart(diagonal + points, width="stretch")
    st.caption("Dashed line = perfect calibration. Points above it mean the model predicted too low.")
with col2:
    st.markdown("**Design features most associated with termination**")
    odds = pd.DataFrame(m["top_odds_ratios"])
    odds["Feature"] = odds["feature"].map(feature_label)
    st.dataframe(odds[["Feature", "odds_ratio", "n_train_trials"]], hide_index=True,
                 column_config={"odds_ratio": st.column_config.NumberColumn("Odds ratio", format="%.2f"),
                                "n_train_trials": "Training trials"})
    st.caption("Above 1 = higher odds of termination, below 1 = lower. Associations, not causes. Only features "
               "with at least 30 training trials are shown. Number of arms is per standard deviation.")

with st.expander("Limitations"):
    st.markdown(f"""
- Public registry data, self-reported by sponsors; fields can be missing or inconsistent.
- Only the latest version of each record is available, so some fields are final values, not start values.
- Start years limited to 2010–2019, so that recent trials still running are not left out unevenly.
- Withdrawn (91) and Unknown-status (244) trials are excluded, which changes the termination rate.
- Small test set: only {m['n_test_terminated']} terminated trials, so the AUROC interval is wide and includes 0.5.
- The termination rate was higher in the test years ({m['test_prevalence']:.1%}) than in training
  ({train_rate:.1%}), so predicted risks are too low overall.
- Site and country counts are left out of the main model because they come from the final record.
- One therapeutic area (diabetes and obesity); results may not apply elsewhere.
- Associations only, not causes. Not a clinical or operational decision tool.
""")
