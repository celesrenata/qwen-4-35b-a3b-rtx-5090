#!/usr/bin/env python3
"""NW-01 GPU smoke test driver (runs on esnixi as root, inside session_nw01.sh, GPU held under /run/foxfire-gpu.lock).

Phases (every phase writes the result file atomically, so a timeout keeps what was measured):
  C   control, speculation disabled, stdin protocol: R0M-KV and R0M-KV-MTP1207 (--spec 0, NVFP4 KV, FP32 indexer default).
      Same teacher-forced score requests (top-256 rows and a full-vocabulary slice) and the same greedy GEN; the per-row
      files and the generated token ids must be identical (the target tensors are byte-identical in the two packs).
  M   MTP1207 through `basalt serve` with --spec 4: a coding prompt, a JSON-schema (structured) prompt, the coding prompt again.
  M0  the same requests with --spec 0 (committed text reference).
  G   generate loop (the only path that applies --spec-corrupt), MTP: clean and --spec-corrupt 3 (every third draft token replaced), compared.
  v2 (after smoke1): --drafter mtp is explicit (smoke1 ran DFlash 2, the pack's default, without noticing), the MTP load line is required,
  and forced rejection runs in the generate loop (smoke1's serve-mode corrupt run was identical to the clean one: the flag does nothing there).
Also recorded: startup allocation lines, expert residency, MTP load lines, fallback/warning lines, peak VRAM per boot.
Nothing here changes a default: FP32 indexing (no --indexer-fp8), --kv nvfp4.
"""
import argparse, hashlib, json, os, pathlib, queue, re, signal, subprocess, sys, threading, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nw01_checks as K

ap = argparse.ArgumentParser()
ap.add_argument("--kv-pack", required=True); ap.add_argument("--mt-pack", required=True)
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True)
ap.add_argument("--prof", required=True); ap.add_argument("--data", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=18391)
ap.add_argument("--max-context", default="16384"); ap.add_argument("--boot-timeout", type=int, default=900)
ap.add_argument("--smi", default="nvidia-smi")
ap.add_argument("--controls", action="store_true", help="repeat the speculation-off target-logit controls (smoke1 passed them; only needed when the candidate or engine identity changed)")
ap.add_argument("--ref-tokens", help="JSON list: the 96 speculation-off greedy tokens of the same pack, engine and prompt (smoke1 ctl-MT)")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
R = {"started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "engine": a.engine, "packs": {"R0M-KV": a.kv_pack, "R0M-KV-MTP1207": a.mt_pack},
     "flags_common": ["--kv nvfp4", "FP32 indexer (default; no --indexer-fp8)", f"--max-context {a.max_context}"], "checks": {}, "phases": {}}


def save():
    tmp = OUT / "smoke-result.json.tmp"
    tmp.write_text(json.dumps(R, indent=1, default=str)); os.replace(tmp, OUT / "smoke-result.json")


def check(name, ok, **kw):
    R["checks"][name] = {"pass": bool(ok), **kw}
    print(("PASS " if ok else "FAIL ") + name, {k: v for k, v in kw.items() if not isinstance(v, (list, dict))}, flush=True); save()


