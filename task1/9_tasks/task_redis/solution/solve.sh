#!/bin/bash
set -eo pipefail

cat << 'EOF' > /app/src/bootcache/aof_parser.py
import re
from typing import Dict, Any, List, Optional


class AOFParser:
    """Robust RESP Protocol parser for damaged Redis AOF streams."""

    def __init__(self, aof_path: str):
        self.aof_path = aof_path

    def parse(self) -> Dict[str, Any]:
        extracted_data: Dict[str, Any] = {}
        ttls: Dict[str, int] = {}

        try:
            with open(self.aof_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [line.rstrip("\r\n") for line in f.readlines()]
        except FileNotFoundError:
            return extracted_data

        i = 0
        n = len(lines)

        while i < n:
            line = lines[i]
            if not line or not line.startswith("*"):
                i += 1
                continue

            i += 1
            tokens = []
            while i < n and not lines[i].startswith("*"):
                if lines[i].startswith("$"):
                    i += 1
                    if i < n:
                        tokens.append(lines[i])
                        i += 1
                else:
                    i += 1

            if tokens:
                cmd = tokens[0].upper()
                if cmd == "SET" and len(tokens) >= 3:
                    extracted_data[tokens[1]] = tokens[2]
                elif cmd == "HSET" and len(tokens) >= 4:
                    extracted_data[tokens[1]] = {tokens[2]: tokens[3]}
                elif cmd == "HMSET" and len(tokens) >= 3:
                    field_dict = {}
                    for k_idx in range(2, len(tokens) - 1, 2):
                        field_dict[tokens[k_idx]] = tokens[k_idx + 1]
                    extracted_data[tokens[1]] = field_dict
                elif cmd == "ZADD" and len(tokens) >= 4:
                    z_items = []
                    for k_idx in range(2, len(tokens) - 1, 2):
                        try:
                            score = float(tokens[k_idx])
                            member = tokens[k_idx + 1]
                            z_items.append({"score": score, "member": member})
                        except ValueError:
                            pass
                    z_items.sort(key=lambda x: x["score"])
                    extracted_data[tokens[1]] = z_items
                elif cmd == "PEXPIREAT" and len(tokens) >= 3:
                    try:
                        key = tokens[1]
                        expire_ts = int(tokens[2])
                        ttls[key] = expire_ts
                    except ValueError:
                        pass

        for key, expire_ts in ttls.items():
            if key in extracted_data:
                val = extracted_data[key]
                if isinstance(val, dict):
                    val["_pexpireat"] = expire_ts
                else:
                    extracted_data[key] = {"payload": val, "_pexpireat": expire_ts}
            else:
                extracted_data[key] = {"_pexpireat": expire_ts}

        return extracted_data
EOF

cat << 'EOF' > /app/src/bootcache/sql_loader.py
import sqlite3
from typing import Dict, Any, List, Optional


class SQLLoader:
    """Relational SQL Loader for navigation trees, tenant configs, and feature flags."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    def load_category_tree(self) -> Dict[str, Any]:
        """Loads nested category hierarchy tree."""
        tree: Dict[str, Any] = {}
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Load all categories
            cursor.execute("SELECT id, title, slug, position FROM nav_categories ORDER BY position ASC")
            categories = {row[0]: {"id": row[0], "title": row[1], "slug": row[2], "position": row[3], "children": []} for row in cursor.fetchall()}

            # Load parent -> child relationships
            cursor.execute("SELECT parent_id, child_id FROM category_hierarchy ORDER BY depth ASC")
            child_ids = set()
            for parent_id, child_id in cursor.fetchall():
                if parent_id in categories and child_id in categories:
                    categories[parent_id]["children"].append(categories[child_id])
                    child_ids.add(child_id)

            root_nodes = [cat for cat_id, cat in categories.items() if cat_id not in child_ids]
            root_nodes.sort(key=lambda x: x["position"])

            tree["nav:v2:category_tree"] = {"categories": root_nodes}
            conn.close()
        except sqlite3.Error:
            pass
        return tree

    def load_feature_flags_and_variants(self) -> Dict[str, Any]:
        """Loads feature flags with multi-tenant variant overrides."""
        flags: Dict[str, Any] = {}
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Query feature flags
            cursor.execute("SELECT flag_key, status, environment, min_version FROM feature_flags ORDER BY flag_key ASC")
            flag_rows = cursor.fetchall()

            # Query tenant variant overrides
            cursor.execute("""
                SELECT vo.tenant_id, vo.flag_key, vo.variant_json, tc.default_locale, tc.theme_id
                FROM variant_overrides vo
                JOIN tenant_config tc ON vo.tenant_id = tc.tenant_id
            """)
            overrides: Dict[str, List[Dict[str, Any]]] = {}
            for t_id, f_key, v_json, locale, theme in cursor.fetchall():
                import json
                try:
                    v_dict = json.loads(v_json)
                except Exception:
                    v_dict = {}
                v_entry = {
                    "tenant_id": t_id,
                    "default_locale": locale,
                    "theme_id": theme,
                    "variant": v_dict
                }
                overrides.setdefault(f_key, []).append(v_entry)

            for f_key, status, env, ver in flag_rows:
                key_name = f"flag:v2:{f_key}"
                flags[key_name] = {
                    "status": status,
                    "environment": env,
                    "min_version": ver,
                    "tenant_variants": overrides.get(f_key, [])
                }

            conn.close()
        except sqlite3.Error:
            pass
        return flags
EOF

cat << 'EOF' > /app/src/bootcache/reconciler.py
import hashlib
import json
from typing import Dict, Any

REFERENCE_EPOCH = 1770000000000  # Reference epoch timestamp (ms)


class CacheReconciler:
    """Reconciler for merging AOF streams and SQL seed records with TTL eviction."""

    def __init__(self, aof_data: Dict[str, Any], sql_nav: Dict[str, Any], sql_flags: Dict[str, Any]):
        self.aof_data = aof_data
        self.sql_nav = sql_nav
        self.sql_flags = sql_flags

    def reconcile(self) -> Dict[str, Any]:
        final_keys: Dict[str, Any] = {}

        # 1. Process AOF data & filter expired PEXPIREAT keys
        for key, val in self.aof_data.items():
            if key in self.sql_nav or key in self.sql_flags:
                continue  # SQL seed master data takes precedence over matching keys

            # TTL check
            if isinstance(val, dict) and "_pexpireat" in val:
                expire_ts = val["_pexpireat"]
                if expire_ts < REFERENCE_EPOCH:
                    continue  # Filter out expired TTL key
                del val["_pexpireat"]

            final_keys[key] = val

        # 2. Overwrite with authoritative SQL seed navigation & flags
        final_keys.update(self.sql_nav)
        final_keys.update(self.sql_flags)

        # 3. Restore missing component hydration entries
        if "hydration:v2:navigation_component" not in final_keys:
            cat_tree = self.sql_nav.get("nav:v2:category_tree", {}).get("categories", [])
            serialized_tree = json.dumps(cat_tree, sort_keys=True)
            tree_digest = hashlib.sha256(serialized_tree.encode("utf-8")).hexdigest()

            final_keys["hydration:v2:navigation_component"] = {
                "component_name": "StorefrontCategoryNav",
                "tree_digest": tree_digest,
                "categories": cat_tree,
                "status": "reconstructed_from_sql_seed"
            }

        return final_keys

    @staticmethod
    def compute_manifest_checksum(manifest_payload: Dict[str, Any]) -> str:
        # Exclude manifest_checksum itself if present
        payload_copy = dict(manifest_payload)
        payload_copy.pop("manifest_checksum", None)
        serialized = json.dumps(payload_copy, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
EOF

cd /app
python -m pip install -e .
boot-cache-recover --aof /app/data/dump.aof --db /app/data/seed.db --output /app/output/cache_manifest.json
EOF
