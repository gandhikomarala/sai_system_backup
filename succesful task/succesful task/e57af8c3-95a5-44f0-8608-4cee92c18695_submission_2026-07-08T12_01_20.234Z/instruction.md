Build a Node.js CLI that audits Kubernetes NetworkPolicy reachability for a supplied cluster inventory, policy set, and list of expected traffic checks.

```bash
node /app/src/cli.js --inventory /app/data/inventory.json --policies /app/data/policies.json --expectations /app/data/expectations.json --output /app/output/netpol-report.json
```

Input data is at `/tests/fixtures/config/`. The CLI reads three JSON inputs, evaluates every valid expectation, and writes a deterministic JSON report. Create the output directory if it does not exist.

## Inputs

**Inventory** describes namespaces, pods, and external endpoints. External endpoints use identifier format `external/<ip>`.

**Policies** are `networking.k8s.io/v1` NetworkPolicy JSON objects. Support `matchLabels`, `matchExpressions` (In/NotIn/Exists/DoesNotExist), empty selectors, `ipBlock.cidr` with `except`, named ports, numeric ports with `endPort` ranges, and default protocol TCP.

**Expectations** is a JSON array of traffic checks with id, source, destination, port, protocol, and expected boolean. Discard invalid items; count them in `summary.invalid_items`.

## Output

JSON with keys: `checks`, `exposure_matrix`, `namespace_summary`, `summary`. Sort checks by id, matrix by namespaces, summary by namespace. All fields use exact key ordering as specified.

## Semantics

- A policy selects destination pods for ingress and source pods for egress.
- If `policyTypes` omitted: Ingress present by default, Egress present when policy has egress section.
- No selecting policy for a direction means allowed by default.
- Any matching allow rule in any selected policy allows that direction.
- Connection allowed only when source egress AND destination ingress both allowed.
- For external destinations, only source egress required. For external sources, only destination ingress required.
- Peer with only `podSelector` is limited to policy's own namespace.
- Peer with only `namespaceSelector` matches all pods in matching namespaces.
- Peer with both matches pods satisfying both constraints.
- External endpoints do not match podSelector or namespaceSelector.
