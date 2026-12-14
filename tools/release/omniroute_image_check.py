import base64, json, struct, time, urllib.request, zlib, concurrent.futures as cf


def png(w, h, fn):
    raw = b"".join(b"\x00" + b"".join(bytes(fn(x, y)) for x in range(w)) for y in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


C = {"red": (220, 30, 30), "green": (30, 170, 60), "blue": (30, 60, 220), "yellow": (240, 220, 30)}
Q = "The image is split into four coloured quadrants. Give the colour of the top-left, top-right, bottom-left and bottom-right quadrant, in that order, as four words separated by commas."
meta = [m for m in json.load(urllib.request.urlopen("http://localhost:20128/v1/models"))["data"] if m["id"] in ("vllm/qwen4-35b-a3b", "vllm/inkling-2-mini")]
print({m["id"]: (m.get("input_modalities"), m.get("capabilities")) for m in meta})


def ask(model, order, stream=False):
    b = png(240, 240, lambda x, y: C[order[(0 if y < 120 else 2) + (0 if x < 120 else 1)]])
    body = {"model": model, "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b).decode()}}, {"type": "text", "text": f"({time.time_ns()}) " + Q}]}],
            "max_tokens": 64, "temperature": 0}
    t0 = time.time()
    req = urllib.request.Request("http://localhost:20128/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=300))
        return model, order, d["choices"][0]["message"]["content"].strip(), round(time.time() - t0, 2)
    except Exception as e:  # noqa: BLE001
        return model, order, "ERR " + repr(e)[:200], round(time.time() - t0, 2)


orders = [("red", "green", "blue", "yellow"), ("yellow", "blue", "green", "red"), ("blue", "blue", "red", "red"), ("green", "red", "yellow", "blue")]
for m in ("vllm/qwen4-35b-a3b", "vllm/inkling-2-mini"):
    r = ask(m, orders[0]); print(r, "OK" if r[2].replace(" ", "") == ",".join(orders[0]) else "MISMATCH")
with cf.ThreadPoolExecutor(8) as ex:
    rs = list(ex.map(lambda i: ask(("vllm/qwen4-35b-a3b", "vllm/inkling-2-mini")[i % 2], orders[i % 4]), range(8)))
print([(r[3], r[2].replace(" ", "") == ",".join(r[1])) for r in rs])
