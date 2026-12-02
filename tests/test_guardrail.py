"""Phase 2: confidence guardrail routes uncertain or out-of-range scores to REVIEW."""
import math

from fastapi.testclient import TestClient

import src.model as model_module
from src.api import app
from src.data_gen import generate
from src.model import guardrail_check

client = TestClient(app)
RANGES = {"amount": [50.0, 2000.0], "ticket_size_ratio": [0.2, 6.0]}


def test_clear_score_in_range_is_auto():
    g = guardrail_check(0.80, 0.20, {"amount": 500.0, "ticket_size_ratio": 1.0}, RANGES)
    assert g == {"action": "AUTO", "reasons": []}


def test_score_near_threshold_goes_to_review():
    g = guardrail_check(0.22, 0.20, {"amount": 500.0}, RANGES)
    assert g["action"] == "REVIEW"
    assert g["reasons"][0].startswith("low_confidence")


def test_margin_boundary_is_auto():
    # exactly `margin` away is treated as confident (strict inequality)
    g = guardrail_check(0.50, 0.25, {}, RANGES, margin=0.25)  # binary-exact floats
    assert g["action"] == "AUTO"


def test_out_of_range_feature_goes_to_review():
    g = guardrail_check(0.90, 0.20, {"amount": 50000.0, "ticket_size_ratio": 1.0}, RANGES)
    assert g["action"] == "REVIEW"
    assert any(r.startswith("out_of_distribution: amount") for r in g["reasons"])


def test_missing_and_nan_features_are_not_flagged():
    g = guardrail_check(0.90, 0.20, {"amount": None, "ticket_size_ratio": math.nan}, RANGES)
    assert g["action"] == "AUTO"


def test_train_reports_guardrail_evaluation(tmp_path, monkeypatch):
    monkeypatch.setattr(model_module, "MODEL_PATH", tmp_path / "model.joblib")
    monkeypatch.setattr(model_module, "THRESHOLDS_PATH", tmp_path / "thresholds.json")
    monkeypatch.setattr(model_module, "BASELINES_PATH", tmp_path / "feature_baselines.json")
    monkeypatch.setattr(model_module, "FEATURE_RANGES_PATH", tmp_path / "feature_ranges.json")
    monkeypatch.setattr(model_module, "ARTIFACT_DIR", tmp_path)
    metrics = model_module.train(generate(n_transactions=3000, seed=7))
    g = metrics["guardrail_evaluation"]
    assert 0.0 <= g["routed_to_review_pct"] <= 1.0
    assert (tmp_path / "feature_ranges.json").exists()


def test_score_endpoint_returns_guardrail():
    payload = {
        "transaction_id": "TXN-GR-1", "customer_id": "C1", "merchant_id": "M1",
        "amount": 250000, "currency": "INR", "timestamp": "2026-08-29T10:00:00Z",
        "category": "physical", "delivery_confirmed": True, "days_to_deliver": 3,
        "customer_txn_count_90d": 5, "customer_avg_amount_90d": 400,
    }
    r = client.post("/score", json=payload)
    assert r.status_code == 200
    body = r.json()
    # a 2.5-lakh transaction is far outside anything in the training data
    assert body["guardrail"]["action"] == "REVIEW"
    assert any("out_of_distribution" in reason for reason in body["guardrail"]["reasons"])
