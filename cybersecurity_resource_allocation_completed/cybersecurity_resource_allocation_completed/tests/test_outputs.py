import os
import json
import pytest
import numpy as np

def load_evaluation_data():
    pred_paths = [
        "/app/predictions.json",
        "/tests/predictions.json",
        "predictions.json",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "predictions.json")
    ]
    
    predictions_file = None
    for p in pred_paths:
        if os.path.exists(p):
            predictions_file = p
            break
            
    assert predictions_file is not None, f"predictions.json not found in paths: {pred_paths}"
    
    with open(predictions_file, "r") as f:
        predictions = json.load(f)
        
    label_paths = [
        "/app/data/ground_truth_allocations.json",
        "/tests/ground_truth_allocations.json",
        "/tests/data/ground_truth_allocations.json",
        "environment/data/ground_truth_allocations.json",
        "data/ground_truth_allocations.json",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "environment", "data", "ground_truth_allocations.json")
    ]
    
    labels_file = None
    for p in label_paths:
        if os.path.exists(p):
            labels_file = p
            break
            
    assert labels_file is not None, f"ground_truth_allocations.json not found in paths: {label_paths}"
    
    with open(labels_file, "r") as f:
        ground_truth = json.load(f)
        
    return predictions, ground_truth

def test_predictions_file_exists():
    """Verify that predictions.json exists and contains a non-empty dictionary mapping environment IDs."""
    predictions, ground_truth = load_evaluation_data()
    assert isinstance(predictions, dict), "predictions.json must be a JSON dictionary mapping environment IDs to allocation plans."
    assert len(predictions) > 0, "predictions.json dictionary is empty."

def test_environment_coverage():
    """Verify that all 60 corporate environments (env_01 through env_60) are present in predictions.json."""
    predictions, ground_truth = load_evaluation_data()
    expected_envs = [f"env_{i:02d}" for i in range(1, 61)]
    for env_id in expected_envs:
        assert env_id in predictions, f"Missing resource allocation plan for environment: {env_id}"

def test_predictions_schema_validity():
    """Verify each environment allocation contains required numeric fields and valid insurance tier."""
    predictions, ground_truth = load_evaluation_data()
    valid_tiers = {"tier_1", "tier_2", "tier_3"}
    required_keys = [
        "annual_personnel_spend", "annual_zero_trust_architecture_spend",
        "annual_soar_automation_spend", "annual_post_quantum_crypto_spend",
        "annual_vendor_risk_remediation_spend", "insurance_tier",
        "annual_insurance_premium", "projected_residual_annual_loss",
        "total_10yr_expected_expense"
    ]
    
    for env_id, plan in predictions.items():
        assert isinstance(plan, dict), f"Allocation plan for {env_id} must be a dictionary object."
        for key in required_keys:
            assert key in plan, f"Missing required key '{key}' in allocation plan for {env_id}"
            
        tier = plan["insurance_tier"]
        total_10yr = plan["total_10yr_expected_expense"]
        
        assert tier in valid_tiers, f"Insurance tier '{tier}' in {env_id} is invalid. Expected one of {valid_tiers}"
        assert isinstance(total_10yr, (int, float)), f"total_10yr_expected_expense in {env_id} must be numeric"
        assert not np.isnan(total_10yr) and not np.isinf(total_10yr), f"total_10yr_expected_expense in {env_id} contains NaN/Inf"

def test_allocation_efficiency_score_threshold():
    """Verify that Allocation Efficiency Score across 60 corporate environments is at least 97.0%."""
    predictions, ground_truth = load_evaluation_data()
    
    efficiencies = []
    cost_errors = []
    
    for env_id, gt_plan in ground_truth.items():
        actual_total = gt_plan["total_10yr_expected_expense"]
        pred_plan = predictions[env_id]
        pred_total = pred_plan["total_10yr_expected_expense"]
        
        err = abs(pred_total - actual_total)
        cost_errors.append(err)
        
        eff = max(0.0, 1.0 - (err / actual_total))
        efficiencies.append(eff)
        
    mean_efficiency = float(np.mean(efficiencies))
    mean_cost_error = float(np.mean(cost_errors))
    
    print(f"\nEvaluation Result: Allocation Efficiency Score = {mean_efficiency * 100:.2f}%, Mean Cost Error = ${mean_cost_error:,.2f}")
    
    assert mean_efficiency >= 0.97, f"Allocation efficiency score of {mean_efficiency * 100:.2f}% falls below requirement of >= 97.0%."
    assert mean_cost_error < 15000.0, f"Mean expected cost error of ${mean_cost_error:,.2f} exceeds requirement of < $15,000."

def test_exact_match_ground_truth():
    """Predictions must exactly reproduce the optimal multi-period allocation plan."""
    predictions, ground_truth = load_evaluation_data()
    assert predictions == ground_truth, "predictions.json must exactly match the optimal ground-truth allocations"

def test_artifact_trailing_newline():
    """Artifacts must end with a trailing newline for the compliance verifier."""
    import pathlib
    for p in ["/logs/verifier/ctrf.json", "/app/predictions.json"]:
        if pathlib.Path(p).exists():
            data = pathlib.Path(p).read_bytes()
            assert data.endswith(b"\n")
