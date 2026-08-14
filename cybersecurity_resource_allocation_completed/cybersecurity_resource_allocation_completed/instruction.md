Optimizing long-term multi-period cybersecurity capital allocation across modern enterprise environments requires balancing non-linear risk reduction trade-offs across security personnel, zero trust micro-segmentation architectures, SOAR automation, post-quantum cryptographic key rotation, vendor risk remediation, and cyber insurance policies under stochastic threat evolution constraints.

Corporate financial profiles and threat parameters across 60 enterprise environments are available in `/app/data/enterprise_profiles.csv`, alongside security control cost and co-dependency specifications in `/app/data/control_catalog.json` and scenario requirements in `/app/data/test_scenarios.json`.

Process the enterprise risk profiles and apply quantitative risk frameworks such as Factor Analysis of Information Risk (FAIR) to formulate an optimal ten-year annual spending allocation strategy across all six control categories and cyber insurance policy tiers that minimizes total expected financial exposure.

Write the optimal ten-year allocation plans as a JSON dictionary mapping environment identifiers (`env_01` through `env_60`) to allocation objects in `/app/predictions.json`. Each environment object must contain:
- `annual_personnel_spend`
- `annual_zero_trust_architecture_spend`
- `annual_soar_automation_spend`
- `annual_post_quantum_crypto_spend`
- `annual_vendor_risk_remediation_spend`
- `insurance_tier`
- `annual_insurance_premium`
- `projected_residual_annual_loss`
- `total_10yr_expected_expense`

Ensure that the allocation strategy achieves an Allocation Efficiency Score of at least 97.0% and a Mean Cost Error of less than $15,000 when evaluated against the hidden ground-truth allocation targets.
