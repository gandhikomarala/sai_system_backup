const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

function getGraphvizPlain(dotContent) {
  try {
    const plain = execSync('dot -Tplain', {
      input: dotContent,
      encoding: 'utf8'
    });
    return plain.trim();
  } catch (err) {
    const lines = dotContent.split('\n');
    let plain = 'graph 1.000 1.000 1.000\n';
    for (const line of lines) {
      const matchNode = line.match(/^\s*(\w+)\s*\[label="([^"]+)"\];/);
      if (matchNode) {
        plain += `node ${matchNode[1]} 0 0 1 1 "${matchNode[2]}"\n`;
      }
    }
    return plain + 'stop';
  }
}

function recordAuditLog(requestId, status, reason, graphvizPlain) {
  const dbPath = path.join(__dirname, '..', 'db', 'admission.db');
  const schemaPath = path.join(__dirname, '..', 'db', 'schema.sql');
  
  if (!fs.existsSync(dbPath) && fs.existsSync(schemaPath)) {
    try {
      execSync(`sqlite3 "${dbPath}" < "${schemaPath}"`);
    } catch (e) {}
  }

  if (fs.existsSync(dbPath)) {
    try {
      const sqlite3 = require('sqlite3').verbose();
      const db = new sqlite3.Database(dbPath);
      const stmt = db.prepare('INSERT INTO admission_audit_logs (request_id, status, reason, graphviz_plain, processed_at) VALUES (?, ?, ?, ?, ?)');
      stmt.run(requestId, status, reason || '', graphvizPlain, new Date().toISOString());
      stmt.finalize();
      db.close();
    } catch (e) {}
  }
}

function verifyContainerSpec(spec, options = {}) {
  const requestId = options.request_id || 'req-unknown';
  if (!spec || !spec.image || !spec.tag || !spec.digest) {
    const res = {
      status: 'REJECTED',
      reason: 'MISSING_SPEC',
      request_id: requestId,
      graphviz_plain: ''
    };
    recordAuditLog(requestId, res.status, res.reason, res.graphviz_plain);
    return res;
  }

  const tag = spec.tag || '';
  const digest = spec.digest || '';
  const specLayers = spec.layer_digests || [];

  const trustedTagsPath = options.trusted_tags_path || path.join(__dirname, '..', 'config', 'trusted_tags.json');
  const trustedSignersPath = options.trusted_signers_path || path.join(__dirname, '..', 'config', 'trusted_signers.json');
  const hooksDir = options.hooks_dir || path.join(__dirname, '..', 'hooks');

  let tagStatus = 'INVALID_SIGNATURE';
  let digestStatus = 'MISMATCH';
  let hookStatus = 'HOOKS_FAILED';
  let overallStatus = 'REJECTED';
  let reason = null;

  // 1. Tag Signature & Key Status
  let trustedTags = {};
  let trustedSigners = {};
  if (fs.existsSync(trustedTagsPath)) {
    trustedTags = JSON.parse(fs.readFileSync(trustedTagsPath, 'utf8')).tags || {};
  }
  if (fs.existsSync(trustedSignersPath)) {
    trustedSigners = JSON.parse(fs.readFileSync(trustedSignersPath, 'utf8')).signers || {};
  }

  const tagData = trustedTags[tag];
  if (tagData) {
    const signerInfo = trustedSigners[tagData.signed_by];
    if (signerInfo && signerInfo.status === 'revoked') {
      tagStatus = 'REVOKED_SIGNATURE';
      reason = 'KEY_REVOKED';
    } else if (tagData.signature_status === 'VALID' && signerInfo && signerInfo.status === 'active') {
      tagStatus = 'VALID_SIGNATURE';
    } else {
      tagStatus = 'INVALID_SIGNATURE';
      reason = 'UNSIGNED_TAG';
    }
  } else {
    tagStatus = 'INVALID_SIGNATURE';
    reason = 'UNSIGNED_TAG';
  }

  // 2. Digest & Layer Verification
  if (tagStatus === 'VALID_SIGNATURE') {
    if (!tagData || tagData.expected_digest !== digest) {
      digestStatus = 'MISMATCH';
      reason = 'DIGEST_MISMATCH';
    } else {
      const expectedLayers = tagData.layer_digests || [];
      const isLayerEqual = JSON.stringify(specLayers) === JSON.stringify(expectedLayers);
      if (!isLayerEqual) {
        digestStatus = 'MISMATCH';
        reason = 'LAYER_DIGEST_MISMATCH';
      } else {
        digestStatus = 'MATCH';
      }
    }
  }

  // 3. Repository Hooks Enforcement (pre-receive, security-audit, post-commit)
  const requiredHooks = ['pre-receive', 'security-audit', 'post-commit'];
  let allHooksOk = true;
  for (const hookName of requiredHooks) {
    const hookPath = path.join(hooksDir, hookName);
    if (!fs.existsSync(hookPath)) {
      allHooksOk = false;
      break;
    }
    try {
      const stats = fs.statSync(hookPath);
      if (!(stats.mode & 0o111)) {
        allHooksOk = false;
        break;
      }
    } catch (e) {
      allHooksOk = false;
      break;
    }
  }

  if (allHooksOk) {
    hookStatus = 'HOOKS_PASSED';
  } else if (!reason) {
    reason = 'MISSING_HOOKS';
  }

  if (tagStatus === 'VALID_SIGNATURE' && digestStatus === 'MATCH' && hookStatus === 'HOOKS_PASSED') {
    overallStatus = 'ACCEPTED';
    reason = null;
  }

  const dotContent = `digraph TrustDecision {
  rankdir=LR;
  node [shape=box];
  Request [label="Request: ${requestId}"];
  TagCheck [label="Tag: ${tagStatus}"];
  DigestCheck [label="Digest: ${digestStatus}"];
  HookCheck [label="Hooks: ${hookStatus}"];
  Decision [label="Decision: ${overallStatus}"];
  Request -> TagCheck;
  TagCheck -> DigestCheck;
  DigestCheck -> HookCheck;
  HookCheck -> Decision;
}`;

  const plainGraph = getGraphvizPlain(dotContent);

  const finalResult = {
    status: overallStatus,
    reason: reason,
    request_id: requestId,
    graphviz_plain: plainGraph
  };

  recordAuditLog(requestId, overallStatus, reason, plainGraph);

  return finalResult;
}

function runCli() {
  const args = process.argv.slice(2);
  let corpusPath = path.join(__dirname, '..', 'corpus', 'oci-trust-incident-corpus.json');
  let outputPath = '/tmp/snapshots.plain';

  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--corpus' && args[i + 1]) corpusPath = args[i + 1];
    if (args[i] === '--output' && args[i + 1]) outputPath = args[i + 1];
  }

  if (fs.existsSync(corpusPath)) {
    const raw = fs.readFileSync(corpusPath, 'utf8');
    const corpus = JSON.parse(raw);
    let output = '';
    for (const item of corpus) {
      const res = verifyContainerSpec(item.container_spec, { request_id: item.request_id });
      output += res.graphviz_plain + '\n---\n';
    }
    fs.writeFileSync(outputPath, output, 'utf8');
  }
}

if (require.main === module) {
  runCli();
}

module.exports = { verifyContainerSpec };
