from __future__ import annotations

import argparse
from pathlib import Path

from banqa_method.pipeline import run_shadow


def main() -> int:
    parser = argparse.ArgumentParser(description="Run BANQA Method V6 in shadow mode.")
    parser.add_argument("source", type=Path, help="JSON or CSV snapshot to read.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "output",
        help="Shadow output directory. No source data is modified.",
    )
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    paths = run_shadow(args.source, args.output, limit=args.limit)
    for name, path in paths.items():
        print(f"{name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
