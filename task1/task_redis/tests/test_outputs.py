import hashlib
import json
from pathlib import Path

REFERENCE_EPOCH = 1770000000000


def test_manifest_file_exists_and_valid_schema():
    """Verify that /app/output/cache_manifest.json exists and conforms to the required JSON schema."""
    manifest_path = Path("/app/output/cache_manifest.json")
    assert manifest_path.exists(), f"Expected manifest file at {manifest_path} does not exist."

    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    required_root_keys = ["version", "metadata", "total_keys", "keys", "manifest_checksum"]
    for key in required_root_keys:
        assert key in data, f"Manifest missing required root key '{key}'"

    assert data["version"] == "2.0.0", "Manifest version must be '2.0.0'"
    assert data["metadata"].get("reference_epoch") == REFERENCE_EPOCH, "Reference epoch in metadata mismatch"
    assert isinstance(data["total_keys"], int), "total_keys must be an integer"
    assert isinstance(data["keys"], dict), "keys must be a dictionary"
    assert data["total_keys"] == len(data["keys"]), "total_keys does not match actual length of keys dict"


def test_resp_resynchronization_and_corrupt_recovery():
    """Verify RESP parser recovered valid keys after corrupt framing chunks (e.g. HMSET and ZADD)."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    keys = data["keys"]

    # Check HMSET recovery
    assert "hydration:v2:cart_summary" in keys, "HMSET key 'hydration:v2:cart_summary' missing"
    cart = keys["hydration:v2:cart_summary"]
    assert cart.get("item_count") == "3" and cart.get("total") == "99.99", "HMSET field parsing mismatch"

    # Check ZADD recovery
    assert "nav:v2:category_order" in keys, "ZADD key 'nav:v2:category_order' missing"
    z_list = keys["nav:v2:category_order"]
    assert isinstance(z_list, list) and len(z_list) >= 2, "ZADD key does not contain parsed sorted list"
    assert z_list[0]["member"] == "electronics" and z_list[1]["member"] == "apparel", "ZADD member order incorrect"


def test_expired_key_eviction():
    """Verify expired PEXPIREAT keys are filtered out while active keys remain."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    keys = data["keys"]
    assert "hydration:v2:expired_banner" not in keys, "Expired TTL key 'hydration:v2:expired_banner' was not evicted"
    assert "hydration:v2:active_banner" in keys, "Valid active TTL key 'hydration:v2:active_banner' was incorrectly evicted"


def test_nested_category_hierarchy_tree():
    """Verify SQL seed category hierarchy generates a nested parent-child tree."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    keys = data["keys"]
    assert "nav:v2:category_tree" in keys, "Category tree key 'nav:v2:category_tree' missing"
    cat_tree = keys["nav:v2:category_tree"]
    categories = cat_tree.get("categories", [])
    assert len(categories) > 0, "Category tree contains no root nodes"

    # Verify nested children under Store (ID 1) -> Electronics (ID 2) -> Laptops (ID 3)
    store_node = next((c for c in categories if c["title"] == "Store"), None)
    assert store_node is not None, "Root category 'Store' missing"
    assert len(store_node["children"]) > 0, "Root category 'Store' has no children"
    electronics_node = next((c for c in store_node["children"] if c["title"] == "Electronics"), None)
    assert electronics_node is not None, "Child category 'Electronics' missing under Store"
    assert len(electronics_node["children"]) > 0, "'Electronics' node has no nested children"


def test_tenant_variant_overrides():
    """Verify feature flags incorporate multi-tenant variant overrides from SQL seed database."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    keys = data["keys"]
    assert "flag:v2:new_storefront_ui" in keys, "Feature flag 'flag:v2:new_storefront_ui' missing"
    flag_entry = keys["flag:v2:new_storefront_ui"]
    assert flag_entry.get("status") == "enabled", "Feature flag status mismatch"
    variants = flag_entry.get("tenant_variants", [])
    assert len(variants) >= 2, "Tenant variant overrides missing"

    us_tenant = next((v for v in variants if v["tenant_id"] == "us_east_store"), None)
    assert us_tenant is not None, "Tenant variant for 'us_east_store' missing"
    assert us_tenant["variant"].get("hero_variant") == "grid_banner", "Tenant variant payload mismatch"


def test_hydration_component_tree_digest():
    """Verify synthesized hydration component payloads compute SHA-256 tree digests."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    keys = data["keys"]
    assert "hydration:v2:navigation_component" in keys, "Synthesized component key 'hydration:v2:navigation_component' missing"
    component = keys["hydration:v2:navigation_component"]
    assert "tree_digest" in component, "Synthesized component missing 'tree_digest'"
    assert len(component["tree_digest"]) == 64, "tree_digest must be a 64-character SHA-256 hex string"


def test_manifest_checksum_integrity():
    """Verify SHA-256 manifest checksum matches exact payload hash."""
    manifest_path = Path("/app/output/cache_manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    payload_copy = dict(data)
    actual_checksum = payload_copy.pop("manifest_checksum")
    expected_checksum = hashlib.sha256(json.dumps(payload_copy, sort_keys=True).encode("utf-8")).hexdigest()
    assert actual_checksum == expected_checksum, (
        f"Manifest checksum mismatch: expected '{expected_checksum}', got '{actual_checksum}'"
    )
