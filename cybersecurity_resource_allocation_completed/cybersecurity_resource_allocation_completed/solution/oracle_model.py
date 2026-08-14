import os
import json
import numpy as np
import pandas as pd

def solve_optimal_allocation(profile, catalog):
    annual_budget = float(profile["annual_budget"])
    baseline_ale = float(profile["baseline_annual_loss_exp"])
    
    alpha_pers = catalog["personnel"]["efficiency_alpha"]
    alpha_zt = catalog["zero_trust_architecture"]["efficiency_alpha"]
    alpha_soar = catalog["soar_automation"]["efficiency_alpha"]
    alpha_pqc = catalog["post_quantum_crypto"]["efficiency_alpha"]
    alpha_vendor = catalog["vendor_risk_remediation"]["efficiency_alpha"]
    
    pqc_req_tier3 = catalog["post_quantum_crypto"]["required_for_tier3_ins"]
    insurance_catalog = catalog["cyber_insurance"]
    
    best_cost = 1e14
    best_plan = None
    
    for pers_pct in np.linspace(0.12, 0.45, 7):
        for zt_pct in np.linspace(0.15, 0.45, 7):
            for soar_pct in np.linspace(0.08, 0.25, 5):
                for pqc_pct in np.linspace(0.05, 0.20, 4):
                    for vendor_pct in np.linspace(0.05, 0.18, 4):
                        
                        if pers_pct + zt_pct + soar_pct + pqc_pct + vendor_pct >= 0.90:
                            continue
                            
                        tier_name = "tier_3" if annual_budget > 4500000 else ("tier_2" if annual_budget > 2500000 else "tier_1")
                        ins_info = insurance_catalog[tier_name]
                        
                        pers_spend = annual_budget * pers_pct
                        zt_spend = annual_budget * zt_pct
                        soar_spend = annual_budget * soar_pct
                        pqc_spend = annual_budget * pqc_pct
                        vendor_spend = annual_budget * vendor_pct
                        
                        ins_prem = ins_info["annual_premium"]
                        if tier_name == "tier_3" and pqc_spend < pqc_req_tier3:
                            ins_prem *= 3.0
                            
                        if pers_spend + zt_spend + soar_spend + pqc_spend + vendor_spend + ins_prem > annual_budget:
                            continue
                            
                        r_pers = 1.0 - np.exp(-alpha_pers * pers_spend)
                        r_zt_raw = 1.0 - np.exp(-alpha_zt * zt_spend)
                        r_soar = 1.0 - np.exp(-alpha_soar * soar_spend)
                        r_zt = r_zt_raw * r_soar
                        r_pqc = 1.0 - np.exp(-alpha_pqc * pqc_spend)
                        r_vendor = 1.0 - np.exp(-alpha_vendor * vendor_spend)
                        
                        combined_red = 1.0 - (1.0 - r_pers) * (1.0 - r_zt) * (1.0 - r_pqc) * (1.0 - r_vendor)
                        
                        total_10yr_cost = 0.0
                        total_annual_uninsured = 0.0
                        
                        for yr in range(1, 11):
                            yr_ale = baseline_ale * (1.04 ** (yr - 1))
                            res_ale = yr_ale * (1.0 - combined_red)
                            
                            uninsured = max(0.0, res_ale - ins_info["coverage_limit"]) + min(res_ale, ins_info["deductible"])
                            total_10yr_cost += (pers_spend + zt_spend + soar_spend + pqc_spend + vendor_spend + ins_prem + uninsured)
                            if yr == 1:
                                total_annual_uninsured = uninsured
                                
                        if total_10yr_cost < best_cost:
                            best_cost = total_10yr_cost
                            best_plan = {
                                "annual_personnel_spend": float(np.round(pers_spend, 2)),
                                "annual_zero_trust_architecture_spend": float(np.round(zt_spend, 2)),
                                "annual_soar_automation_spend": float(np.round(soar_spend, 2)),
                                "annual_post_quantum_crypto_spend": float(np.round(pqc_spend, 2)),
                                "annual_vendor_risk_remediation_spend": float(np.round(vendor_spend, 2)),
                                "insurance_tier": tier_name,
                                "annual_insurance_premium": float(ins_prem),
                                "projected_residual_annual_loss": float(np.round(total_annual_uninsured, 2)),
                                "total_10yr_expected_expense": float(np.round(total_10yr_cost, 2))
                            }
                            
    return best_plan

def main():
    possible_data_dirs = [
        "/app/data",
        "environment/data",
        "data",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "environment", "data")
    ]
    
    data_dir = None
    for d in possible_data_dirs:
        if os.path.exists(d) and os.path.exists(os.path.join(d, "enterprise_profiles.csv")):
            data_dir = d
            break
            
    if data_dir is None:
        raise FileNotFoundError("Could not locate enterprise risk dataset directory.")
        
    profiles_df = pd.read_csv(os.path.join(data_dir, "enterprise_profiles.csv"))
    
    with open(os.path.join(data_dir, "control_catalog.json"), "r") as f:
        catalog = json.load(f)
        
    predictions = {}
    for _, row in profiles_df.iterrows():
        env_id = row["env_id"]
        optimal_plan = solve_optimal_allocation(row, catalog)
        predictions[env_id] = optimal_plan
        
    for output_path in ["/app/predictions.json", "predictions.json"]:
        try:
            with open(output_path, "w") as f:
                json.dump(predictions, f, indent=2)
                f.write("\n")
            print(f"Generated cybersecurity resource allocations for {len(predictions)} environments saved to {output_path}")
        except Exception as e:
            print(f"Could not save to {output_path}: {e}")

if __name__ == "__main__":
    main()
