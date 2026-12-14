#!/usr/bin/env python3
"""Make an OmniRoute instance route the 5090 only as vllm/qwen4-35b-a3b: no Inkling, no Qwen 3.8 anywhere.

  omniroute_qwen4_only.py            dry run: print every change, change nothing
  omniroute_qwen4_only.py --apply    make the changes

Environment: B = base URL (default http://localhost:20128), H = "Authorization: Bearer <management key>" (optional for a local instance).
The key is read from the environment and only sent to B.

Changes
  1 the vllm connection that should carry FOXFIRE (--conn ID, default: the vllm connection whose baseUrl uses port 18081 or 2701 on
    192.168.133.3) -> baseUrl http://192.168.133.3:18081/v1, name "Esnixi · FOXFIRE Qwen4-35B-A3B", active, maxConcurrent 16,
    default model qwen4-35b-a3b, placeholder apiKey when it has none (the vision bridge only uses models whose connection has a key)
  2 vllm/qwen4-35b-a3b: vision-capable custom model entry, context_length 261632
  3 every combo: inkling/inkling-2-mini and vllm/inkling-2-mini -> vllm/qwen4-35b-a3b (no duplicates); every target whose id contains
    qwen3.8 removed; combos left with no model targets are deleted (experimental/inkling ...)
  4 vision bridge describe model -> vllm/qwen4-35b-a3b
  5 delete every connection of provider "inkling", and every other connection pointing at 192.168.133.3:18081 except the one from step 1
  6 delete custom model entries and capability overrides for inkling-2-mini and any qwen3.8 model
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request

if "-h" in sys.argv or "--help" in sys.argv:
    print(__doc__); raise SystemExit(0)
B = os.environ.get("B", "http://localhost:20128").rstrip("/")
H = os.environ.get("H", "")
APPLY = "--apply" in sys.argv
CONN = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--conn"), None)
Q4 = "vllm/qwen4-35b-a3b"
OLD = ("inkling/inkling-2-mini", "vllm/inkling-2-mini")


def req(method, path, body=None):
    hd = {"Content-Type": "application/json"}
    if H:
        k, _, v = H.partition(": ")
        hd[k] = v
    r = urllib.request.Request(B + path, json.dumps(body).encode() if body is not None else None, hd, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            t = resp.read().decode()
            return resp.status, (json.loads(t) if t.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:300]


def do(desc, method, path, body=None):
    print(("APPLY " if APPLY else "PLAN  ") + desc)
    if APPLY:
        st, out = req(method, path, body)
        ok = 200 <= st < 300
        print(f"      -> {st}" + ("" if ok else f" {out}"))
        if not ok:
            raise SystemExit("stopped: a change failed; nothing after it was applied")


bad = lambda m: "qwen3.8" in str(m).lower()  # noqa: E731

# 1 connection
st, d = req("GET", "/api/providers")
conns = d.get("connections", []) if isinstance(d, dict) else []
if not conns:
    raise SystemExit(f"cannot list connections ({st}): {d}")
cands = [c for c in conns if c["provider"] == "vllm" and any(p in (c.get("providerSpecificData") or {}).get("baseUrl", "") for p in ("192.168.133.3:18081", "192.168.133.3:2701"))]
target = next((c for c in conns if c["id"] == CONN), None) if CONN else (cands[0] if len(cands) == 1 else None)
if not target:
    raise SystemExit("no unique vllm connection for FOXFIRE; pass --conn ID. candidates: " + str([(c["id"], c["name"], (c.get("providerSpecificData") or {}).get("baseUrl")) for c in cands]))
psd = dict(target.get("providerSpecificData") or {})
psd.update({"baseUrl": "http://192.168.133.3:18081/v1", "passthroughModels": True})
psd.pop("operatorDisabledAt", None)
upd = {"name": "Esnixi · FOXFIRE Qwen4-35B-A3B", "isActive": True, "maxConcurrent": 16, "defaultModel": "qwen4-35b-a3b", "providerSpecificData": psd}
if not str(target.get("apiKey") or "").strip():
    upd["apiKey"] = "foxfire-local"
do(f"connection {target['id']} ({target['name']}) -> {upd['name']}, 18081, active, 16 concurrent" + (", placeholder key" if "apiKey" in upd else ""), "PUT", f"/api/providers/{target['id']}", upd)

# 2 model entry and context
do("vllm/qwen4-35b-a3b: vision-capable custom model", "POST", "/api/provider-models",
   {"provider": "vllm", "modelId": "qwen4-35b-a3b", "modelName": "qwen4-35b-a3b", "supportsVision": True, "supportsThinking": True,
    "apiFormat": "chat-completions", "supportedEndpoints": ["chat"], "inputTokenLimit": 261632})
do("vllm/qwen4-35b-a3b: context_length 261632", "PATCH", "/api/model-capability-overrides", {"target": Q4, "key": "context_length", "value": 261632})

# 3 combos
st, d = req("GET", "/api/combos")
combos = d.get("combos", d) if isinstance(d, (dict, list)) else []
for c in combos:
    models = c.get("models") or []
    if not any(m.get("model") in OLD or bad(m.get("model")) for m in models):
        continue
    new, seen = [], set()
    for m in models:
        mid = m.get("model")
        if bad(mid):
            continue
        if mid in OLD:
            m = dict(m, model=Q4, providerId="vllm")
            mid = Q4
        if m.get("kind", "model") == "model" and mid in seen:
            continue
        seen.add(mid)
        new.append(m)
    before = [m.get("model") for m in models]
    after = [m.get("model") for m in new]
    if "inkling" in c["name"].lower() or not [m for m in new if m.get("kind", "model") == "model" or m.get("kind") == "combo-ref"]:
        do(f"delete combo {c['name']} (Inkling combo or only Inkling / Qwen 3.8 targets: {before})", "DELETE", f"/api/combos/{c['id']}")
    else:
        body = {k: v for k, v in c.items() if k not in ("createdAt", "updatedAt")}
        body["models"] = new
        do(f"combo {c['name']}: {before} -> {after}", "PUT", f"/api/combos/{c['id']}", body)

# 4 vision bridge
do("vision bridge describe model -> vllm/qwen4-35b-a3b", "PATCH", "/api/settings", {"modalityBridgeVisionModel": Q4})

# 5 connections
for c in conns:
    url = (c.get("providerSpecificData") or {}).get("baseUrl", "")
    if c["id"] != target["id"] and (c["provider"] == "inkling" or "192.168.133.3:18081" in url):
        do(f"delete connection {c['id']} ({c['provider']}, {c['name']}, {url})", "DELETE", f"/api/providers/{c['id']}")

# 6 model entries and overrides
st, d = req("GET", "/api/provider-models")
for prov, ms in (d.get("models", {}) if isinstance(d, dict) else {}).items():
    for m in ms:
        if m["id"] == "inkling-2-mini" or bad(m["id"]):
            do(f"delete custom model {prov}/{m['id']}", "DELETE", "/api/provider-models?" + urllib.parse.urlencode({"provider": prov, "model": m["id"]}))
st, d = req("GET", "/api/model-capability-overrides")
for o in (d.get("overrides", []) if isinstance(d, dict) else []):
    if "inkling-2-mini" in o["target"] or bad(o["target"]):
        do(f"delete override {o['target']} {o['key']}", "DELETE", "/api/model-capability-overrides?" + urllib.parse.urlencode({"target": o["target"], "key": o["key"]}))
print("done" if APPLY else "dry run only; rerun with --apply")
