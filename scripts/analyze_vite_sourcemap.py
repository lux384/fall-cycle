from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def package_name(source: str) -> str:
    normalized = source.replace("\\", "/")
    if "node_modules/" not in normalized:
        return "<app>"
    parts = normalized.split("node_modules/", 1)[1]
    if parts.startswith(".pnpm/"):
        parts = parts.split("/", 1)[1]
    if parts.startswith("@"):
        segments = parts.split("/")
        return "/".join(segments[:2])
    return parts.split("/", 1)[0]


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/analyze_vite_sourcemap.py <path-to-js.map>")
        return 1

    map_path = Path(sys.argv[1])
    if not map_path.exists():
        print(f"Missing sourcemap: {map_path}")
        return 1

    payload = json.loads(map_path.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter(package_name(source) for source in payload.get("sources", []))

    print(f"Sourcemap: {map_path}")
    print("Top packages by module count:")
    for package, count in counts.most_common(20):
        print(f"{package}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
