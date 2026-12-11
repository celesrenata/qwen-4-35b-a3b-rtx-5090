#!/usr/bin/env python3
"""LV-01D capacity tables from the collected result records (collect on esnixi: every /var/lib/foxfire/leviathan/lv01/d/<name>-<jobid>/a*/result.json).
usage: basin_report.py ALL.json  -> markdown on stdout. Every attempt is one row; fields are the measured ones basin_capacity.py recorded."""
import json, sys
d = json.load(open(sys.argv[1]))
def jid(x): return x["dir"].split("-", 2)[-1] if False else "-".join(x["dir"].split("-lv01d-")[0].split("-")[-2:]) + "-lv01d-" + x["dir"].split("-lv01d-")[1]
def ctx(c): return {262144: "256K", 524288: "512K", 1048000: "1M"}.get(c, str(c))
def ledger_cell(x):   # CROWN CR-07: the engine's ledger line of the run (result.json "ledger"); '-' for records from before it existed
    l = (x.get("ledger") or {}).get("last")
    return "-" if not l else f"{l['admitted']} / {l['committed_tokens']} / {l['host_mib']:.0f} / {l['hot_mib']:.0f} / {l['workspace_mib']:.0f}"
def mb(x): return "-" if not x else f"{x/2**20:.0f}"
print("| gpuq job | att | config | spec | hot cells/layer/slot | status | exact (prompt+completion = target) | decoding at once | min experts | pool waits | peak VRAM MiB | host pinned K/V GiB (all sessions) | MemAvailable min GiB | PCIe rx MB/s mean (overlap) | hit % | H2D MiB total | miss blocks/layer-round | decode tok/s, all sessions | ledger (last): admitted / committed tokens / host MiB / hot MiB / workspace MiB |")
print("|" + "---|" * 19)
for x in d:
    if "-124430-" in x["dir"] or "-124629-" in x["dir"]: continue   # first sweep (logit_bias / 'count' prompt harness defects): listed separately
    ex = x["exact"]; exs = "-" if ex is None else (f"{sum(ex)}/{len(ex)}")
    tot = x["total"]; occ = x["occ"] or []
    print(f"| {jid(x)} | {x['att']} | {x['S']}x{ctx(x['ctx'])} | {x['spec']} | {x['N'] or 'resident'} | {x['status']} | {exs} @ {tot} | {x['dec'] if x['dec'] is not None else '-'}/{x['S']} | {x['minexp'] or '-'} | {x['pool_waits']} | {x['peak'] or '-'} | "
          f"{x['pre_pinned_gib'] if x['N'] else 0} | {(x['host'] or {}).get('min_mem_available_gib','-')} | {((x['pcie_win'] or {}).get('rx_MBps') or {}).get('mean','-')} | {x['cn']['hit_pct'] or '-'} | {mb(x['cn']['h2d_bytes'])} | "
          f"{x['cn']['blocks_per_round'] or '-'} | {x['tokps'] or '-'} | {ledger_cell(x)} |")
