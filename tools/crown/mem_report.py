#!/usr/bin/env python3
"""CROWN CR-07 item 10: markdown tables for docs/crown/CR07_ELASTIC_MEMORY.md from the capacity and growth results on esnixi
(/var/lib/foxfire/crown/mem/{cap,growth}) and the gpuq state of each job (`gpuq status JOB`). Every number comes from a result.json /
summary.json written by the job; the state is gpuq's, the verdict is the job's own verdict file. Usage: mem_report.py JOB [JOB...]"""
import glob, json, os, subprocess, sys
ROOT = "/var/lib/foxfire/crown/mem"; Q = "/var/lib/foxfire/gpuq/jobs"
def state(j):
    try: return json.loads(subprocess.run(["gpuq", "status", j], capture_output=True, text=True).stdout.split(" ", 4)[-1])["state"]
    except Exception: return open(f"{Q}/{j}/state").read().strip() if os.path.exists(f"{Q}/{j}/state") else "?"
def verdict(j):
    p = f"{Q}/{j}/verdict"; return open(p).read().strip() if os.path.exists(p) else "?"
def engine(d):
    for p in (f"{d}/hash.txt",):
        if os.path.exists(p): return open(p).read().split("sha256 ")[1][:8]
    return "?"
def f(x, nd=0):
    if x is None: return "-"
    return f"{x:,.{nd}f}" if isinstance(x, (int, float)) else str(x)
cap, grow, other = [], [], []
for j in sys.argv[1:]:
    ds = glob.glob(f"{ROOT}/cap/*-{j}"); gs = glob.glob(f"{ROOT}/growth/*/{j}")
    if ds:
        d = ds[0]; s = json.load(open(f"{d}/summary.json")) if os.path.exists(f"{d}/summary.json") else {"attempts": []}
        rs = [json.load(open(p)) for p in sorted(glob.glob(f"{d}/a*/result.json"))]
        for i, (a, r) in enumerate(zip(s["attempts"], rs)):
            ar = r.get("args") or {}; led = (r.get("ledger") or {}).get("last") or {}; t = r.get("telemetry") or {}; h = t.get("host") or {}
            rx = a.get("pcie_rx_MBps") or {}
            cap.append((j, i + 1, state(j), verdict(j), engine(d), ar.get("slot_contexts") or f"{ar.get('sessions')}x{ar.get('ctx')}", ar.get("spec"), ar.get("kv_resident"),
                        ar.get("kv_ram_pool_mib"), a["status"], a.get("occupancy_tokens_held"), a.get("ledger_max_committed_tokens"), a.get("ledger_max_admitted"),
                        a.get("ledger_max_active"), a.get("min_expert_slots"), a.get("max_sessions_decoding_at_once"), a.get("peak_vram_mib"), (r.get("ledger") or {}).get("max_host_mib"),
                        led.get("host_fragmentation_mib"), h.get("peak_mlocked_gib"), a.get("host_min_mem_available_gib"), rx.get("mean"), rx.get("max"), a.get("hit_pct"),
                        a.get("decode_tokps_overlap_total"), a.get("why")))
        if not s["attempts"]: other.append((j, state(j), verdict(j), "no attempt result"))
    elif gs:
        d = gs[0]; r = json.load(open(f"{d}/result.json")) if os.path.exists(f"{d}/result.json") else None
        grow.append((j, state(j), verdict(j), engine(d), r))
    else: other.append((j, state(j), verdict(j), "no result directory"))
print("| Job | Att. | gpuq state / verdict | Engine | Slots | Spec | Hot cells | Pool MiB | Result | Held tokens | Committed (ledger max) | Admitted / active (max) | Experts (min) | Decoding at once | VRAM peak MiB | Host committed MiB (max) | Fragmentation MiB | Mlocked GiB (peak) | MemAvailable min GiB | PCIe rx MB/s mean / max | Hit % | tok/s (overlap) | Failed checks |")
print("|" + "---|" * 23)
for c in cap:
    (j, at, st, vd, en, sl, sp, hot, pool, res, held, com, adm, act, exp, conc, vram, hmib, frag, ml, mav, rxm, rxx, hit, tps, why) = c
    print(f"| `{j}` | a{at} | {st} / {vd} | {en} | {sl} | {sp} | {hot} | {f(pool)} | {res} | {f(held)} | {f(com)} | {f(adm)} / {f(act)} | {f(exp)} | {f(conc)} | {f(vram)} | {f(hmib)} | {f(frag, 1)} | {f(ml, 2)} | {f(mav, 2)} | {f(rxm)} / {f(rxx)} | {f(hit, 2)} | {f(tps, 1)} | {why if res != 'pass' and why else ''} |".replace("\n", " "))
print()
for (j, st, vd, en, r) in grow:
    print(f"**`{j}`** ({st} / {vd}, engine {en}, {r['args']['spec'] if r else '?'}, slots {r['args']['slot_contexts'] if r else '?'}, pool {r['args']['kv_ram_pool_mib'] if r else '?'} MiB): "
          + (f"result {r['status']}, experts min {r['min_expert_slots']}, VRAM peak {r['peak_vram_mib']} MiB, MemAvailable min {r['min_mem_available_gib']} GiB, boot {r['boot_s']} s" if r else "no result.json"))
    if r:
        print("\n| Phase | Conversations | Tokens sent (prompt + completion) | Ledger committed peak | Committed after | Admitted | Active | Host MiB | Fragmentation MiB | Wall s |\n|---|---|---|---|---|---|---|---|---|---|")
        for p in r["phases"]:
            l = p["ledger_after"] or {}
            print(f"| {p['name']} | {p['conversations']} | {f(p['tokens_sent'])} | {f(p['ledger_peak_committed'])} | {f(l.get('committed_tokens'))} | {l.get('admitted')} | {l.get('active')} | {f(l.get('host_mib'))} | {f(l.get('fragmentation_mib'), 1)} | {p['wall_s']} |")
        print("\nChecks: " + ", ".join(f"{k} {'ok' if v else 'FAILED'}" for k, v in r["checks"].items()) + "\n")
for o in other: print(f"- `{o[0]}`: {o[1]} / {o[2]} ({o[3]})")
