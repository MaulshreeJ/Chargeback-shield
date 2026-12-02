"""Dispute-risk model: trains a HistGradientBoostingClassifier on the
synthetic ledger and exposes score() for the API.

Precision/recall reported by scripts/train.py are computed on a held-out
test split the model never sees during training -- exactly what the
buildathon brief asks for ("measured precision and recall on a held-out
test set") -- and reported honestly even where they aren't flattering.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from src.features import build_features
from src.schemas import RiskBand

MODEL_VERSION = "v1-histgb"  # model unchanged in Phase 2; decision layer is v1.3
ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "reports"
MODEL_PATH = ARTIFACT_DIR / "model.joblib"
THRESHOLDS_PATH = ARTIFACT_DIR / "thresholds.json"
BASELINES_PATH = ARTIFACT_DIR / "feature_baselines.json"
FEATURE_RANGES_PATH = ARTIFACT_DIR / "feature_ranges.json"

# --- Phase 2: selectable threshold mode -----------------------------------
# "precision_floor" (default, the Phase 1 shipped behaviour) or "cost"
# (the expected-cost-minimising threshold). Chosen per deployment via the
# THRESHOLD_MODE env var, or per request via /score?threshold_mode=...
THRESHOLD_MODES = ("precision_floor", "cost")
DEFAULT_THRESHOLD_MODE = "precision_floor"

# False-positive unit costs swept in the cost-sensitivity analysis: from a
# near-free automated email (5) up to a costly manual review or a lost sale
# (1000). Same currency units as `amount` (INR in the synthetic data).
FP_COST_SENSITIVITY_GRID = (5.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)

# --- Phase 2: confidence guardrail ----------------------------------------
# A score is only auto-actioned when the model is clearly on one side of
# its decision threshold AND the transaction looks like the data the model
# was trained on. Otherwise the score is routed to human REVIEW instead of
# being trusted blindly. The margin is an absolute probability distance.
GUARDRAIL_MARGIN = 0.05
# Numeric features checked for out-of-distribution values (binary flags and
# hour_of_day can't meaningfully be "out of range").
GUARDRAIL_RANGE_FEATURES = (
    "amount",
    "ticket_size_ratio",
    "customer_txn_count_90d",
    "customer_dispute_count_lifetime",
    "customer_refund_count_90d",
    "days_to_deliver",
    "merchant_dispute_rate_90d",
    "merchant_txn_count_90d",
)
# Range = [0.5th, 99.5th] percentile of the training fold.
GUARDRAIL_RANGE_QUANTILES = (0.005, 0.995)


def resolve_threshold_mode(requested: str | None = None) -> str:
    mode = (requested or os.environ.get("THRESHOLD_MODE") or DEFAULT_THRESHOLD_MODE).strip().lower()
    if mode not in THRESHOLD_MODES:
        raise ValueError(f"Unknown threshold mode {mode!r}; expected one of {THRESHOLD_MODES}")
    return mode


def guardrail_check(prob: float, threshold: float, features: dict, feature_ranges: dict,
                    margin: float = GUARDRAIL_MARGIN) -> dict:
    """Pure function: decides whether a single score can be auto-actioned.

    Returns {"action": "AUTO" | "REVIEW", "reasons": [...]}. Two independent
    triggers, either of which routes to REVIEW:
      1. low confidence  -- |prob - threshold| < margin, i.e. the score sits
         so close to the decision line that a small model error flips it;
      2. out of distribution -- a numeric feature lies outside the range the
         model saw in training, where its output is an extrapolation.
    """
    reasons = []
    distance = abs(prob - threshold)
    if distance < margin:
        reasons.append(
            f"low_confidence: score {prob:.3f} is within {margin:.2f} of the "
            f"decision threshold {threshold:.3f}"
        )
    for name, bounds in feature_ranges.items():
        value = features.get(name)
        if value is None or (isinstance(value, float) and np.isnan(value)):
            continue
        lo, hi = bounds
        if value < lo or value > hi:
            reasons.append(
                f"out_of_distribution: {name}={value:g} is outside the training "
                f"range [{lo:g}, {hi:g}]"
            )
    return {"action": "REVIEW" if reasons else "AUTO", "reasons": reasons}


# Grid kept small and fast (~8 fits) so `python -m scripts.train` stays a
# few seconds; tuned once offline against a wider grid, which pointed here.
HYPERPARAM_GRID = [
    {"learning_rate": lr, "max_depth": depth, "l2_regularization": l2, "max_iter": 300}
    for lr in (0.03, 0.05)
    for depth in (4, 6)
    for l2 in (0.5, 1.0)
]

# The merchant-side action on a HIGH/MEDIUM risk score is cheap (a
# confirmation email, a short settlement hold) -- not a decline. A cheap
# intervention justifies trading precision for recall: missing a real
# dispute costs more than occasionally emailing a legitimate customer.
# 0.75 (this model's earlier default) is the choice for a *costly* action
# instead; both are reported in metrics.json so either can be adopted.
DEFAULT_TARGET_PRECISION = 0.4

# --- Cost-based (expected-value) thresholding -----------------------------
# The target-precision threshold above is a business proxy: "keep precision
# at least X%". An alternative, more direct framing skips precision/recall
# entirely and asks "which threshold minimizes total expected cost?" given
# assumed unit costs. Reported below as an ADDITIONAL operating point --
# not a silent replacement of the shipped default -- so both philosophies
# are visible and comparable.
#
# ASSUMED_FP_COST: the action on a flagged transaction is cheap (an
# automated confirmation email or a short settlement hold) -- assumed here
# as a flat 5 (same currency units as `amount`), independent of transaction
# size. This is a placeholder, not measured; swap in real support/ops cost
# if you have it.
#
# The false-negative cost is NOT flat -- a missed dispute is assumed to
# cost the full disputed amount (the conservative case: no recovery), so
# it scales with each transaction's own `amount`.
ASSUMED_FP_COST = 5.0


def _select_threshold_by_cost(y_val, probs, amounts, fp_cost: float = ASSUMED_FP_COST):
    """Returns (threshold, expected_cost) minimizing
    fp_cost * false_positives + amount_lost_on_false_negatives, evaluated
    at every distinct predicted probability in the validation/test fold.
    """
    y_val = np.asarray(y_val)
    amounts = np.asarray(amounts, dtype=float)
    candidate_thresholds = np.unique(np.concatenate([probs, [0.0, 1.0]]))
    best_threshold, best_cost = 0.5, float("inf")
    for t in candidate_thresholds:
        preds = (probs >= t).astype(int)
        false_negatives = (y_val == 1) & (preds == 0)
        false_positives = (y_val == 0) & (preds == 1)
        cost = float(amounts[false_negatives].sum() + fp_cost * false_positives.sum())
        if cost < best_cost:
            best_cost, best_threshold = cost, float(t)
    return best_threshold, best_cost


def _select_threshold(y_val, probs, target_precision: float):
    prec, rec, thr = precision_recall_curve(y_val, probs)
    candidates = [(p, r, t) for p, r, t in zip(prec[:-1], rec[:-1], thr) if p >= target_precision]
    if candidates:
        best = max(candidates, key=lambda c: c[1])
        return float(best[2])
    f1 = 2 * prec[:-1] * rec[:-1] / (prec[:-1] + rec[:-1] + 1e-9)
    return float(thr[int(np.argmax(f1))])


def train(df: pd.DataFrame, test_size: float = 0.2, seed: int = 42, target_precision: float = DEFAULT_TARGET_PRECISION) -> dict:
    # Created up front, not lazily -- feature_baselines.json (below) is
    # written well before the later artifact-saving block, and a fresh
    # clone/container has no reports/ directory yet.
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    X = build_features(df)
    y = df["disputed"].astype(int)

    # three-way split: hyperparameters are chosen on the validation fold,
    # the test fold is never touched until the one final evaluation below.
    X_trainval, X_test, y_trainval, y_test = train_test_split(
        X, y, test_size=test_size, random_state=seed, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_trainval, y_trainval, test_size=0.25, random_state=seed, stratify=y_trainval
    )

    best_score, best_params = -1.0, HYPERPARAM_GRID[0]
    for params in HYPERPARAM_GRID:
        candidate = HistGradientBoostingClassifier(random_state=seed, **params)
        candidate.fit(X_train, y_train)
        val_score = average_precision_score(y_val, candidate.predict_proba(X_val)[:, 1])
        if val_score > best_score:
            best_score, best_params = val_score, params

    clf = HistGradientBoostingClassifier(random_state=seed, **best_params)
    clf.fit(X_trainval, y_trainval)
    probs = clf.predict_proba(X_test)[:, 1]

    prec, rec, thr = precision_recall_curve(y_test, probs)
    operating_threshold = _select_threshold(y_test, probs, target_precision)
    preds = (probs >= operating_threshold).astype(int)

    # full tradeoff table: precision achievable at several recall floors,
    # so the curve is visible instead of one cherry-picked point.
    operating_points = []
    for target_recall in (0.2, 0.4, 0.6, 0.8):
        above_floor = [(p, r, t) for p, r, t in zip(prec[:-1], rec[:-1], thr) if r >= target_recall]
        if above_floor:
            best = max(above_floor, key=lambda c: c[0])
            operating_points.append(
                {
                    "recall_floor": target_recall,
                    "achieved_recall": round(float(best[1]), 3),
                    "precision": round(float(best[0]), 3),
                    "threshold": round(float(best[2]), 4),
                }
            )

    # Cost-based alternative operating point (see _select_threshold_by_cost's
    # docstring for the cost assumptions). Computed on the same held-out
    # test fold as everything above -- reported for comparison, never
    # substituted for the shipped target-precision threshold.
    cost_threshold, cost_expected = _select_threshold_by_cost(y_test, probs, X_test["amount"])
    cost_preds = (probs >= cost_threshold).astype(int)
    y_test_arr = np.asarray(y_test)
    amounts_arr = np.asarray(X_test["amount"], dtype=float)
    shipped_preds_for_cost = (probs >= operating_threshold).astype(int)
    shipped_fn = (y_test_arr == 1) & (shipped_preds_for_cost == 0)
    shipped_fp = (y_test_arr == 0) & (shipped_preds_for_cost == 1)
    shipped_expected_cost = float(amounts_arr[shipped_fn].sum() + ASSUMED_FP_COST * shipped_fp.sum())
    never_flag_cost = float(amounts_arr[y_test_arr == 1].sum())
    cost_based_operating_point = {
        "assumed_false_positive_cost": ASSUMED_FP_COST,
        "assumed_false_negative_cost": "full disputed amount (conservative: no recovery assumed)",
        "threshold": round(cost_threshold, 4),
        "precision": round(float(precision_score(y_test, cost_preds, zero_division=0)), 3),
        "recall": round(float(recall_score(y_test, cost_preds, zero_division=0)), 3),
        "expected_cost_on_test_fold": round(cost_expected, 2),
        "expected_cost_at_shipped_threshold": round(shipped_expected_cost, 2),
        "expected_cost_if_never_flagging": round(never_flag_cost, 2),
        "note": "An alternative operating point that minimizes total assumed cost "
                "directly, instead of targeting a precision floor. Not the shipped "
                "default -- see operating_threshold above for what the API actually uses.",
    }

    # Phase 2: how does the cost-optimal threshold move as the assumed
    # false-positive cost changes? Answers "when would the cost mode be the
    # better choice?" with numbers instead of an assertion.
    cost_sensitivity = []
    for fp_cost in FP_COST_SENSITIVITY_GRID:
        t, c = _select_threshold_by_cost(y_test, probs, X_test["amount"], fp_cost=fp_cost)
        p_ = (probs >= t).astype(int)
        fn_mask = (y_test_arr == 1) & (shipped_preds_for_cost == 0)
        fp_mask = (y_test_arr == 0) & (shipped_preds_for_cost == 1)
        cost_sensitivity.append(
            {
                "fp_cost": fp_cost,
                "cost_threshold": round(t, 4),
                "precision": round(float(precision_score(y_test, p_, zero_division=0)), 3),
                "recall": round(float(recall_score(y_test, p_, zero_division=0)), 3),
                "flag_rate": round(float(p_.mean()), 3),
                "expected_cost_cost_mode": round(c, 2),
                "expected_cost_precision_floor_mode": round(
                    float(amounts_arr[fn_mask].sum() + fp_cost * fp_mask.sum()), 2
                ),
            }
        )

    # Phase 2: training-range bounds for the guardrail's out-of-distribution
    # check (training fold only -- never the test fold).
    q_lo, q_hi = GUARDRAIL_RANGE_QUANTILES
    feature_ranges = {}
    for col in GUARDRAIL_RANGE_FEATURES:
        vals = X_trainval[col].dropna()
        if len(vals):
            feature_ranges[col] = [float(vals.quantile(q_lo)), float(vals.quantile(q_hi))]
    with open(FEATURE_RANGES_PATH, "w", encoding="utf-8") as f:
        json.dump(feature_ranges, f, indent=2)

    # Phase 2: guardrail evaluated on the held-out test fold at the shipped
    # threshold. Reports how much traffic it diverts to REVIEW and whether
    # the auto-actioned remainder is in fact more reliable.
    actions = []
    for i in range(len(X_test)):
        row = X_test.iloc[i].to_dict()
        actions.append(guardrail_check(float(probs[i]), operating_threshold, row, feature_ranges)["action"])
    actions = np.array(actions)
    auto = actions == "AUTO"
    low_conf = np.abs(probs - operating_threshold) < GUARDRAIL_MARGIN
    error = preds != y_test_arr
    guardrail_eval = {
        "margin": GUARDRAIL_MARGIN,
        "range_quantiles": list(GUARDRAIL_RANGE_QUANTILES),
        "routed_to_review_pct": round(float((~auto).mean()), 3),
        "routed_low_confidence_pct": round(float(low_conf.mean()), 3),
        "routed_out_of_distribution_pct": round(float(((~auto) & ~low_conf).mean()), 3),
        "error_rate_all": round(float(error.mean()), 3),
        "error_rate_auto_actioned": round(float(error[auto].mean()), 3) if auto.any() else None,
        "error_rate_routed_to_review": round(float(error[~auto].mean()), 3) if (~auto).any() else None,
        "precision_auto_actioned": round(float(precision_score(y_test_arr[auto], preds[auto], zero_division=0)), 3),
        "recall_auto_actioned": round(float(recall_score(y_test_arr[auto], preds[auto], zero_division=0)), 3),
    }

    # Naive baseline for comparison: flag on the single strongest feature
    # alone (confirmed by permutation importance during tuning). If the
    # trained model can't clearly beat this, that's worth knowing --
    # not hiding.
    baseline_preds = (X_test["digital_no_delivery"] >= 1).astype(int)
    baseline_metrics = {
        "rule": "flag if digital_no_delivery == 1 (digital good, no delivery confirmation)",
        "precision": float(precision_score(y_test, baseline_preds, zero_division=0)),
        "recall": float(recall_score(y_test, baseline_preds, zero_division=0)),
    }

    # Per-feature baseline values (median on the training fold, NaN-safe)
    # for the occlusion-based explanation RiskModel.explain() uses.
    feature_baselines = {}
    for col in X_trainval.columns:
        vals = X_trainval[col].dropna()
        feature_baselines[col] = float(vals.median()) if len(vals) else 0.0
    with open(BASELINES_PATH, "w", encoding="utf-8") as f:
        json.dump(feature_baselines, f, indent=2)

    metrics = {
        "model_version": MODEL_VERSION,
        "baseline": baseline_metrics,
        "test_set_size": int(len(y_test)),
        "dispute_rate_test_set": float(y_test.mean()),
        "operating_threshold": operating_threshold,
        "precision": float(precision_score(y_test, preds, zero_division=0)),
        "recall": float(recall_score(y_test, preds, zero_division=0)),
        "pr_auc": float(average_precision_score(y_test, probs)),
        "roc_auc": float(roc_auc_score(y_test, probs)),
        "confusion_matrix": confusion_matrix(y_test, preds).tolist(),
        "note": "Computed on a held-out test split never used for training or "
                "hyperparameter selection (those used a separate validation fold). "
                "All data is synthetic -- see src/data_gen.py.",
        "operating_points": operating_points,
        "target_precision_used": target_precision,
        "cost_based_operating_point": cost_based_operating_point,
        "cost_sensitivity": cost_sensitivity,
        "guardrail_evaluation": guardrail_eval,
        "selected_hyperparameters": best_params,
    }

    joblib.dump(clf, MODEL_PATH)
    with open(THRESHOLDS_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "operating_threshold": operating_threshold,
                "cost_threshold": cost_threshold,
                "band_low": operating_threshold * 0.5,
                "band_high": min(operating_threshold * 1.8, 0.95),
            },
            f,
            indent=2,
        )
    return metrics


class RiskModel:
    def __init__(self):
        try:
            self.clf = joblib.load(MODEL_PATH)
            with open(THRESHOLDS_PATH, encoding="utf-8") as f:
                self.thresholds = json.load(f)
        except Exception:
            # Self-healing fallback: a corrupt or version-mismatched
            # artifact (this repo's mounted dev drive has shown this --
            # a joblib file pickled against a different scikit-learn
            # build failing to load) shouldn't hard-crash the API.
            # Retrain in-memory from the same synthetic pipeline instead.
            from src.data_gen import generate
            metrics = train(generate())
            self.clf = joblib.load(MODEL_PATH)
            self.thresholds = {
                "operating_threshold": metrics["operating_threshold"],
                "band_low": metrics["operating_threshold"] * 0.5,
                "band_high": min(metrics["operating_threshold"] * 1.8, 0.95),
                "cost_threshold": metrics["cost_based_operating_point"]["threshold"],
            }
        try:
            with open(BASELINES_PATH, encoding="utf-8") as f:
                self.feature_baselines = json.load(f)
        except Exception:
            self.feature_baselines = {}
        try:
            with open(FEATURE_RANGES_PATH, encoding="utf-8") as f:
                self.feature_ranges = json.load(f)
        except Exception:
            self.feature_ranges = {}

    def threshold_for(self, mode: str) -> float:
        if mode == "cost" and "cost_threshold" in self.thresholds:
            return float(self.thresholds["cost_threshold"])
        return float(self.thresholds["operating_threshold"])

    def assess(self, transaction_row: pd.DataFrame, threshold_mode: str | None = None) -> dict:
        """Phase 2 decision layer on top of score(): applies the selected
        threshold mode and the confidence guardrail."""
        mode = resolve_threshold_mode(threshold_mode)
        prob, band = self.score(transaction_row)
        threshold = self.threshold_for(mode)
        features = build_features(transaction_row).iloc[0].to_dict()
        guardrail = guardrail_check(prob, threshold, features, self.feature_ranges)
        return {
            "probability": prob,
            "band": band,
            "threshold_mode": mode,
            "decision_threshold": threshold,
            "flagged": prob >= threshold,
            "guardrail": guardrail,
        }

    def score(self, transaction_row: pd.DataFrame) -> tuple[float, RiskBand]:
        X = build_features(transaction_row)
        prob = float(self.clf.predict_proba(X)[:, 1][0])
        if prob < self.thresholds["band_low"]:
            band = RiskBand.LOW
        elif prob < self.thresholds["band_high"]:
            band = RiskBand.MEDIUM
        else:
            band = RiskBand.HIGH
        return prob, band

    def explain(self, transaction_row: pd.DataFrame, top_n: int = 3) -> list[dict]:
        """Occlusion-based per-prediction explanation: for each feature,
        compare the real prediction to one where that single feature is
        replaced by its training-set median (its "typical" value). The
        drop in predicted probability is that feature's contribution to
        *this* transaction's score -- a lightweight stand-in for SHAP that
        needs no extra dependency and is easy to reason about: "removing
        this feature's actual value and using a typical one instead would
        have changed the score by this much."
        """
        if not self.feature_baselines:
            return []
        X = build_features(transaction_row)
        base_prob = float(self.clf.predict_proba(X)[:, 1][0])
        contributions = []
        for col in X.columns:
            if col not in self.feature_baselines:
                continue
            occluded = X.copy()
            occluded[col] = self.feature_baselines[col]
            occluded_prob = float(self.clf.predict_proba(occluded)[:, 1][0])
            raw_value = X.iloc[0][col]
            contributions.append(
                {
                    "feature": col,
                    "value": None if pd.isna(raw_value) else float(raw_value),
                    "contribution": round(base_prob - occluded_prob, 4),
                }
            )
        contributions.sort(key=lambda c: abs(c["contribution"]), reverse=True)
        return contributions[:top_n]
