"""Run dependency-free cleanup qualification from a persistent repository checkout.

Usage: python tools/qualify_cleanup.py
Requires pytest; never imports the Home Assistant integration initializer.
"""
from pathlib import Path
import sys
import types

import pytest


ROOT = Path(__file__).resolve().parents[1]
for name, path in (
    ("custom_components", ROOT / "custom_components"),
    ("custom_components.tplink_router", ROOT / "custom_components" / "tplink_router"),
):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
    if "." in name:
        parent, child = name.rsplit(".", 1)
        setattr(sys.modules[parent], child, module)

if __name__ == "__main__":
    sys.exit(pytest.main([
        "-c", "/dev/null", "--noconftest", "-p", "no:cacheprovider", "-q",
        str(ROOT / "tests/test_cleanup_registry.py"),
        str(ROOT / "tests/test_cleanup_runtime.py"),
        str(ROOT / "tests/test_cleanup_journal_compatibility.py"),
        str(ROOT / "tests/test_client_cleanup.py"),
        str(ROOT / "tests/test_cleanup_coverage_continuity.py"),
        str(ROOT / "tests/test_cleanup_protection_qualification.py"),
    ]))
