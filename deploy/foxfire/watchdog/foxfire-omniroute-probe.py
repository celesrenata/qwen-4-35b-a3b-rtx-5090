"""Local probe using the configured provider as the unprivileged client."""
import http.client
import json
from pathlib import Path
import secrets
import sys

HOST = "omniroute.celestium.life"

def probe():
    cfg = json.loads((Path.home()/".config/opencode/opencode.jsonc").read_text())
    settings = cfg["providers"]["omniroute"]["settings"]
    if settings["baseURL"].rstrip("/") != "https://" + HOST + "/v1":
        return False
    nonce = "sf-" + secrets.token_hex(6)
    body = {"model":"vllm/qwen4-35b-a3b", "temperature":0, "stream":False,
            "reasoning_effort":"none", "max_tokens":64,
            "messages":[{"role":"user","content":"Reply with exactly this string and nothing else: "+nonce}]}
    conn = http.client.HTTPSConnection(HOST,timeout=2)
    try:
        # Bound each DNS address separately. Keep TLS hostname verification and SNI.
        conn.connect()
        conn.sock.settimeout(15)
        conn.request("POST","/v1/chat/completions",json.dumps(body),
                     headers={"Authorization":"Bearer "+settings["apiKey"],"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            print("HTTP", response.status, flush=True)
            return False
        data = json.load(response)
        msg = data["choices"][0]["message"]
        ok = (data.get("model") in ("qwen4-35b-a3b",body["model"])
              and msg.get("role") == "assistant" and (msg.get("content") or "").strip() == nonce)
        print("model and nonce verified",ok,flush=True)
        return ok
    finally:
        conn.close()

if __name__ == "__main__":
    try:
        sys.exit(0 if probe() else 1)
    except Exception as exc:
        print(type(exc).__name__,flush=True)
        sys.exit(1)
