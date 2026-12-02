"""Phase 2: selectable threshold mode (precision floor vs. expected cost)."""
import pytest
from fastapi.testclient import TestClient

import src.model as model_module
from src.api import app
from src.data_gen import generate

client = TestClient(app)

SCORE_PAYLOAD = {
    "transaction_id": "TXN-MODE-1", "customer_id": "C1", "merchant_id": "M1",
    "amount": 3000, "currency": "INR", "timestamp": "2026-08-29T10:00:00Z",
    "category": "digital", "delivery_confirmed": False, "is_subscription": False,
    "ip_country": "US", "billing_country": "IN",
    "customer_txn_count_90d": 0, "customer_dispute_count_lifetime": 0,
    "customer_refund_count_90d": 0, "customer_avg_amount_90d": 0,
}


def _patch_artifacts(tmp_path, monkeypatch):
    monkeypatch.setattr(model_module, "MODEL_PATH", tmp_path / "model.joblib")
    monkeypatch.setattr(model_module, "THRESHOLDS_PATH", tmp_path / "thresholds.json")
    monkeypatch.setattr(model_module, "BASELINES_PATH", tmp_path / "feature_baselines.json")
    monkeypatch.setattr(model_module, "FEATURE_RANGES_PATH", tmp_path / "feature_ranges.json")
    monkeypatch.setattr(model_module, "ARTIFACT_DIR", tmp_path)


def test_default_mode_is_precision_floor(monkeypatch):
    monkeypatch.delenv("THRESHOLD_MODE", raising=False)
    assert model_module.resolve_threshold_mode() == "precision_floor"


def test_env_var_selects_cost_mode(monkeypatch):
    monkeypatch.setenv("THRESHOLD_MODE", "cost")
    assert model_module.resolve_threshold_mode() == "cost"


def test_request_overrides_env(monkeypatch):
    monkeypatch.setenv("THRESHOLD_MODE", "cost")
    assert model_module.resolve_threshold_mode("precision_floor") == "precision_floor"


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        model_module.resolve_threshold_mode("yolo")


def test_both_thresholds_persisted_and_selectable(tmp_path, monkeypatch):
    _patch_artifacts(tmp_path, monkeypatch)
    df = generate(n_transactions=1500, seed=7)
    metrics = model_module.train(df)
    risk_model = model_module.RiskModel()
    assert risk_model.threshold_for("precision_floor") == pytest.approx(metrics["operating_threshold"])
    assert risk_model.threshold_for("cost") == pytest.approx(
        metrics["cost_based_operating_point"]["threshold"], abs=1e-4
    )
    cost = risk_model.assess(df.iloc[[0]], "cost")
    floor = risk_model.assess(df.iloc[[0]], "precision_floor")
    assert cost["threshold_mode"] == "cost" and floor["threshold_mode"] == "precision_floor"
    # same transaction, same probability -- only the decision line moves
    assert cost["probability"] == floor["probability"]


def test_cost_threshold_rises_with_false_positive_cost(tmp_path, monkeypatch):
    """The sensitivity sweep must behave like economics says it should: the
    dearer a false alarm, the higher (stricter) the cost-optimal threshold."""
    _patch_artifacts(tmp_path, monkeypatch)
    df = generate(n_transactions=3000, seed=7)
    sweep = model_module.train(df)["cost_sensitivity"]
    assert [row["fp_cost"] for row in sweep] == list(model_module.FP_COST_SENSITIVITY_GRID)
    thresholds = [row["cost_threshold"] for row in sweep]
    assert thresholds == sorted(thresholds)
    for row in sweep:
        # by construction the cost-mode threshold is never worse than the
        # precision-floor threshold under the same cost assumption
        assert row["expected_cost_cost_mode"] <= row["expected_cost_precision_floor_mode"] + 1e-6


def test_score_endpoint_honours_threshold_mode():
    r = client.post("/score?threshold_mode=cost", json=SCORE_PAYLOAD)
    assert r.status_code == 200
    body = r.json()
    assert body["threshold_mode"] == "cost"
    assert body["flagged"] == (body["dispute_probability"] >= body["decision_threshold"])


def test_score_endpoint_rejects_unknown_mode():
    r = client.post("/score?threshold_mode=yolo", json=SCORE_PAYLOAD)
    assert r.status_code == 422
