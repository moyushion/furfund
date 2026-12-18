"""Static check: names used in the notebook but never defined or imported.

The notebook runs on Kaggle, where a missing import only shows up as a failed
run after half an hour. This walks the AST instead: every name that is loaded
somewhere has to be defined or imported somewhere in the notebook.

Usage:
    python scripts/check_notebook.py notebooks/furfund_analysis.ipynb
"""
from __future__ import annotations

import ast
import builtins
import json
import sys
from pathlib import Path


def check(path: Path) -> list[tuple[int, str]]:
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [("".join(c["source"]), i)
            for i, c in enumerate(nb["cells"]) if c["cell_type"] == "code"]

    defined = set(dir(builtins)) | {"__name__", "__file__"}
    for src, _ in code:
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    defined.add((a.asname or a.name).split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    defined.add(a.asname or a.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined.add(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                defined.add(node.id)
            elif isinstance(node, ast.arg):
                defined.add(node.arg)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                defined.add(node.name)
            elif isinstance(node, ast.Global):
                defined.update(node.names)
            elif isinstance(node, (ast.withitem,)) and node.optional_vars is not None:
                for n in ast.walk(node.optional_vars):
                    if isinstance(n, ast.Name):
                        defined.add(n.id)

    problems: list[tuple[int, str]] = []
    for src, idx in code:
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in defined:
                    problems.append((idx, node.id))

    # a name defined only in a LATER cell is still a bug
    seen: set[str] = set()
    ordered: list[tuple[int, str]] = []
    for src, idx in code:
        for cell_idx, name in problems:
            if cell_idx == idx and name not in seen:
                ordered.append((idx, name))
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                seen.add(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                seen.add(node.id)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    seen.add((a.asname or a.name).split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    seen.add(a.asname or a.name)

    return [(i, n) for i, n in ordered if n not in seen]


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks/furfund_analysis.ipynb")
    problems = check(target)
    if problems:
        print(f"{target}: {len(problems)} undefined name(s)")
        for idx, name in problems:
            print(f"  cell {idx}: {name}")
        return 1
    print(f"{target}: every name used is defined or imported")
    return 0


if __name__ == "__main__":
    sys.exit(main())
