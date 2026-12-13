# CROWN KTOP-NORM evaluation harness (Tier 1 discovery data)

Arms (one engine `basalt-crown-ktop`, env only): K8 (KTOP unset, control), K12n (`BASALT_QWEN4_KTOP=12 BASALT_QWEN4_KTOP_NORM=token_alpha`), K16n (same with 16).
Pack R0-dense-q8, `--kv int8 --spec 0`. Behavior-changing opt-in experiment; not a BF16 restoration; waives no CROWN protocol v1 criterion; nothing here qualifies a candidate.

| file | role |
|---|---|
| `slice.json`, `mk_slice.py`, `corpus_index.json` | fixed workload (seed 20261212): 40 coding ids, 4 critical tool tasks x2 + act1-027, 32K retrieval 80 prompts |
| `aggregate.py` | run dir -> `results.json`; `armcheck` (engine banner and ktop lines against the arm); `verdict` (job verdict from measured fields) |
| `grade.py` | Mac: coding (`analyze.grade_one`), tools (`grade_toolcall_v3` raw and permission-filtered), retrieval slots |
| `gate.py` | G1/G2 stop gates: prints the rule, every check, CONTINUE / CLOSE / INCOMPLETE |
| `ktop_probe.py`, `ktop_spec_probe.py` | boot/determinism probe; speed and DFlash2 acceptance probe (copy of `spec_probe_crown.py` with `--kv`) |
| `../jobs/ktop/` | `ktop_lib.sh`, `job_crown_ktop_{s1,s2,s3,dry}.sh`, `stage.sh` (copy to esnixi), `submit.sh`, `collect.sh` (pull, grade, aggregate) |

Flow: `stage.sh`; `submit.sh s1`; `collect.sh run-<job id>`; `gate.py --results <run>/results.json --stage g1`; `submit.sh s2 <s1 job id>`; `collect.sh` (MERGE=<s1 results.json>);
`gate.py --stage auto`; s3 only after a G2 CONTINUE. Tests: `python3 -m pytest tests/crown/test_ktop_gate.py`.
