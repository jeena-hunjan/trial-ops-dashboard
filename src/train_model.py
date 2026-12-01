"""Train and evaluate the early-termination model (rules in CLAUDE.md section 12).

Run from the project root:  python -m src.train_model
Writes models/termination_model.joblib (the main model) and models/metrics.json (all results).
"""

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from src.db import SNAPSHOT_DATE
from src.model_data import (CATEGORICAL, NUMERIC, SITE_COUNTS, SITE_FLAGS, TARGET, TEST_YEARS,
                            TRAIN_YEARS, check_no_banned, load_model_data, split_by_year)

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
SEED = 42  # fixed, so every run gives the same numbers
CV = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)  # used on the training set only
C_GRID = {"model__C": [0.01, 0.03, 0.1, 0.3, 1, 3, 10]}  # smaller C = simpler model


def build_pipeline(categorical, numeric, log_counts, model):
    """Prepare the columns (one-hot text, impute and scale numbers), then apply the model."""
    parts = [("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical)]
    if numeric:
        parts.append(("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numeric))
    if log_counts:  # comparison model only: site counts are very skewed, so take log(1 + x)
        parts.append(("log", make_pipeline(FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
                                           StandardScaler()), log_counts))
    return Pipeline([("prep", ColumnTransformer(parts)), ("model", model)])


def bootstrap_auc_ci(y, p, n_boot=1000):
    """95% interval for AUROC: resample the test set 1,000 times and take the middle 95%."""
    rng = np.random.default_rng(SEED)
    y, p = np.asarray(y), np.asarray(p)
    aucs = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() != y[idx].max():  # AUROC needs both classes in the sample
            aucs.append(roc_auc_score(y[idx], p[idx]))
    return [round(float(v), 3) for v in np.percentile(aucs, [2.5, 97.5])]


def fit_and_score(pipe, tune, X_train, y_train, X_test, y_test):
    """Choose C by cross-validation on train (if tuning), fit on all of train, score once on test."""
    if tune:
        search = GridSearchCV(pipe, C_GRID, scoring="roc_auc", cv=CV).fit(X_train, y_train)
        pipe, best_c = search.best_estimator_, search.best_params_["model__C"]
        cv_mean = search.best_score_
        cv_sd = search.cv_results_["std_test_score"][search.best_index_]
    else:
        scores = cross_val_score(pipe, X_train, y_train, scoring="roc_auc", cv=CV)
        pipe.fit(X_train, y_train)
        best_c, cv_mean, cv_sd = None, scores.mean(), scores.std()
    p_test = pipe.predict_proba(X_test)[:, 1]
    result = {"cv_auroc": round(cv_mean, 3), "cv_auroc_sd": round(cv_sd, 3), "C": best_c,
              "test_auroc": round(roc_auc_score(y_test, p_test), 3),
              "test_auroc_ci95": bootstrap_auc_ci(y_test, p_test),
              "test_average_precision": round(average_precision_score(y_test, p_test), 3),
              "test_brier": round(brier_score_loss(y_test, p_test), 4)}
    return pipe, p_test, result


def trials_behind(feature, train):
    """How many training trials a feature rests on: the category's count, or all trials for numbers."""
    for col in CATEGORICAL:
        if feature.startswith(col + "_"):
            return int((train[col] == feature[len(col) + 1:]).sum())
    return len(train)


def top_odds_ratios(pipe, train, n=10, min_trials=30):
    """The n largest coefficients as odds ratios (associations, not causes). Categories with
    fewer than min_trials training trials are skipped: their odds ratios are mostly noise."""
    names = [s.split("__", 1)[1] for s in pipe["prep"].get_feature_names_out()]
    coefs = pipe["model"].coef_[0]
    rows = [{"feature": name, "n_train_trials": trials_behind(name, train),
             "coefficient": round(float(c), 3), "odds_ratio": round(float(np.exp(c)), 2)}
            for name, c in zip(names, coefs)]
    rows = [r for r in rows if r["n_train_trials"] >= min_trials]
    return sorted(rows, key=lambda r: -abs(r["coefficient"]))[:n]


def main():
    df = load_model_data()
    train, test = split_by_year(df)
    main_features = CATEGORICAL + NUMERIC
    comparison_features = main_features + SITE_FLAGS + SITE_COUNTS
    check_no_banned(comparison_features)  # rule 9: stop if a leaking column slipped in
    X_train, X_test = train[comparison_features], test[comparison_features]
    y_train, y_test = train[TARGET], test[TARGET]

    lr = LogisticRegression(max_iter=1000)  # no class_weight: keeps the probabilities honest
    candidates = {  # name: (pipeline, tune C?)
        "Baseline A: no skill": (build_pipeline(["phase"], [], [], DummyClassifier(strategy="prior")), False),
        "Baseline B: sponsor type only": (build_pipeline(["sponsor_type"], [], [], lr), False),
        "Main model": (build_pipeline(CATEGORICAL, NUMERIC, [], lr), True),
        "Comparison: main + site counts": (build_pipeline(CATEGORICAL, NUMERIC + SITE_FLAGS, SITE_COUNTS, lr), True),
    }
    results, fitted = {}, {}
    for name, (pipe, tune) in candidates.items():
        fitted[name], p_test, results[name] = fit_and_score(pipe, tune, X_train, y_train, X_test, y_test)
        if name == "Main model":
            main_p_test = p_test

    # Step 3.4: one tree-based model, judged on cross-validation (training set) only
    tree = build_pipeline(CATEGORICAL, NUMERIC, [], HistGradientBoostingClassifier(random_state=SEED))
    tree_scores = cross_val_score(tree, X_train, y_train, scoring="roc_auc", cv=CV)
    main_cv = results["Main model"]
    tree_kept = tree_scores.mean() > main_cv["cv_auroc"] + main_cv["cv_auroc_sd"]

    main_model = fitted["Main model"]
    observed, predicted = calibration_curve(y_test, main_p_test, n_bins=5, strategy="quantile")
    metrics = {
        "snapshot_date": SNAPSHOT_DATE,
        "train_years": list(TRAIN_YEARS), "test_years": list(TEST_YEARS),
        "n_train": len(train), "n_train_terminated": int(y_train.sum()),
        "n_test": len(test), "n_test_terminated": int(y_test.sum()),
        "train_prevalence": round(y_train.mean(), 4), "test_prevalence": round(y_test.mean(), 4),
        "main_features": main_features, "comparison_features": comparison_features,
        "results": results,
        "tree_model": {"cv_auroc": round(tree_scores.mean(), 3), "cv_auroc_sd": round(tree_scores.std(), 3),
                       "kept": bool(tree_kept)},
        "calibration": {"predicted": [round(float(v), 4) for v in predicted],
                        "observed": [round(float(v), 4) for v in observed]},
        "top_odds_ratios": top_odds_ratios(main_model, train),
        "input_options": {col: [str(v) for v in cats] for col, cats in
                          zip(CATEGORICAL, main_model["prep"].named_transformers_["cat"].categories_)},
    }
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(main_model, MODELS_DIR / "termination_model.joblib")
    (MODELS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(f"Train {metrics['n_train']} trials ({metrics['n_train_terminated']} terminated); "
          f"test {metrics['n_test']} ({metrics['n_test_terminated']} terminated, prevalence {metrics['test_prevalence']:.1%})")
    print(f"{'Model':34s} {"CV AUROC":>15s} {'Test AUROC':>11s} {'95% CI':>14s} {'AP':>6s} {'Brier':>7s}")
    for name, r in results.items():
        print(f"{name:34s} {r['cv_auroc']:.3f} +/- {r['cv_auroc_sd']:.3f} {r['test_auroc']:11.3f} "
              f"{str(r['test_auroc_ci95']):>14s} {r['test_average_precision']:6.3f} {r['test_brier']:7.4f}")
    print(f"Tree model CV AUROC {tree_scores.mean():.3f} +/- {tree_scores.std():.3f} -> kept: {tree_kept}")
    print("Saved models/termination_model.joblib and models/metrics.json")


if __name__ == "__main__":
    main()