# ---------------------------------------------------------------- VRAM sampler
class Smi:
    def __init__(self):
        self.peak, self.base, self.samples, self._stop = 0, None, 0, threading.Event(); self.apps = {}
        self.t = threading.Thread(target=self.run, daemon=True); self.t.start()

    def run(self):
        while not self._stop.is_set():
            try:
                o = subprocess.run([a.smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0]
                v = int(o); self.samples += 1
                if self.base is None: self.base = v
                self.peak = max(self.peak, v)
                ap_ = subprocess.run([a.smi, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
                for l in ap_.strip().splitlines():
                    p, m = [x.strip() for x in l.split(",")]; self.apps[p] = max(self.apps.get(p, 0), int(m))
            except Exception:
                pass
            self._stop.wait(0.5)

    def stop(self):
        self._stop.set(); self.t.join(5)
        return {"baseline_mib": self.base, "peak_mib": self.peak, "samples": self.samples, "per_pid_peak_mib": self.apps}


def engine_log_for(home):
    fs = sorted(pathlib.Path(home).glob(".cache/basalt/*/engine.log"), key=lambda p: p.stat().st_mtime)
    return fs[-1] if fs else None


KEEP = re.compile(r"slots|resident|mtp|draft|hc8|hc_fp8|VRAM|GiB|MiB|arena|workspace|graph|window|expert cache|pre-filled|checkpoint|elastic", re.I)
WARN = re.compile(r"warning|fallback|falling back|not supported|unsupported|disabled|degrad|refus|error|fail|mismatch|ignored|skipp", re.I)
BENIGN = [re.compile(p) for p in (r"this CPU has no AVX-512", r"device-planned MoE tail is off: every expert is resident", r"tensors skipped: served from the source tensors")]


def harvest(home, tag, err_file=None):
    lf = engine_log_for(home)
    res = {"engine_log": str(lf) if lf else (str(err_file) if err_file else None)}
    if not lf and not err_file: return res
    src = lf if lf else pathlib.Path(err_file)   # the stdin protocol logs to stderr, `basalt serve` to the engine log file
    if not src.exists(): return res
    lines = src.read_text(errors="replace").splitlines()
    res["n_lines"] = len(lines)
    res["alloc_lines"] = [l for l in lines if KEEP.search(l)][:400]
    warns = [l for l in lines if WARN.search(l)]
    res["warning_lines"] = warns[:200]
    res["unexpected_warning_lines"] = [l for l in warns if not any(b.search(l) for b in BENIGN)][:200]
    txt = "\n".join(lines)
    m = re.search(r"expert cache (\d+) slots", txt); res["expert_cache_slots"] = int(m.group(1)) if m else None
    m = re.search(r"pre-filled (\d+) of (\d+) slots", txt); res["prefilled"] = [int(m.group(1)), int(m.group(2))] if m else None
    res["resident_hit_path_10240"] = bool(re.search(r"token graph hit path: 10240 resident experts", txt))
    res["slot_transitions"] = sorted(set(re.findall(r"expert cache (\d+) -> (\d+) slots", txt)))
    res["drafts"] = [[int(x), int(y)] for x, y in re.findall(r"drafts accepted (\d+) of (\d+)", txt)]
    (OUT / f"engine-{tag}.log").write_text("\n".join(lines))
    return res


# ---------------------------------------------------------------- stdin protocol engine (control)
class Stdin:
    def __init__(self, tag, pack, spec, extra=(), prefill="4096"):
        self.tag = tag; self.dir = OUT / tag; self.dir.mkdir(parents=True, exist_ok=True)
        self.home = self.dir / "home"; self.home.mkdir(exist_ok=True)
        self.ppl = self.dir / "ppl.tsv"
        self.cmd = [a.engine + "/bin/basalt", "--serve", "--model", pack, "--kv", "nvfp4", "--max-context", a.max_context, "--max-running", "1", "--gpu", "0",
                    "--ple-io", "ram", "--expert-profile", a.prof, "--prefill", prefill, "--ppl-out", str(self.ppl), "--spec", str(spec), *extra]
        self.env = dict(os.environ, HOME=str(self.home))
        self.smi = Smi()
        self.err = open(self.dir / "engine.err", "w")
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True, bufsize=1, env=self.env, start_new_session=True)
        self.q = queue.Queue(); threading.Thread(target=self._rd, daemon=True).start()
        t0 = time.time(); self.ready = False
        while time.time() - t0 < a.boot_timeout:
            try: l = self.q.get(timeout=5)
            except queue.Empty:
                if self.p.poll() is not None: break
                continue
            if l is None: break
            if l.startswith("READY"): self.ready = True; break
        self.boot_s = round(time.time() - t0, 1)

    def _rd(self):
        for l in self.p.stdout: self.q.put(l.rstrip("\n"))
        self.q.put(None)

    def req(self, line, timeout=900):
        self.p.stdin.write(line + "\n"); self.p.stdin.flush(); toks, done = [], ""; t0 = time.time()
        while time.time() - t0 < timeout:
            try: l = self.q.get(timeout=5)
            except queue.Empty: continue
            if l is None: done = "EOF"; break
            if l.startswith("T "): toks.append(int(l.split()[1]))
            elif l.startswith("DONE") or l.startswith("ERR"): done = l; break
        return toks, done

    def score(self, name, ids, first, top):
        off = self.ppl.stat().st_size if self.ppl.exists() else 0
        t, d = self.req(f"GEN 1 temperature=0 score={first} score_top={top} {','.join(map(str, ids))}")
        last = -1
        for _ in range(120):
            time.sleep(0.5); sz = self.ppl.stat().st_size if self.ppl.exists() else 0
            if sz == last and sz > off: break
            last = sz
        b = self.ppl.read_bytes()[off:] if self.ppl.exists() else b""
        (self.dir / f"score_{name}.tsv").write_bytes(b)
        return d, hashlib.sha256(b).hexdigest(), len(b)

    def close(self):
        try: self.p.stdin.write("QUIT\n"); self.p.stdin.flush(); self.p.wait(timeout=120)
        except Exception:
            for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                try: os.killpg(self.p.pid, s)
                except ProcessLookupError: break
                try: self.p.wait(timeout=30); break
                except subprocess.TimeoutExpired: continue
        smi = self.smi.stop(); self.err.close()
        return smi


def run_control(tag, pack, D):
    e = Stdin(tag, pack, 0)
    r = {"cmd": e.cmd, "ready": e.ready, "boot_s": e.boot_s, "requests": {}}
    try:
        if not e.ready: return r, e.close()
        tf = D["tf"]
        for n in ("code0", "prose0"):
            r["requests"][f"top256_{n}"] = e.score(f"top256_{n}", tf[n], 1, 256)
        ids = tf["code0"]
        for p_, n in ((100, "fv_a"), (900, "fv_b")):
            r["requests"][n] = e.score(n, ids[:p_ + 8], p_, 0)
        t, d = e.req("GEN 96 temperature=0 " + ",".join(map(str, ids[:256])))
        r["gen_tokens"] = t; r["gen_done"] = d
    finally:
        r["smi"] = e.close()
    r["harvest"] = harvest(e.home, tag, e.dir / "engine.err")
    return r, r["smi"]


# ---------------------------------------------------------------- HTTP serve (MTP phases)
CODING = ("Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted. "
          "Include a docstring and three doctest examples. Reply with code only.")
STRUCT = "Create a bug report for a login page that returns HTTP 500 when the password field is empty."
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["title", "severity", "steps", "estimate_hours"],
          "properties": {"title": {"type": "string"}, "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                         "steps": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 6}, "estimate_hours": {"type": "integer"}}}


def post(body, timeout=900):
    r = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def ask(kind):
    if kind == "coding":
        body = {"messages": [{"role": "user", "content": CODING}], "temperature": 0, "seed": 1, "max_tokens": 320, "reasoning_effort": "none", "stream": False}
    else:
        body = {"messages": [{"role": "user", "content": STRUCT}], "temperature": 0, "seed": 1, "max_tokens": 300, "reasoning_effort": "none", "stream": False,
                "response_format": {"type": "json_schema", "json_schema": {"name": "bug_report", "strict": True, "schema": SCHEMA}}}
    t0 = time.time(); d = post(body); dt = time.time() - t0
    ch = d["choices"][0]; msg = ch["message"]
    return {"kind": kind, "content": msg.get("content") or "", "reasoning": msg.get("reasoning_content") or msg.get("reasoning") or "",
            "finish_reason": ch.get("finish_reason"), "usage": d.get("usage"), "wall_s": round(dt, 3)}


def run_serve(tag, spec):
    d = OUT / tag; d.mkdir(parents=True, exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    dl, pl = d / "draft.log", d / "proposals.jsonl"
    if pl.exists(): pl.unlink()
    cmd = [a.engine + "/bin/basalt", "serve", a.mt_pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--max-context", a.max_context,
           "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--eos-ids", "248046,248044", "--spec", str(spec), "--kv", "nvfp4",
           "--expert-profile", a.prof, "--draft-log", str(dl), "--max-running", "1", "--prefill", "256"]
    if spec > 1: cmd += ["--drafter", "mtp"]   # the pack also holds DFlash 2, which the engine picks by default (smoke1 ran it by mistake)
    smi = Smi(); out = open(d / "server.out", "w")
    p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home), BASALT_QWEN4_PROPOSAL_LOG=str(pl)), start_new_session=True)
    r = {"cmd": cmd, "ready": False, "responses": [], "per_request_windows": []}; t0 = time.time()
    try:
        while time.time() - t0 < a.boot_timeout:
            if p.poll() is not None: r["exited_early"] = p.returncode; break
            try: urllib.request.urlopen(f"http://127.0.0.1:{a.port}/health", timeout=3); r["ready"] = True; break
            except Exception: time.sleep(3)
        r["boot_s"] = round(time.time() - t0, 1)
        if r["ready"]:
            for kind in ("coding", "structured", "coding"):
                n0 = len(K.read_proposal_log(pl))
                try: r["responses"].append(ask(kind))
                except Exception as ex: r["responses"].append({"kind": kind, "error": repr(ex)})
                rows = K.read_proposal_log(pl)[n0:]
                r["per_request_windows"].append({k: v for k, v in K.analyze_windows(rows).items() if k != "committed"})
    finally:
        for sg in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(p.pid, sg)
            except ProcessLookupError: break
            try: p.wait(timeout=60); break
            except subprocess.TimeoutExpired: continue
        r["smi"] = smi.stop(); out.close()
    txt = (d / "server.out").read_text(errors="replace")
    r["server_done_lines"] = [l for l in txt.splitlines() if " done " in l and "tg=" in l]
    r["acc_pct"] = [int(x) for x in re.findall(r"acc=(\d+)%", txt)]
    r["tokens_per_window"] = [float(x) for x in re.findall(r"dl=([\d.]+)", txt)]
    r["tg_tok_s"] = [float(x) for x in re.findall(r"tg=\d+ ([\d.]+)t/s", txt)]
    r["draft_log_lines"] = len(dl.read_text().splitlines()) if dl.exists() else 0
    r["harvest"] = harvest(home, tag)
    lf = r["harvest"].get("engine_log")
    log_txt = pathlib.Path(lf).read_text(errors="replace") if lf and pathlib.Path(lf).exists() else ""
    r["mtp_load_lines"] = K.mtp_load_lines(log_txt) + K.mtp_load_lines(txt)
    r["mtp_head_lines"] = K.mtp_head_lines(log_txt) + K.mtp_head_lines(txt)
    r["dflash2_exec_lines"] = K.dflash2_exec_lines(log_txt) + K.dflash2_exec_lines(txt)
    rows = K.read_proposal_log(pl)
    r["windows"] = {k: v for k, v in K.analyze_windows(rows).items() if k != "committed"}
    r["committed_tokens"] = K.analyze_windows(rows)["committed"]
    return r


def run_generate(tag, ids, extra=()):
    """`basalt --model PACK --tokens-file ...`: the generate loop, the only path that applies --spec-corrupt."""
    d = OUT / tag; d.mkdir(parents=True, exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    pl = d / "proposals.jsonl"
    if pl.exists(): pl.unlink()
    (d / "ids.txt").write_text(",".join(map(str, ids)))
    cmd = [a.engine + "/bin/basalt", "--model", a.mt_pack, "--tokens-file", str(d / "ids.txt"), "--max-context", a.max_context, "--kv", "nvfp4",
           "--spec", "4", "--drafter", "mtp", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024",
           "--expert-profile", a.prof, "--max-new", "96", *extra]
    smi = Smi()
    p = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, HOME=str(home), BASALT_QWEN4_PROPOSAL_LOG=str(pl)), timeout=900)
    (d / "stdout.txt").write_text(p.stdout); (d / "stderr.txt").write_text(p.stderr)
    r = {"cmd": cmd, "rc": p.returncode, "smi": smi.stop()}
    m = re.search(r"^output\s*:\s*([\d ]+)$", p.stdout, re.M)
    r["tokens"] = [int(x) for x in m.group(1).split()] if m else []
    m = re.search(r"^speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+)", p.stdout, re.M)
    r["report_rounds"], r["report_accepted"], r["report_proposed"] = (int(m.group(1)), int(m.group(3)), int(m.group(4))) if m else (0, 0, 0)
    r["mtp_load_lines"] = K.mtp_load_lines(p.stderr) + K.mtp_load_lines(p.stdout)
    r["mtp_head_lines"] = K.mtp_head_lines(p.stderr) + K.mtp_head_lines(p.stdout)
    r["dflash2_exec_lines"] = K.dflash2_exec_lines(p.stderr) + K.dflash2_exec_lines(p.stdout)
    w = K.analyze_windows(K.read_proposal_log(pl))
    r["committed_tokens"] = w.pop("committed"); r["windows"] = w
    r["harvest"] = harvest(home, tag, d / "stderr.txt")
    return r


