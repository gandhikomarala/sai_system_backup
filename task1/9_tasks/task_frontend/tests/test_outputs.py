import hashlib
import os
from pathlib import Path

def resolve_file(relative_subpath):
    if os.path.exists("/app"):
        return Path(f"/app/{relative_subpath}")
    return Path(os.path.abspath(relative_subpath))

def test_responsive_navigation_view_checksum():
    """Verify that responsive_navigation.tsv matches the expected checksum."""
    expected_hash = "5babbe495db0cf5d940f5c03bdcd7981e95957a89076dd819e147a6fc3b4a5b7"
    file_path = resolve_file("output/responsive_navigation.tsv")
    if not file_path.exists():
        file_path = resolve_file("environment/output/responsive_navigation.tsv")
        
    assert file_path.exists(), "responsive_navigation.tsv was not generated"
    content = file_path.read_bytes()
    actual_hash = hashlib.sha256(content).hexdigest()
    assert actual_hash == expected_hash, f"Expected {expected_hash}, got {actual_hash}"

def test_theme_tokens_view_checksum():
    """Verify that theme_tokens.tsv matches the expected checksum."""
    expected_hash = "166c343e0cf0189c834213678291695761723c28b2085efe2de351b2ee4b515c"
    file_path = resolve_file("output/theme_tokens.tsv")
    if not file_path.exists():
        file_path = resolve_file("environment/output/theme_tokens.tsv")
        
    assert file_path.exists(), "theme_tokens.tsv was not generated"
    content = file_path.read_bytes()
    actual_hash = hashlib.sha256(content).hexdigest()
    assert actual_hash == expected_hash, f"Expected {expected_hash}, got {actual_hash}"
