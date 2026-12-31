"""EHSAAS Colab worker bootstrap.

This client pairs with the existing Lovable worker_connections row and sends
heartbeats. It intentionally does not claim or execute jobs yet; queue execution
will be added only after the live database schema and RPC contracts are verified.
"""

import getpass
import os
import time
import urllib.error
import urllib.request
import json


def ask(name: str, prompt: str) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    return getpass.getpass(prompt).strip()


def post(url: str, payload: dict, token: str | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Worker API returned HTTP {exc.code}: {detail}") from exc


def main():
    base_url = ask("WORKER_API_URL", "Supabase Edge Function URL: ").rstrip("/")
    worker_id = ask("WORKER_ID", "Colab worker ID: ")
    pairing_code = ask("PAIRING_CODE", "One-time pairing code: ")

    if not base_url.startswith("https://"):
        raise ValueError("Use the HTTPS URL of the deployed worker-api Edge Function.")

    paired = post(
        f"{base_url}/pair",
        {"worker_id": worker_id, "pairing_code": pairing_code},
    )
    token = paired["worker_token"]
    pairing_code = ""  # discard the one-time code from this process

    print(f"Paired worker: {paired['worker_id']}")
    print("Heartbeat loop started. Stop with Ctrl+C.")
    print("Queue execution is not enabled in this foundation build.")

    while True:
        result = post(f"{base_url}/heartbeat", {}, token=token)
        print(f"Heartbeat OK — {result.get('server_time', 'time unavailable')}")
        time.sleep(60)


if __name__ == "__main__":
    main()
