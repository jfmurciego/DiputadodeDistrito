#!/usr/bin/env python3
from __future__ import annotations

import sys
import unittest
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    tests_dir = root / "pruebas/tests"
    failures = []
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from repartir_tests import EXCLUIDOS_DESCUBRIMIENTO  # T-754: los ejecuta su envoltorio
    for path in sorted(p for p in tests_dir.glob("test_*.py") if p.name not in EXCLUIDOS_DESCUBRIMIENTO):
        suite = unittest.defaultTestLoader.discover(
            start_dir=str(tests_dir),
            pattern=path.name,
            top_level_dir=str(root / "pruebas"),  # T-762: el paquete `tests` vive en pruebas/
        )
        count = suite.countTestCases()
        if count == 0:
            failures.append(path.relative_to(root).as_posix())
    if failures:
        print("Ficheros test_*.py sin tests descubribles por unittest:", file=sys.stderr)
        for path in failures:
            print(f" - {path}", file=sys.stderr)
        return 2
    print(f"OK: {len(list(tests_dir.glob('test_*.py')))} ficheros test_*.py aportan al menos un test descubrible.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
