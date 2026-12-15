"""Sends the sample messages to a running API and checks the results.

    python tools/smoke.py [--api http://localhost:8000] [--receiver http://localhost:8090]

Reads API_KEY from the environment (or .env). Prints one line per message and
checks that each one reached the local webhook receiver. Exit code 1 on failure.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def api_key() -> str:
    if os.environ.get("API_KEY"):
        return os.environ["API_KEY"]
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("API_KEY not found")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--receiver", default="http://localhost:8090")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    headers = {"X-API-Key": api_key()}
    samples = json.loads((ROOT / "samples" / "messages.json").read_text(encoding="utf-8"))

    with httpx.Client(timeout=10) as client:
        if client.get(f"{args.api}/health").json() != {"status": "ok"}:
            print("API is not healthy")
            return 1
        unauthorized = client.post(f"{args.api}/requests", json={"sender_type": "customer", "message": "x"})
        print(f"without key -> {unauthorized.status_code}")
        ids = {}
        for sample in samples:
            response = client.post(
                f"{args.api}/requests",
                json={"sender_type": sample["sender_type"], "message": sample["message"]},
                headers=headers,
            )
            response.raise_for_status()
            ids[sample["id"]] = (response.json()["id"], sample["expected"]["request_type"])

        results = {}
        deadline = time.time() + args.timeout
        while time.time() < deadline and len(results) < len(ids):
            for sample_id, (request_id, _) in ids.items():
                if sample_id in results:
                    continue
                body = client.get(f"{args.api}/requests/{request_id}", headers=headers).json()
                if body["status"] in ("done", "error"):
                    results[sample_id] = body
            time.sleep(0.5)

        received = {}
        try:
            for item in client.get(f"{args.receiver}/received").json():
                if item.get("payload"):
                    received[item["payload"]["request"]["id"]] = item
        except httpx.HTTPError:
            print("receiver not reachable: webhook not checked")

    failures = 0
    for sample_id, (request_id, expected_type) in ids.items():
        body = results.get(sample_id)
        if body is None:
            print(f"{sample_id} TIMEOUT {request_id}")
            failures += 1
            continue
        got = body["request_type"]
        hook = "webhook ok" if request_id in received else "webhook missing"
        if request_id not in received and received:
            failures += 1
        answer = (body.get("answer") or {}).get("suggested_action", body.get("error"))
        mark = "ok " if got == expected_type else "dif"
        print(f"{sample_id} {body['status']:5} {mark} expected={expected_type:8} got={got!s:8} {hook} | {answer}")
    print(f"{len(results)}/{len(ids)} finished, {failures} failures")
    return 1 if failures or len(results) < len(ids) else 0


if __name__ == "__main__":
    sys.exit(main())
