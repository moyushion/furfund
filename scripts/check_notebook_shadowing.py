"""Find variable shadowing in the notebook.

The notebook is one flat namespace: every cell sees every name. A name that
is a table in one cell and a scalar in another fails late and far from the
cause -- `best` was the M3 result row and then the sponsorship tier amount,
and the failure surfaced 1,500 lines later in the artefact builder.

This reports names that are assigned in more than one place with different
"shapes" (a table/subscriptable vs a plain number).

Usage:
    python scripts/check_notebook_shadowing.py notebooks/furfund_analysis.ipynb
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks/furfund_analysis.ipynb")
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [("".join(c["source"]), i)
            for i, c in enumerate(nb["cells"]) if c["cell_type"] == "code"]

    # where is each name subscripted (so it must be a table)?
    subscripted: dict[str, list[int]] = {}
    # where is each name assigned a plain scalar?
    scalar: dict[str, list[int]] = {}

    def module_level(tree):
        """Yield the nodes that run in the notebook's flat namespace, i.e.
        not inside a function or a class body."""
        stack = list(tree.body)
        while stack:
            node = stack.pop(0)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue          # locals live in their own scope
            yield node
            stack.extend(ast.iter_child_nodes(node))

    for src, idx in code:
        tree = ast.parse(src)
        for node in module_level(tree):
            if isinstance(node, ast.Subscript):
                base = node.value
                while isinstance(base, (ast.Attribute, ast.Subscript)):
                    base = base.value
                if isinstance(base, ast.Name):
                    subscripted.setdefault(base.id, []).append(idx)
            elif isinstance(node, ast.Assign):
                targets = node.targets
                if len(targets) != 1:
                    continue
                t = targets[0]
                if not isinstance(t, ast.Name):
                    continue
                scalar.setdefault(t.id, []).append(idx)

    # The dangerous pattern is a reassignment BETWEEN two subscript uses: the
    # name changes from a table to a scalar part-way through, and the next
    # subscript then fails. A reassignment after the last use is harmless
    # (that is how a list is deliberately extended).
    suspicious = []
    for name, scalar_cells in scalar.items():
        sub_cells = subscripted.get(name)
        if not sub_cells:
            continue
        lo, hi = min(sub_cells), max(sub_cells)
        between = sorted({c for c in scalar_cells if lo < c <= hi})
        if between:
            suspicious.append((name, lo, hi, between))

    if suspicious:
        print(f"{path}: {len(suspicious)} name(s) reused after being subscripted")
        for name, lo, hi, between in suspicious:
            print(f"  '{name}': subscripted in cells {lo}..{hi}, "
                  f"reassigned in cell(s) {between}")
        return 1
    print(f"{path}: no name is reused after being subscripted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
