"""Check explicit top-level Python imports against selected PEP 621 extras."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import sys
import tomllib
from dataclasses import asdict, dataclass

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    module: str
    distribution: str


def declared(project: dict, extras: list[str]) -> set[str]:
    """Collect active direct dependencies and recursively selected self-extras."""
    name = canonicalize_name(project["name"])
    groups = {canonicalize_name(key): value for key, value in project.get("optional-dependencies", {}).items()}
    seen: set[str] = set()
    result: set[str] = set()

    def visit(extra: str) -> None:
        if extra in seen:
            return
        if extra and extra not in groups:
            raise ValueError(f"unknown extra: {extra}")
        seen.add(extra)
        for spec in project.get("dependencies", []) + (groups[extra] if extra else []):
            req = Requirement(spec)
            if req.marker and not req.marker.evaluate({"extra": extra}):
                continue
            dist = canonicalize_name(req.name)
            if dist == name:
                for child in req.extras:
                    visit(canonicalize_name(child))
            else:
                result.add(dist)

    visit("")
    for extra in extras:
        visit(canonicalize_name(extra))
    return result


def audit(source: str, path: str, dependencies: set[str],
          mappings: dict[str, str], local: set[str]) -> list[Finding]:
    """Inspect unconditional immediate module-body imports without importing the module."""
    results = []
    for node in ast.parse(source, filename=path).body:
        if isinstance(node, ast.Import):
            names = {item.name.split(".")[0] for item in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = {node.module.split(".")[0]}
        else:
            continue
        for module in sorted(names):
            if module in local or module in sys.stdlib_module_names or module in sys.builtin_module_names:
                continue
            dist = canonicalize_name(mappings.get(module, module))
            if dist not in dependencies:
                results.append(Finding(path, node.lineno, module, dist))
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pyproject", type=Path)
    ap.add_argument("modules", type=Path, nargs="+")
    ap.add_argument("--extra", action="append", default=[])
    ap.add_argument("--map", action="append", default=[], metavar="IMPORT=DISTRIBUTION")
    ap.add_argument("--local", action="append", default=[], metavar="IMPORT")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        project = tomllib.loads(args.pyproject.read_text(encoding="utf-8-sig"))["project"]
        deps = declared(project, args.extra)
        mappings = {}
        for value in args.map:
            module, sep, dist = value.partition("=")
            if not sep or not module.isidentifier() or not dist.strip():
                raise ValueError(f"invalid import mapping: {value}")
            mappings[module] = dist
        local = {project["name"].replace("-", "_"), *args.local}
        rows = []
        for module in args.modules:
            rows.extend(audit(module.read_text(encoding="utf-8-sig"), str(module), deps, mappings, local))
    except (OSError, UnicodeError, SyntaxError, ValueError, KeyError, TypeError) as error:
        print(f"Cannot audit: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([asdict(row) for row in rows], ensure_ascii=True))
    else:
        for row in rows:
            print(f"{row.path}:{row.line}: {row.module} (distribution {row.distribution}) not directly declared")
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
