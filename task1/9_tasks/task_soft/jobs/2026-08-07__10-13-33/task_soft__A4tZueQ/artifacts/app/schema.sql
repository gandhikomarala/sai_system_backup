CREATE TABLE IF NOT EXISTS branch_policies (
    branch_name TEXT PRIMARY KEY,
    allowed_tag_pattern TEXT NOT NULL,
    require_git_verification INTEGER NOT NULL DEFAULT 1,
    allowed_registry TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS registry_allowlist (
    registry_url TEXT PRIMARY KEY,
    is_active INTEGER NOT NULL DEFAULT 1
);