def run_spec0_tokens(tag, pack, ids, prefill):
    """Speculation off, the stdin protocol, the generate run's prefill chunk: the committed-token control for the generate loop's MTP runs."""
    e = Stdin(tag, pack, 0, prefill=prefill)
    r = {"cmd": e.cmd, "ready": e.ready}
    try:
        if e.ready: r["tokens"], r["done"] = e.req("GEN 96 temperature=0 " + ",".join(map(str, ids)))
    finally:
        r["smi"] = e.close()
    r["harvest"] = harvest(e.home, tag, e.dir / "engine.err")
    return r


def first_diff(x, y):
    n = min(len(x), len(y)); return next((i for i in range(n) if x[i] != y[i]), None if len(x) == len(y) else n)


def main():
    D = json.load(open(a.data))
    c = {}
    if a.controls:   # the speculation-off target-logit controls: smoke1 passed them; repeated only when the identity changed
        for tag, pack in (("ctl-KV", a.kv_pack), ("ctl-MT", a.mt_pack)):
            c[tag], _ = run_control(tag, pack, D); R["phases"]["control"] = c; save()
        k, m = c["ctl-KV"], c["ctl-MT"]
        check("control_both_booted", k["ready"] and m["ready"])
        if k["ready"] and m["ready"]:
            same_rows = {n: (k["requests"][n][1] == m["requests"][n][1] and k["requests"][n][2] > 0) for n in k["requests"]}
            check("control_score_rows_identical", all(same_rows.values()), per_request=same_rows)
            check("control_greedy_tokens_identical", k["gen_tokens"] == m["gen_tokens"] and len(k["gen_tokens"]) > 0, n_tokens=len(k["gen_tokens"]))
    # --- served, --drafter mtp: a coding and a structured prompt, then the coding prompt again
    M = {}
    for tag, spec in (("mtp-s4", 4), ("mtp-s0", 0)):
        M[tag] = run_serve(tag, spec); R["phases"]["serve"] = M; save()
    s4, s0 = M["mtp-s4"], M["mtp-s0"]
    w4 = s4["windows"]
    check("serve_mtp_drafter_initialized_and_dflash2_absent", s4["ready"] and len(s4["mtp_load_lines"]) >= 1 and len(s4["mtp_head_lines"]) >= 1 and not s4["dflash2_exec_lines"] and K.only_mtp(w4),
          mtp_load_lines=s4["mtp_load_lines"][:2], mtp_head_lines=s4["mtp_head_lines"][:1], dflash2_exec_lines=s4["dflash2_exec_lines"][:2], window_sources=w4["sources"])
    check("serve_generation_ok", s4["ready"] and len(s4["responses"]) == 3 and all("error" not in x and x["content"].strip() for x in s4["responses"]),
          boot_s=s4.get("boot_s"), finish=[x.get("finish_reason") for x in s4["responses"]])
    dr = s4["harvest"].get("drafts", [])   # the engine's own per-request line: "drafts accepted A of P"
    per = {x["kind"] + str(i): dr[i] for i, x in enumerate(s4["responses"]) if i < len(dr)}
    check("serve_mtp_nonzero_proposals_acceptance_commits_per_prompt",
          len(per) == 3 and all(v[0] > 0 and v[1] > 0 for v in per.values()) and len(s4["tokens_per_window"]) == 3 and all(t > 1.0 for t in s4["tokens_per_window"]),
          accepted_proposed_per_request={k: v for k, v in per.items()}, tokens_per_window=s4["tokens_per_window"], acc_pct=s4["acc_pct"],
          tg_tok_s=s4["tg_tok_s"], speculation_off_tg_tok_s=s0["tg_tok_s"], proposal_log_sources=w4["sources"])
    check("serve_all_windows_commit_only_verified_tokens", w4["all_windows_commit_prefix_of_target_rows"], windows=w4["windows"])
    st = [x for x in s4["responses"] if x["kind"] == "structured"]
    ok_json = False
    try:
        j = json.loads(st[0]["content"]); ok_json = set(j) == set(SCHEMA["required"]) and j["severity"] in SCHEMA["properties"]["severity"]["enum"] and isinstance(j["estimate_hours"], int)
    except Exception: pass
    check("serve_structured_output_valid", ok_json, content=(st[0]["content"][:200] if st else None))
    code = s4["responses"][0]["content"] if s4["responses"] else ""
    check("serve_coding_output_plausible", "def merge_intervals" in code, chars=len(code))
    same0 = [x["content"] == y["content"] for x, y in zip(s0["responses"], s4["responses"])] if s0["ready"] else None
    check("serve_text_equals_speculation_off_text", bool(same0) and all(same0), per_request=same0, spec0_tg_tok_s=s0["tg_tok_s"], mtp_tg_tok_s=s4["tg_tok_s"])
    # --- generate loop: clean and forced rejection
    ids = D["tf"]["code0"][:256]
    G = {}
    for tag, extra in (("gen-mtp-clean", ()), ("gen-mtp-corrupt3", ("--spec-corrupt", "3"))):
        G[tag] = run_generate(tag, ids, extra); R["phases"]["generate"] = G; save()
    gc, gx = G["gen-mtp-clean"], G["gen-mtp-corrupt3"]
    wc, wx = gc["windows"], gx["windows"]
    check("gen_mtp_drafter_initialized_and_dflash2_absent", gc["rc"] == 0 and gx["rc"] == 0 and len(gc["mtp_load_lines"]) >= 1 and len(gx["mtp_load_lines"]) >= 1 and len(gc["mtp_head_lines"]) >= 1
          and not gc["dflash2_exec_lines"] and not gx["dflash2_exec_lines"] and K.only_mtp(wc) and K.only_mtp(wx),
          clean_load=gc["mtp_load_lines"][:1], sources=[wc["sources"], wx["sources"]])
    check("gen_clean_run_has_no_corrupted_windows_and_real_proposals", wc["corrupted_windows"] == 0 and wc["proposed"] > 0 and wc["accepted"] > 0,
          clean=[wc["proposed"], wc["accepted"], wc["windows"]])
    check("gen_corruption_took_effect", wx["corrupted_windows"] > 0, corrupted_windows=wx["corrupted_windows"], windows=wx["windows_with_drafts"])
    check("gen_every_corrupted_window_was_rejected_and_committed_only_verified_tokens",
          wx["corrupted_windows"] > 0 and wx["corrupted_cut"] == wx["corrupted_windows"] and wx["corrupted_commit_matches_target_rows"] == wx["corrupted_windows"]
          and wx["all_windows_commit_prefix_of_target_rows"],
          corrupted=wx["corrupted_windows"], cut=wx["corrupted_cut"], commit_ok=wx["corrupted_commit_matches_target_rows"])
    rc_, rx_ = wc["accepted"] / max(1, wc["proposed"]), wx["accepted"] / max(1, wx["proposed"])
    check("gen_forced_rejection_lowered_acceptance", wx["proposed"] > 0 and rx_ < rc_, clean_rate=round(rc_, 4), corrupt_rate=round(rx_, 4),
          clean=[wc["accepted"], wc["proposed"]], corrupt=[wx["accepted"], wx["proposed"]], report_lines=[[gc["report_accepted"], gc["report_proposed"]], [gx["report_accepted"], gx["report_proposed"]]])
    check("gen_corrupt_output_identical_to_clean_output", len(gc["tokens"]) > 0 and gc["tokens"] == gx["tokens"], n=len(gc["tokens"]), first_diff=first_diff(gc["tokens"], gx["tokens"]))
    cs, ot = gc["committed_tokens"], gc["tokens"]
    R["checks"]["gen_committed_stream_vs_output"] = {"pass": True, "informational": True, "n_committed": len(cs), "n_output": len(ot), "first_diff": first_diff(cs, ot),
                                                      "first_diff_shifted_by_one": first_diff(cs, ot[1:]), "note": "the proposal log's committed tokens against the printed output (the first token may come from the prompt pass)"}
    g0 = run_spec0_tokens("ctl-spec0-p256", a.mt_pack, ids, "256"); R["phases"]["spec0_control"] = g0; save()
    t0_ = g0.get("tokens", [])
    check("spec0_control_ran", g0["ready"] and len(t0_) == 96, n=len(t0_))
    R["checks"]["gen_mtp_vs_speculation_off_same_prefill"] = {"pass": True, "informational": True, "clean_identical": gc["tokens"] == t0_, "clean_first_diff": first_diff(gc["tokens"], t0_),
        "corrupt_identical": gx["tokens"] == t0_, "note": "speculation off (stdin protocol, --prefill 256, same pack and ids) against the generate loop's MTP clean and corrupted runs; verification batch shape can fork greedy output, so a difference is reported with its position, not assumed to be a defect"}
    if a.ref_tokens and pathlib.Path(a.ref_tokens).exists():
        ref = json.load(open(a.ref_tokens))
        R["checks"]["gen_vs_speculation_off_tokens"] = {"pass": True, "informational": True, "identical": gc["tokens"] == ref, "first_diff": first_diff(gc["tokens"], ref),
                                                        "n": [len(gc["tokens"]), len(ref)], "note": "speculation-off control: smoke1 ctl-MT, same pack, engine and prompt ids; verification batch shape can fork greedy output"}
    for t, h in [(t, r.get("harvest", {})) for t, r in {**M, **G}.items()]:
        slots, pre = h.get("expert_cache_slots"), h.get("prefilled")
        check(f"experts_resident_10240[{t}]", slots == 10240 and pre == [10240, 10240] and h.get("resident_hit_path_10240"), slots=slots, prefilled=pre)
    allp = {**c, **M, **G}
    R["memory"] = {t: {"smi": allp[t].get("smi"), "slots": allp[t].get("harvest", {}).get("expert_cache_slots")} for t in allp}
    unexpected = {t: allp[t].get("harvest", {}).get("unexpected_warning_lines", []) for t in allp}
    R["unexpected_lines"] = unexpected
    R["checks"]["unexpected_warning_lines"] = {"pass": True, "informational": True, "n": sum(len(v) for v in unexpected.values()), "note": "listed in unexpected_lines; adjudicated by hand"}
    gating = [n for n, v in R["checks"].items() if not v.get("informational")]
    R["verdict"] = "GPU-SMOKE-PASS" if all(R["checks"][n]["pass"] for n in gating) else "GPU-SMOKE-FAIL"
    R["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()); save()
    print("VERDICT", R["verdict"])


try:
    main()
except BaseException as ex:
    R["driver_exception"] = repr(ex); R["verdict"] = "GPU-SMOKE-FAIL"; save(); raise
