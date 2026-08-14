#!/bin/bash
set -euo pipefail
mkdir -p /app/src/netpol
cat > /app/src/netpol/auditNetworkPolicies.js <<'JS'
function normalizeNamespace(value) {
  return String(value || "").trim().toLowerCase();
}

function isValidNamespaceName(value) {
  return Boolean(value) && !/\s/.test(String(value).trim());
}

function matchSelector(selector, labels = {}) {
  if (!selector || typeof selector !== "object") {
    return true;
  }

  const matchLabels = selector.matchLabels || {};
  for (const [key, expected] of Object.entries(matchLabels)) {
    if (labels[key] !== expected) {
      return false;
    }
  }

  const expressions = selector.matchExpressions || [];
  for (const expression of expressions) {
    const actual = labels[expression.key];
    switch (expression.operator) {
      case "In":
        if (!Array.isArray(expression.values) || !expression.values.includes(actual)) {
          return false;
        }
        break;
      case "NotIn":
        if (Array.isArray(expression.values) && expression.values.includes(actual)) {
          return false;
        }
        break;
      case "Exists":
        if (actual === undefined) {
          return false;
        }
        break;
      case "DoesNotExist":
        if (actual !== undefined) {
          return false;
        }
        break;
      default:
        return false;
    }
  }

  return true;
}

function matchesPeer(peer, policyNamespace, target) {
  if (!peer || typeof peer !== "object") {
    return false;
  }

  if (peer.ipBlock) {
    if (!target.external || !target.ip) {
      return false;
    }
    return matchesIpBlock(peer.ipBlock, target.ip);
  }

  if (!target.pod) {
    return false;
  }

  const namespaceSelector = peer.namespaceSelector;
  const podSelector = peer.podSelector;
  const namespaceMatches = !namespaceSelector || matchSelector(namespaceSelector, target.pod.namespaceLabels || {});
  const podMatches = !podSelector || matchSelector(podSelector, target.pod.labels || {});

  if (namespaceSelector && podSelector) {
    return namespaceMatches && podMatches;
  }
  if (namespaceSelector) {
    return namespaceMatches;
  }
  if (podSelector) {
    return target.pod.namespace === policyNamespace && podMatches;
  }

  return false;
}

function ipToNumber(address) {
  const parts = String(address).split(".").map((part) => Number(part));
  if (parts.length !== 4 || parts.some((part) => Number.isNaN(part) || part < 0 || part > 255)) {
    return null;
  }
  return ((parts[0] << 24) >>> 0) + ((parts[1] << 16) >>> 0) + ((parts[2] << 8) >>> 0) + parts[3];
}

function parseCidr(cidr) {
  const [address, prefixText] = String(cidr).split("/");
  const prefix = Number(prefixText);
  if (!address || Number.isNaN(prefix) || prefix < 0 || prefix > 32) {
    return null;
  }
  const ipNumber = ipToNumber(address);
  if (ipNumber === null) {
    return null;
  }
  const mask = prefix === 0 ? 0 : ((0xffffffff << (32 - prefix)) >>> 0);
  const network = (ipNumber & mask) >>> 0;
  return { network, mask, prefix };
}

function matchesIpBlock(ipBlock, address) {
  if (!ipBlock || !ipBlock.cidr) {
    return false;
  }
  const ipNumber = ipToNumber(address);
  if (ipNumber === null) {
    return false;
  }
  const cidr = parseCidr(ipBlock.cidr);
  if (!cidr) {
    return false;
  }
  const inSubnet = (ipNumber & cidr.mask) >>> 0 === cidr.network;
  if (!inSubnet) {
    return false;
  }
  if (Array.isArray(ipBlock.except)) {
    for (const exception of ipBlock.except) {
      const ex = parseCidr(exception);
      if (ex && ((ipNumber & ex.mask) >>> 0) === ex.network) {
        return false;
      }
    }
  }
  return true;
}

function normalizeProtocol(value) {
  const protocol = String(value || "").toUpperCase();
  if (protocol === "TCP" || protocol === "UDP") {
    return protocol;
  }
  return null;
}

function parsePort(portValue, allowNames = false) {
  if (typeof portValue === "number" && Number.isInteger(portValue) && portValue > 0 && portValue <= 65535) {
    return { kind: "number", value: portValue };
  }
  if (typeof portValue === "string" && /^\d+$/.test(portValue.trim())) {
    const numeric = Number(portValue);
    if (numeric > 0 && numeric <= 65535) {
      return { kind: "number", value: numeric };
    }
  }
  if (allowNames && typeof portValue === "string" && portValue.trim()) {
    return { kind: "name", value: portValue.trim() };
  }
  return null;
}

