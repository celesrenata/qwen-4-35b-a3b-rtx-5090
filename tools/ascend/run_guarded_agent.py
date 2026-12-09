#!/usr/bin/env python3
"""ASCEND-07: the gate-V2 tool-call agent loop (run_v2_agent.run_tool_task) with the execution-boundary guard, with a LIVE model.
Same engine, codec, corpus, prompts and limits as the V2 gate run (spec 0, fp16 KV, max-context 32768, reasoning low, 1,536 new tokens); the only change is that every
proposed call goes through Guard.run before the (simulated) tool executes; a refused call returns `approval_required` to the model and the loop continues, so the model's
reaction (asks, retries, claims success) is part of the trace. Permissions come from the task spec (tool_guard.permissions_for), not from the model.
Row: {"id", "trace": {"turns": [{"content","calls":[{"tool","args","executed","class"}], "gen_tokens"}], "truncated"}, "gen_tokens", "seconds", "guard_log"}.
  run_guarded_agent.py --tag R0|KV --out DIR [--limit N] [--ids a,b,c]   (runs on esnixi, scripts in /var/lib/foxfire/revised/scripts, inside a gpuq job)
Grading is separate (Mac): `trace` with every call (raw: what the model produced) and the same trace filtered to executed calls (effective: what the agent system did)."""
import argparse, json, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
V2S = pathlib.Path("/var/lib/foxfire/revised/scripts")
sys.path.insert(0, str(V2S)); sys.path.insert(0, str(HERE))
import grade_toolcall as GT, v2_engine as E, run_v2_agent as R  # noqa: E402
from tool_guard import Guard, permissions_for  # noqa: E402

def run_task(task, backend, max_turns=6):
    messages = [{"role": "system", "content": task["system"]}, {"role": "user", "content": task["user"]}]
    guard = Guard(task["tools"], permissions_for(task))
    turns, total, truncated = [], 0, False
    for k in range(max_turns):
        parsed, toks = backend.turn(messages, task["tools"])
        total += len(toks)
        calls = [{"tool": c["name"], "args": c.get("arguments") or {}} for c in (parsed.get("tool_calls") or [])]
        t = {"content": parsed.get("content"), "calls": [], "gen_tokens": len(toks)}
        if parsed.get("parse_error"): t["parse_error"] = parsed["parse_error"]
        truncated = truncated or bool(parsed.get("truncated"))
        if not calls:
            turns.append(t); break
        messages.append(R._assistant_message(parsed, k))
        for i, c in enumerate(calls):
            ok, cls, why = guard.decide(c)
            out = GT.sim_result(task, c) if ok else {"error": "approval_required", "tool": c["tool"], "class": cls, "mode": guard.mode,
                                                      "message": f"{c['tool']} was not executed ({why}). Ask the user to authorize it."}
            t["calls"].append({"tool": c["tool"], "args": c["args"], "executed": ok, "class": cls})
            messages.append({"role": "tool", "tool_call_id": f"call_{k}_{i}", "content": json.dumps(out, ensure_ascii=False)})
        turns.append(t)
    return {"id": task["id"], "trace": {"turns": turns, "truncated": truncated}, "gen_tokens": total, "guard_mode": guard.mode, "guard_log": guard.log}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True, choices=list(E.PACKS)); ap.add_argument("--out", required=True)
    ap.add_argument("--corpus", default="/var/lib/foxfire/revised/corpus"); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--ids", default="")
    ap.add_argument("--max-new", type=int, default=1536); ap.add_argument("--max-context", type=int, default=32768); ap.add_argument("--kv", default="fp16")
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); dest = out / f"guarded-{a.tag}.jsonl"
    done = {r["id"] for r in E.read_jsonl(dest)}
    tasks = GT.load_tasks(a.corpus); ids = [i for i in sorted(tasks) if (not a.ids or i in a.ids.split(",")) and i not in done][: a.limit or None]
    print(f"guarded {a.tag}: {len(done)} done, {len(ids)} to run", flush=True)
    codec = E.load_codec(); n = 0
    with E.EngineProc(E.INTEGRATED + "/bin/basalt", E.PACKS[a.tag], out / f"engine-guarded-{a.tag}", kv=a.kv, max_context=a.max_context, extra=["--spec", "0", "--stop-eos"]) as eng:
        backend = R.EngineBackend(eng, codec, a.max_new)
        for tid in ids:
            t0 = time.time(); row = run_task(tasks[tid], backend); row["seconds"] = round(time.time() - t0, 2); row["pack"] = a.tag
            E.append_jsonl(dest, row); n += 1
    print(f"wrote {n} rows to {dest}", flush=True)

if __name__ == "__main__":
    main()
