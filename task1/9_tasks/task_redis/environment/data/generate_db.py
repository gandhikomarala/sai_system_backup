import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), "seed.db")
if os.path.exists(db_path):
    os.remove(db_path)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE nav_categories (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    slug TEXT NOT NULL,
    position INTEGER NOT NULL
);
""")

cursor.execute("""
CREATE TABLE category_hierarchy (
    parent_id INTEGER NOT NULL,
    child_id INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    PRIMARY KEY (parent_id, child_id)
);
""")

cursor.execute("""
CREATE TABLE feature_flags (
    id INTEGER PRIMARY KEY,
    flag_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    environment TEXT NOT NULL,
    min_version TEXT NOT NULL
);
""")

cursor.execute("""
CREATE TABLE tenant_config (
    id INTEGER PRIMARY KEY,
    tenant_id TEXT NOT NULL UNIQUE,
    default_locale TEXT NOT NULL,
    theme_id TEXT NOT NULL
);
""")

cursor.execute("""
CREATE TABLE variant_overrides (
    id INTEGER PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    flag_key TEXT NOT NULL,
    variant_json TEXT NOT NULL
);
""")

# Seed nav categories
categories = [
    (1, "Store", "store", 1),
    (2, "Electronics", "electronics", 2),
    (3, "Laptops", "laptops", 1),
    (4, "Smartphones", "smartphones", 2),
    (5, "Apparel", "apparel", 3),
    (6, "Menswear", "menswear", 1)
]
cursor.executemany("INSERT INTO nav_categories VALUES (?, ?, ?, ?);", categories)

# Seed category hierarchy (parent -> child)
hierarchy = [
    (1, 2, 1),
    (1, 5, 1),
    (2, 3, 2),
    (2, 4, 2),
    (5, 6, 2)
]
cursor.executemany("INSERT INTO category_hierarchy VALUES (?, ?, ?);", hierarchy)

# Seed feature flags
flags = [
    (1, "new_storefront_ui", "enabled", "production", "2.1.0"),
    (2, "checkout_v2", "enabled", "production", "2.0.0"),
    (3, "ai_search", "experimental", "staging", "3.0.0-beta"),
    (4, "legacy_nav", "disabled", "production", "1.0.0")
]
cursor.executemany("INSERT INTO feature_flags VALUES (?, ?, ?, ?, ?);", flags)

# Seed tenant config & variant overrides
tenants = [
    (1, "us_east_store", "en_US", "theme_dark"),
    (2, "eu_west_store", "fr_FR", "theme_light")
]
cursor.executemany("INSERT INTO tenant_config VALUES (?, ?, ?, ?);", tenants)

variants = [
    (1, "us_east_store", "new_storefront_ui", '{"hero_variant":"grid_banner","max_items":12}'),
    (2, "eu_west_store", "new_storefront_ui", '{"hero_variant":"carousel","max_items":8}')
]
cursor.executemany("INSERT INTO variant_overrides VALUES (?, ?, ?, ?);", variants)

conn.commit()
conn.close()

print(f"Successfully generated expanded SQLite seed database at {db_path}")