function portMatches(rulePort, checkPort, destinationPod) {
  const parsedRule = parsePort(rulePort.port, true);
  if (!parsedRule) {
    return false;
  }
  if (parsedRule.kind === "number") {
    if (rulePort.endPort === undefined) {
      return parsedRule.value === checkPort;
    }
    if (Number.isInteger(rulePort.endPort) && rulePort.endPort >= parsedRule.value) {
      return checkPort >= parsedRule.value && checkPort <= rulePort.endPort;
    }
  }
  if (parsedRule.kind === "name") {
    if (!destinationPod) {
      return false;
    }
    const resolved = destinationPod.ports.find((entry) => entry.name === parsedRule.value);
    return Boolean(resolved && resolved.port === checkPort);
  }
  return false;
}

function buildWorkloadRef(identifier, podsByKey, namespaceLookup) {
  if (typeof identifier !== "string") {
    return { valid: false };
  }
  const trimmed = identifier.trim();
  if (!trimmed) {
    return { valid: false };
  }
  if (trimmed.startsWith("external/")) {
    const externalId = trimmed.slice("external/".length);
    return {
      valid: true,
      external: true,
      id: trimmed,
      namespace: "external",
      ip: externalId
    };
  }
  const parts = trimmed.split("/");
  if (parts.length !== 2) {
    return { valid: false };
  }
  const namespace = normalizeNamespace(parts[0]);
  const name = parts[1];
  if (!namespace || !name || !namespaceLookup.has(namespace)) {
    return { valid: false };
  }
  const pod = podsByKey.get(`${namespace}/${name}`);
  if (!pod) {
    return { valid: false };
  }
  return {
    valid: true,
    external: false,
    id: trimmed,
    namespace,
    pod
  };
}

function policySupportsDirection(policy, direction) {
  if (Array.isArray(policy.policyTypes) && policy.policyTypes.length > 0) {
    return policy.policyTypes.includes(direction === "egress" ? "Egress" : "Ingress");
  }
  if (direction === "egress") {
    return Array.isArray(policy.egress) && policy.egress.length > 0;
  }
  return Array.isArray(policy.ingress) && policy.ingress.length > 0;
}

function policySelectsPod(policy, direction, pod) {
  if (!pod || !policy.podSelector || typeof policy.podSelector !== "object") {
    return false;
  }
  if (pod.namespace !== policy.namespace) {
    return false;
  }
  return matchSelector(policy.podSelector, pod.labels || {});
}

function policyRuleMatches(policy, direction, sourceRef, destinationRef, port, protocol) {
  const rules = direction === "egress" ? policy.egress : policy.ingress;
  if (!Array.isArray(rules)) {
    return false;
  }

  const targetRef = direction === "egress" ? destinationRef : sourceRef;
  const destinationPod = destinationRef.pod || null;

  for (const rule of rules) {
    if (!rule || typeof rule !== "object") {
      continue;
    }
    if (!Array.isArray(rule.ports) || rule.ports.length === 0) {
      const peers = direction === "egress" ? (rule.to || []) : (rule.from || []);
      if (peers.some((peer) => matchesPeer(peer, policy.namespace, targetRef))) {
        return true;
      }
      continue;
    }
    const portMatchesAny = rule.ports.some((rulePort) => {
      const ruleProtocol = normalizeProtocol(rulePort.protocol || "TCP");
      if (ruleProtocol !== protocol) {
        return false;
      }
      return portMatches(rulePort, port, destinationPod);
    });
    if (!portMatchesAny) {
      continue;
    }

    const peers = direction === "egress" ? (rule.to || []) : (rule.from || []);
    if (peers.some((peer) => matchesPeer(peer, policy.namespace, targetRef))) {
      return true;
    }
  }

  return false;
}

