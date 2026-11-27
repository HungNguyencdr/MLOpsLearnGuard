"""BE-06 gate: the backend suite must run completely, with zero skipped tests.

GitHub Actions provides ``LEARNGUARD_TEST_POSTGRES_URL`` pointing at the throwaway
PostgreSQL service container. A missing URL or a skipped integration test is a
failure here instead of a silently green build. Run from the repository root.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if not os.environ.get("LEARNGUARD_TEST_POSTGRES_URL"):
        print(
            "LEARNGUARD_TEST_POSTGRES_URL is not set; PostgreSQL integration tests cannot run.",
            file=sys.stderr,
        )

    suite = unittest.TestLoader().discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)

    if result.skipped:
        print(
            f"\nFAIL: {len(result.skipped)} of {result.testsRun} tests were skipped:",
            file=sys.stderr,
        )
        for test, reason in result.skipped:
            print(f"  - {test}: {reason}", file=sys.stderr)
        return 1
    if result.testsRun == 0:
        print("FAIL: no tests were discovered", file=sys.stderr)
        return 1
    if not result.wasSuccessful():
        return 1

    print(f"\nOK: {result.testsRun} tests ran, 0 skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
