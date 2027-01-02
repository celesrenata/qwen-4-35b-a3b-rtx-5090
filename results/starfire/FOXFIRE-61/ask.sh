ask() {  # $1 = target tokens, $2 = nonce
  $SP/bin/python3 - "$1" "$2" <<'PY'
import hashlib, json, random, sys, urllib.request
n, nonce = int(sys.argv[1]), sys.argv[2]
r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
w = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]
lines, total, i = [f"Session {nonce}."], 0, 0
while total < n * 2:
    s = f"Record {i}: " + " ".join(r.choice(w) + str(r.randrange(10000)) for _ in range(8)) + "."
    lines.append(s); total += len(s) + 1; i += 1
body = {"messages": [{"role": "user", "content": "\n".join(lines) + "\n\nHow many Records are listed above? Answer with a number only."}],
        "max_tokens": 8, "temperature": 0, "reasoning_effort": "none"}
req = urllib.request.Request("http://127.0.0.1:18596/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
print(json.loads(urllib.request.urlopen(req, timeout=900).read()).get("usage"))
PY
}