function evaluateDirection(policyList, direction, sourceRef, destinationRef, port, protocol) {
  const relevantPod = direction === "egress" ? sourceRef.pod : destinationRef.pod;
  if (!relevantPod) {
    return { allowed: false, matchedPolicies: [] };
  }

  const selectedPolicies = policyList.filter((policy) => policySupportsDirection(policy, direction) && policySelectsPod(policy, direction, relevantPod));
  if (selectedPolicies.length === 0) {
    return { allowed: true, matchedPolicies: [] };
  }

  const matchedPolicies = [];
  for (const policy of selectedPolicies) {
    if (policyRuleMatches(policy, direction, sourceRef, destinationRef, port, protocol)) {
      matchedPolicies.push(policy.identifier);
    }
  }

  return {
    allowed: matchedPolicies.length > 0,
    matchedPolicies: matchedPolicies.sort()
  };
}

function evaluateConnection(policyList, sourceRef, destinationRef, port, protocol) {
  if (sourceRef.external && destinationRef.external) {
    return { allowed: false, reason: "denied_by_both", matchedPolicies: [] };
  }

  if (sourceRef.external) {
    const ingress = evaluateDirection(policyList, "ingress", sourceRef, destinationRef, port, protocol);
    return {
      allowed: ingress.allowed,
      reason: ingress.allowed ? "allowed" : "denied_by_ingress",
      matchedPolicies: ingress.matchedPolicies
    };
  }

  if (destinationRef.external) {
    const egress = evaluateDirection(policyList, "egress", sourceRef, destinationRef, port, protocol);
    return {
      allowed: egress.allowed,
      reason: egress.allowed ? "allowed" : "denied_by_egress",
      matchedPolicies: egress.matchedPolicies
    };
  }

  const egress = evaluateDirection(policyList, "egress", sourceRef, destinationRef, port, protocol);
  const ingress = evaluateDirection(policyList, "ingress", sourceRef, destinationRef, port, protocol);
  const allowed = egress.allowed && ingress.allowed;
  let reason = "allowed";
  if (!allowed) {
    if (!egress.allowed && !ingress.allowed) {
      reason = "denied_by_both";
    } else if (!egress.allowed) {
      reason = "denied_by_egress";
    } else {
      reason = "denied_by_ingress";
    }
  }
  return {
    allowed,
    reason,
    matchedPolicies: [...new Set([...egress.matchedPolicies, ...ingress.matchedPolicies])].sort()
  };
}

