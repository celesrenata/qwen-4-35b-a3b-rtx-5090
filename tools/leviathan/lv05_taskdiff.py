#!/usr/bin/env python3
"""LV-05 offline task diff: FP32 vs FP8 indexer on the AS-01 L6-full runs.

Reads responses.jsonl and analysis-*.json for as-hk-fp32-D8, as-hk-fp8-D8 and
as-int-fp8-D8, reproduces the validated counts (147 vs 145, 10 lost / 8 gained),
checks hk-fp8 == INTEGRATED fp8 per task, categorizes lost/gained tasks, and
measures where the FP32 and FP8 outputs first diverge (character position in
reasoning + content + tool-call text; token ids are not stored in the rows).
Output: tools/leviathan/data/lv05_taskdiff.json
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, ".agents/tasks/overclock/raw/a01/r1")
OUT = os.path.join(ROOT, "tools/leviathan/data/lv05_taskdiff.json")
ARMS = ["as-hk-fp32-D8", "as-hk-fp8-D8", "as-int-fp8-D8"]
NAMED = ["needle-32-001", "toolcall-128-017", "toolcall-32-098", "toolcall-32-030"]


def load(arm):
    d = os.path.join(RAW, arm, "L6-full")
    resp = {}
    for line in open(os.path.join(d, "responses.jsonl")):
        r = json.loads(line)
        resp[r["id"]] = r
    ana = json.load(open(os.path.join(RAW, f"analysis-{arm}.json")))[arm]
    rows = {r["id"]: r for r in ana["rows"]["L6-full"]}
    return resp, rows, ana["passes"]["L6-full"], ana["boot"]


def out_text(r):
    parts = []
    parts.append("R:" + (r.get("reasoning") or ""))
    parts.append("C:" + (r.get("content") or ""))
    for tc in r.get("tool_calls") or []:
        f = tc.get("function", {})
        parts.append("T:" + f.get("name", "") + "(" + f.get("arguments", "") + ")")
    return "\n".join(parts)


def first_diff(a, b):
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    return None if len(a) == len(b) else n


def kind(tid):
    return tid.split("-")[0]


def length(tid):
    return tid.split("-")[1] + "K"


def binom_two_sided(k, n):
    """exact two-sided sign test p for k of n discordant pairs under p=0.5"""
    from math import comb
    k = min(k, n - k)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def arm_noise(base_resp):
    """Every L6-full arm vs as-hk-fp32-D8: validated count and byte-identical outputs; plus r1/r2/r3 re-runs."""
    rows, rerun = [], []
    btxt = {t: out_text(r) for t, r in base_resp.items()}
    for arm in sorted(os.listdir(RAW)):
        d = os.path.join(RAW, arm, "L6-full", "responses.jsonl")
        a = os.path.join(RAW, f"analysis-{arm}.json")
        if not (os.path.isfile(d) and os.path.isfile(a)):
            continue
        ana = json.load(open(a))[arm]
        cmd = ana["boot"]["cmd"]
        resp = {json.loads(l)["id"]: json.loads(l) for l in open(d)}
        same = sum(1 for t in btxt if t in resp and out_text(resp[t]) == btxt[t])
        rows.append({"arm": arm, "validated": ana["passes"]["L6-full"]["validated"],
                     "identical_to_hk_fp32": same, "n": len(btxt),
                     "indexer_fp8": "--indexer-fp8" in cmd, "spec": cmd[cmd.index("--spec") + 1],
                     "bin": cmd[0].split("/")[3] if cmd[0].startswith("/nix/store/") else cmd[0]})
    for arm in ["oc-c072w-D8", "oc-int-D8"]:
        txt = {}
        for r in ["r1", "r2", "r3"]:
            d = os.path.join(ROOT, ".agents/tasks/overclock/raw/a01", r, arm, "L6-full", "responses.jsonl")
            txt[r] = {json.loads(l)["id"]: out_text(json.loads(l)) for l in open(d)}
        same = sum(1 for t in txt["r1"] if txt["r1"][t] == txt["r2"].get(t) == txt["r3"].get(t))
        rerun.append({"arm": arm, "tasks_identical_across_r1_r2_r3": same, "n": len(txt["r1"])})
    return rows, rerun


def main():
    data = {a: load(a) for a in ARMS}
    f32, f8, i8 = (data[a] for a in ARMS)
    ids = sorted(f32[1])
    assert ids == sorted(f8[1]) == sorted(i8[1]), "task id sets differ"
    sc = {a: {t: data[a][1][t]["score"] for t in ids} for a in ARMS}
    valid = {a: sum(1 for t in ids if sc[a][t] == 1.0) for a in ARMS}
    lost = [t for t in ids if sc[ARMS[0]][t] == 1.0 and sc[ARMS[1]][t] != 1.0]
    gained = [t for t in ids if sc[ARMS[0]][t] != 1.0 and sc[ARMS[1]][t] == 1.0]
    both_fail = [t for t in ids if sc[ARMS[0]][t] != 1.0 and sc[ARMS[1]][t] != 1.0]
    hk_eq_int = [t for t in ids if sc[ARMS[1]][t] != sc[ARMS[2]][t]]
    out_identical_hk_int = sum(1 for t in ids if out_text(f8[0][t]) == out_text(i8[0][t]))
    out_identical_f32_f8 = sum(1 for t in ids if out_text(f32[0][t]) == out_text(f8[0][t]))

    def cat(tids):
        c = {}
        for t in tids:
            k = (kind(t), length(t))
            c[f"{k[0]}-{k[1]}"] = c.get(f"{k[0]}-{k[1]}", 0) + 1
        return c

    def detail(t, a_from, a_to):
        ra, rb = data[a_from][0][t], data[a_to][0][t]
        pos = first_diff(out_text(ra), out_text(rb))
        return {
            "id": t, "kind": kind(t), "ctx": length(t),
            "prompt_tokens": ra["prompt_tokens"],
            "score_fp32": sc[ARMS[0]][t], "score_fp8": sc[ARMS[1]][t],
            "completion_tokens_fp32": data[ARMS[0]][0][t]["completion_tokens"],
            "completion_tokens_fp8": data[ARMS[1]][0][t]["completion_tokens"],
            "first_diverging_char": pos,
            "identical_output": pos is None,
            "output_chars_fp32": len(out_text(data[ARMS[0]][0][t])),
        }

    detail_lost = [detail(t, ARMS[0], ARMS[1]) for t in lost]
    detail_gained = [detail(t, ARMS[0], ARMS[1]) for t in gained]

    def fp32_error(t):
        r = f32[0][t]
        return {
            "id": t, "finish": r["finish_reason"],
            "fp32_content": (r.get("content") or "")[:400],
            "fp32_tool_calls": [
                {"name": tc["function"]["name"], "arguments": tc["function"]["arguments"][:400]}
                for tc in (r.get("tool_calls") or [])
            ],
            "fp8_content": (f8[0][t].get("content") or "")[:400],
            "fp8_tool_calls": [
                {"name": tc["function"]["name"], "arguments": tc["function"]["arguments"][:400]}
                for tc in (f8[0][t].get("tool_calls") or [])
            ],
        }

    named = {}
    for t in NAMED:
        if t in ids:
            d = detail(t, ARMS[0], ARMS[1])
            d["in_lost"] = t in lost
            d["in_gained"] = t in gained
            d["fp32_tool_calls"] = fp32_error(t)["fp32_tool_calls"]
            d["fp8_tool_calls"] = fp32_error(t)["fp8_tool_calls"]
            d["fp32_content"] = fp32_error(t)["fp32_content"]
            d["fp8_content"] = fp32_error(t)["fp8_content"]
            named[t] = d

    noise_rows, rerun = arm_noise(f32[0])
    res = {
        "arms": ARMS,
        "sign_test_lost_vs_gained_p": binom_two_sided(len(lost), len(lost) + len(gained)),
        "arm_noise_vs_hk_fp32": noise_rows,
        "fp32_rerun_stability": rerun,
        "n_tasks": len(ids),
        "validated": valid,
        "validated_from_analysis_passes": {a: data[a][2]["validated"] for a in ARMS},
        "lost_count": len(lost), "gained_count": len(gained),
        "net": valid[ARMS[0]] - valid[ARMS[1]],
        "both_fail_count": len(both_fail),
        "hk_fp8_equals_integrated_fp8_per_task_score": not hk_eq_int,
        "hk_fp8_vs_integrated_score_mismatch_ids": hk_eq_int,
        "hk_fp8_vs_integrated_identical_output_count": out_identical_hk_int,
        "fp32_vs_fp8_identical_output_count": out_identical_f32_f8,
        "lost_by_kind_ctx": cat(lost), "gained_by_kind_ctx": cat(gained),
        "lost": detail_lost, "gained": detail_gained,
        "fp32_errors_on_gained": [fp32_error(t) for t in gained],
        "named_tasks": named,
        "engines": {a: {"bin": data[a][3]["cmd"][0],
                        "indexer_fp8_flag": "--indexer-fp8" in data[a][3]["cmd"]} for a in ARMS},
        "divergence_note": "first_diverging_char indexes the string 'R:reasoning\\nC:content\\nT:name(args)'; "
                           "token ids are not stored. Small values mean the output differs from the first generated tokens.",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w"), indent=1)
    print(f"validated {valid}")
    print(f"net {res['net']} (fp32 {valid[ARMS[0]]} vs fp8 {valid[ARMS[1]]}); {len(lost)} lost / {len(gained)} gained")
    print("hk-fp8 == integrated-fp8 per-task score:", not hk_eq_int, "; identical outputs", out_identical_hk_int, "/", len(ids))
    print("sign test p (10 vs 8):", round(res["sign_test_lost_vs_gained_p"], 3))
    for r in rerun:
        print("rerun", r)
    for r in noise_rows:
        print(f"  {r['arm']:16s} valid={r['validated']} identical={r['identical_to_hk_fp32']}/{r['n']} fp8={r['indexer_fp8']} spec={r['spec']}")
    print("lost by kind/ctx:", res["lost_by_kind_ctx"])
    print("gained by kind/ctx:", res["gained_by_kind_ctx"])
    for d in detail_lost + detail_gained:
        print(d["id"], "lost" if d["id"] in lost else "gained", "div@", d["first_diverging_char"], "of", d["output_chars_fp32"])
    ok = (len(lost), len(gained), valid[ARMS[0]], valid[ARMS[1]]) == (10, 8, 147, 145) and not hk_eq_int
    print("REPRODUCED" if ok else "NOT REPRODUCED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
