#!/usr/bin/env python3
"""HAWKEYE3 KLD inputs: engine-tokenizer ids for each case (prompt as the chat template renders it, and the expected digits as the answer), from one running server's
/apply-template and /tokenize. Usage: kld_ids.py --out DIR --ids-dir IDS --contexts 65536 --base-url URL -- SERVER_CMD  (starts the server, the FP32 command; stops it)."""
import argparse, json, pathlib, sys, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "wildfire"))
import neutral_needle_probe as nn

def post(url, body):
    r = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=600))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--ids-dir", required=True); ap.add_argument("--contexts", default="65536")
    ap.add_argument("--depths", default="10,50,90"); ap.add_argument("--seeds", default="3"); ap.add_argument("--base-url", required=True)
    ap.add_argument("server", nargs=argparse.REMAINDER)
    a = ap.parse_args(); cmd = a.server[1:] if a.server[:1] == ["--"] else a.server
    out, ids = pathlib.Path(a.out), pathlib.Path(a.ids_dir); ids.mkdir(parents=True, exist_ok=True)
    man = nn.load_manifest(out)
    cs = nn.select(man, nn.ints(a.contexts), nn.ints(a.depths), nn.seeds_of(a.seeds))
    for ctx in sorted({c["ctx"] for c in cs}):
        with nn.Server(cmd, a.base_url, str(out / "kld_ids" / f"c{ctx // 1024}k" / "server"), {}, ctx) as s:
            if not s.ok:
                print("server not healthy"); return 1
            for c in [c for c in cs if c["ctx"] == ctx]:
                full = nn.load_case(out, c["id"])
                prompt = post(a.base_url + "/apply-template", {"messages": full["messages"]})["prompt"]
                p = post(a.base_url + "/tokenize", {"content": prompt, "parse_special": True})["tokens"]
                q = post(a.base_url + "/tokenize", {"content": full["expected"], "parse_special": False})["tokens"]
                (ids / f"{c['id']}.prompt.ids").write_text(" ".join(map(str, p)) + "\n"); (ids / f"{c['id']}.answer.ids").write_text(" ".join(map(str, q)) + "\n")
                print(json.dumps({"case": c["id"], "prompt_ids": len(p), "answer_ids": len(q)}), flush=True)
    return 0
sys.exit(main())