export function auditNetworkPolicies(inventory, policies, expectations) {
  const invalidItems = [];
  const namespaceLookup = new Map();
  const podsByKey = new Map();
  const podList = [];

  const namespaces = Array.isArray(inventory?.namespaces) ? inventory.namespaces : [];
  for (const namespaceEntry of namespaces) {
    if (!namespaceEntry || typeof namespaceEntry !== "object") {
      invalidItems.push("namespace");
      continue;
    }
    const normalized = normalizeNamespace(namespaceEntry.name);
    if (!isValidNamespaceName(namespaceEntry.name) || !normalized) {
      invalidItems.push("namespace");
      continue;
    }
    if (!namespaceLookup.has(normalized)) {
      namespaceLookup.set(normalized, {
        name: normalized,
        labels: namespaceEntry.labels || {}
      });
    }
  }

  const pods = Array.isArray(inventory?.pods) ? inventory.pods : [];
  for (const podEntry of pods) {
    if (!podEntry || typeof podEntry !== "object" || !podEntry.name || !podEntry.namespace) {
      invalidItems.push("pod");
      continue;
    }
    const namespace = normalizeNamespace(podEntry.namespace);
    if (!namespaceLookup.has(namespace)) {
      invalidItems.push("pod");
      continue;
    }
    const normalizedPod = {
      namespace,
      name: podEntry.name,
      labels: podEntry.labels || {},
      namespaceLabels: namespaceLookup.get(namespace).labels || {},
      ports: Array.isArray(podEntry.ports) ? podEntry.ports : []
    };
    podList.push(normalizedPod);
    podsByKey.set(`${namespace}/${podEntry.name}`, normalizedPod);
  }

  const policyList = [];
  const policiesData = Array.isArray(policies) ? policies : [];
  for (const policyEntry of policiesData) {
    if (!policyEntry || typeof policyEntry !== "object") {
      invalidItems.push("policy");
      continue;
    }
    const namespace = normalizeNamespace(policyEntry.namespace);
    if (!policyEntry.name || !namespace || !namespaceLookup.has(namespace) || !policyEntry.podSelector || typeof policyEntry.podSelector !== "object") {
      invalidItems.push("policy");
      continue;
    }
    policyList.push({
      namespace,
      name: policyEntry.name,
      identifier: `${namespace}/${policyEntry.name}`,
      podSelector: policyEntry.podSelector,
      policyTypes: Array.isArray(policyEntry.policyTypes) ? policyEntry.policyTypes : null,
      ingress: Array.isArray(policyEntry.ingress) ? policyEntry.ingress : [],
      egress: Array.isArray(policyEntry.egress) ? policyEntry.egress : []
    });
  }

  const checksInput = Array.isArray(expectations) ? expectations : (expectations && Array.isArray(expectations.checks) ? expectations.checks : []);
  const checks = [];

  for (const expectation of checksInput) {
    if (!expectation || typeof expectation !== "object") {
      invalidItems.push("expectation");
      continue;
    }

    const sourceRef = buildWorkloadRef(expectation.source, podsByKey, namespaceLookup);
    const destinationRef = buildWorkloadRef(expectation.destination, podsByKey, namespaceLookup);
    const port = parsePort(expectation.port, false);
    const protocol = normalizeProtocol(expectation.protocol);
    const expected = typeof expectation.expected === "boolean" ? expectation.expected : null;

    if (!expectation.id || !sourceRef.valid || !destinationRef.valid || !port || !protocol || expected === null) {
      invalidItems.push("expectation");
      continue;
    }

    const evaluation = evaluateConnection(policyList, sourceRef, destinationRef, port.value, protocol);
    checks.push({
      id: expectation.id,
      source: expectation.source,
      destination: expectation.destination,
      port: port.value,
      protocol,
      expected,
      actual: evaluation.allowed,
      status: evaluation.allowed === expected ? "pass" : "fail",
      reason: evaluation.reason,
      matched_policies: evaluation.matchedPolicies
    });
  }

  checks.sort((a, b) => String(a.id).localeCompare(String(b.id)));

  const exposureMatrix = [];
  const namespaceSummary = [];
  const matrixMap = new Map();
  const namespaceSummaryMap = new Map();

  for (const check of checks) {
    const sourceNamespace = check.source.includes("external/") ? "external" : normalizeNamespace(check.source.split("/")[0]);
    const destinationNamespace = check.destination.includes("external/") ? "external" : normalizeNamespace(check.destination.split("/")[0]);

    const matrixKey = `${sourceNamespace}::${destinationNamespace}`;
    if (!matrixMap.has(matrixKey)) {
      matrixMap.set(matrixKey, { source_namespace: sourceNamespace, destination_namespace: destinationNamespace, checks: 0, allowed: 0, denied: 0 });
    }
    const matrixRow = matrixMap.get(matrixKey);
    matrixRow.checks += 1;
    if (check.actual) {
      matrixRow.allowed += 1;
    } else {
      matrixRow.denied += 1;
    }

    const summaryKey = destinationNamespace;
    if (!namespaceSummaryMap.has(summaryKey)) {
      namespaceSummaryMap.set(summaryKey, { namespace: summaryKey, checks: 0, pass: 0, fail: 0, allowed: 0, denied: 0 });
    }
    const summaryRow = namespaceSummaryMap.get(summaryKey);
    summaryRow.checks += 1;
    if (check.status === "pass") {
      summaryRow.pass += 1;
    } else {
      summaryRow.fail += 1;
    }
    if (check.actual) {
      summaryRow.allowed += 1;
    } else {
      summaryRow.denied += 1;
    }
  }

  exposureMatrix.push(...Array.from(matrixMap.values()).sort((a, b) => `${a.source_namespace}:${a.destination_namespace}`.localeCompare(`${b.source_namespace}:${b.destination_namespace}`)));
  namespaceSummary.push(...Array.from(namespaceSummaryMap.values()).sort((a, b) => a.namespace.localeCompare(b.namespace)));

  const summary = {
    checks: checks.length,
    pass: checks.filter((check) => check.status === "pass").length,
    fail: checks.filter((check) => check.status === "fail").length,
    allowed: checks.filter((check) => check.actual).length,
    denied: checks.filter((check) => !check.actual).length,
    invalid_items: invalidItems.length,
    namespaces: namespaceLookup.size,
    pods: podList.length,
    policies: policyList.length,
    external_checks: checks.filter((check) => check.source.includes("external/") || check.destination.includes("external/")).length
  };

  return {
    checks,
    exposure_matrix: exposureMatrix,
    namespace_summary: namespaceSummary,
    summary
  };
}
JS