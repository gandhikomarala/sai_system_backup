CREATE TABLE IF NOT EXISTS trusted_signers (
    fingerprint TEXT PRIMARY KEY,
    signer_name TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trusted_tags (
    tag_name TEXT PRIMARY KEY,
    signed_by TEXT NOT NULL,
    signature_status TEXT NOT NULL,
    manifest_digest TEXT NOT NULL,
    layer_digests TEXT NOT NULL,
    FOREIGN KEY(signed_by) REFERENCES trusted_signers(fingerprint)
);

CREATE TABLE IF NOT EXISTS admission_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT,
    graphviz_plain TEXT NOT NULL,
    processed_at TEXT NOT NULL
);

-- Seed initial signers
INSERT OR REPLACE INTO trusted_signers (fingerprint, signer_name, status) VALUES
('KEY-FINGERPRINT-SEC-01', 'Release Engineering CA', 'active'),
('KEY-FINGERPRINT-OLD-99', 'Legacy Compromised Key', 'revoked');

-- Seed initial tags
INSERT OR REPLACE INTO trusted_tags (tag_name, signed_by, signature_status, manifest_digest, layer_digests) VALUES
('v1.2.0', 'KEY-FINGERPRINT-SEC-01', 'VALID', 'sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', '["sha256:layer100", "sha256:layer101"]'),
('v1.1.9-revoked', 'KEY-FINGERPRINT-OLD-99', 'VALID', 'sha256:7777777777777777777777777777777777777777777777777777777777777777', '["sha256:layer001"]'),
('v1.2.1-forged', 'UNKNOWN', 'UNSIGNED', 'sha256:bad1111111111111111111111111111111111111111111111111111111111111', '["sha256:badlayer"]'),
('v1.2.2-tampered', 'KEY-FINGERPRINT-SEC-01', 'VALID', 'sha256:9999999999999999999999999999999999999999999999999999999999999999', '["sha256:layer100"]');
