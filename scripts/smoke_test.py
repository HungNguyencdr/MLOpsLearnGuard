"""Read-only smoke test for a running backend and seeded cohort."""

from __future__ import annotations

import argparse
import os

import requests
from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", default="DEMO|2026J")
    args = parser.parse_args()
    base = os.getenv("LEARNGUARD_API_URL", "http://127.0.0.1:5000").rstrip("/")
    token = os.getenv("LEARNGUARD_API_TOKEN") or os.getenv("LEARNGUARD_ADVISOR_TOKEN")
    if not token:
        parser.error("set LEARNGUARD_API_TOKEN to the configured advisor token")
    health = requests.get(f"{base}/health", timeout=10)
    health.raise_for_status()
    response = requests.get(
        f"{base}/api/v1/cohorts/{args.cohort}/predictions",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )
    response.raise_for_status()
    count = response.json()["count"]
    if count == 0:
        raise RuntimeError(f"cohort {args.cohort} has no predictions")
    print(f"health=ok cohort={args.cohort} predictions={count}")


if __name__ == "__main__":
    main()
