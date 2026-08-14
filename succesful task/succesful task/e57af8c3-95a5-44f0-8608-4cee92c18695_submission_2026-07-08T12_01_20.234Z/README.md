# Kubernetes Network Policy Auditor

## Task Description

Build a Node.js CLI that audits Kubernetes NetworkPolicy reachability for a supplied cluster inventory, policy set, and list of expected traffic checks.

## Difficulty Rationale

This task requires understanding Kubernetes NetworkPolicy semantics including matchExpressions, defaulted policyTypes, same-namespace podSelector semantics, named ports, endPort ranges, ipBlock exceptions, and external endpoints. The agent must implement correct reachability logic and produce a deterministic JSON report.

## Verification Approach

The verifier runs the CLI against test fixtures and checks:
- Output JSON structure and key ordering
- Correct reachability decisions for various policy scenarios
- Deterministic output across repeated runs

## Solution Approach

The solution implements a NetworkPolicy reconciler that:
1. Parses inventory, policies, and expectations from JSON
2. Evaluates each expectation against the policy set
3. Produces a structured report with checks, exposure matrix, namespace summary, and summary
