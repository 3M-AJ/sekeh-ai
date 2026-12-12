"""
Fail if backend ERROR_CATALOG keys diverge from frontend en/fa errors.json.

Usage:
  python scripts/check_error_catalog_sync.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_catalog_keys() -> set[str]:
    catalog_path = ROOT / "backend" / "chat_api" / "errors" / "catalog.py"
    spec = importlib.util.spec_from_file_location("error_catalog", catalog_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return set(mod.ERROR_CATALOG.keys())


def flatten(node: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in node.items():
        # Locale-only helpers (not catalog keys)
        if key == "entries" and prefix == "":
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= flatten(value, path)
        else:
            keys.add(path)
    return keys


def load_locale_keys(path: Path) -> set[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return flatten(data)


def main() -> int:
    catalog = load_catalog_keys()
    en = load_locale_keys(
        ROOT / "frontend" / "src" / "shared" / "i18n" / "locales" / "en" / "errors.json"
    )
    fa = load_locale_keys(
        ROOT / "frontend" / "src" / "shared" / "i18n" / "locales" / "fa" / "errors.json"
    )

    failed = False
    for name, keys in (("en", en), ("fa", fa)):
        missing = sorted(catalog - keys)
        extra = sorted(keys - catalog)
        if missing or extra:
            failed = True
            print(f"[{name}] catalog sync failed")
            if missing:
                print(f"  missing in locale ({len(missing)}):")
                for key in missing:
                    print(f"    - {key}")
            if extra:
                print(f"  extra in locale ({len(extra)}):")
                for key in extra:
                    print(f"    - {key}")

    en_fa_diff = sorted(en.symmetric_difference(fa))
    if en_fa_diff:
        failed = True
        print("[en/fa] locale key mismatch:")
        for key in en_fa_diff:
            print(f"  - {key}")

    if failed:
        return 1

    print(f"OK: {len(catalog)} catalog keys match en/fa errors.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
