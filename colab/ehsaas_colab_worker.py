"""EHSAAS Colab worker bootstrap: pairing + heartbeat only.

Queue execution remains disabled until the live jobs schema and RPC contracts
are verified. Store secrets only in this runtime; never commit them.
"""
import getpass
import os
import time
import urllib.error
import urllib.request
import json


def ask(name: str, prompt: str) -> str:
    value = os.environ.get(name, "").strip()
    return value if value else getpass.getpass(prompt).strip()


def post(url: str, payload: dict, api_key: str, token: str | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "apikey": api_key}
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
    base_url = ask("WORKER_API_URL", "Worker API URL (https://PROJECT.supabase.co/functions/v1/worker-api): ").rstrip("/")
    api_key = ask("SUPABASE_PUBLISHABLE_KEY", "Supabase publishable/anon key (NOT service-role): ")
    worker_id = ask("WORKER_ID", "Colab worker ID: ")
    pairing_code = ask("PAIRING_CODE", "One-time pairing code: ")

    if not base_url.startswith("https://"):
        raise ValueError("Use the HTTPS URL of the deployed worker-api Edge Function.")
    if not api_key:
        raise ValueError("A Supabase publishable/anon key is required in the apikey header.")

    paired = post(
        f"{base_url}/pair",
        {"worker_id": worker_id, "pairing_code": pairing_code},
        api_key=api_key,
    )
    token = paired["worker_token"]
    pairing_code = ""
    print(f"Paired worker: {paired['worker_id']}")
    print("Heartbeat loop started. Queue execution is not enabled yet.")

    while True:
        result = post(f"{base_url}/heartbeat", {}, api_key=api_key, token=token)
        print(f"Heartbeat OK — {result.get('server_time', 'time unavailable')}")
        time.sleep(60)


if __name__ == "__main__":
    main()
