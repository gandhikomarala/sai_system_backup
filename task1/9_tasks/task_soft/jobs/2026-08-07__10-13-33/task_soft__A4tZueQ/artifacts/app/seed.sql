INSERT OR REPLACE INTO branch_policies (branch_name, allowed_tag_pattern, require_git_verification, allowed_registry) VALUES
('main', 'v*', 1, 'registry.internal'),
('release/*', 'v*', 1, 'registry.internal'),
('staging', 'stg-*', 0, 'registry.internal');

INSERT OR REPLACE INTO registry_allowlist (registry_url, is_active) VALUES
('registry.internal', 1),
('quay.internal', 1);
