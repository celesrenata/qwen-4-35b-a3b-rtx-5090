# crown-rc selection state (CR-13)
Written 2026-12-13. Doc: `docs/crown/CR13_SELECTION.md`. D protocol: `docs/crown/CR13_D_PROTOCOL.md` (frozen at 81177b9, before any D grade was read).
## Result
Selected default: incumbent F `c072w-d8` (engine sha256 9450ff8a...cd7e5, pack R0M-KV sha256 713ac2fb...f646c). No candidate qualifies. Ranked fallback list: [F]. Nothing to deploy.
- A int8: corpus 156 (repeat 154), E4 700, criteria 1, 4, 5, 9 unmet: rejected.
- B k8v5: corpus 170, E4 703, criteria 4, 5, 9 unmet: rejected.
- C nvfp4: corpus 162, E4 695, criteria 4, 5, 9 unmet: rejected.
- D R0M-KV on integrated engine: corpus 145 < 147 (D1), 1339.1 vs 1567.5 tasks/GPU-h = 0.854x (D2): rejected, D3 to D8 not run, `job_cr13_d.sh` never submitted.
- E closed in CR11 screen. CR12 KTOP-NORM closed at G2. F6 closed.
Profiles: default coding = F (only automatic-routing entry); high-capacity, higher-fidelity = none qualified; experimental = A, C, B (order by fewest critical failures), rc2-pc, KTOP-NORM (closed, opt-in).
## Engine record
crown-rc2 landed and passed Tier 0 (gpuq 20261212-171849-crown-rc2-tier0b succeeded/pass), sha256 549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec. Candidates A to D were measured on basalt-crown-rc-k8v5 (7ff2705f...). The selected default does not use either.
## Inputs read
CR04C_UPSTREAM.md (c0eb666 closeout), CR11_FINALISTS.md (4869bf2), CR12_KTOP_NORM.md (41c7bdb, on overclock/crown-packs), step1-3 state, QUALIFICATION_PROTOCOL.md (unchanged, not edited).
## gpuq (state read, no markers written)
This step submitted no GPU job. Read: cr11-corpus-A..D and A-r2, rc2-tier0b, rc2-pc: succeeded.
## Corpus regrade
`python3 tools/crown/t2_taskdiff.py /tmp/crown3raw r1 oc-c072w-D8 crown-D crown-A crown-B crown-C --json results/crown/CR13/corpus_r1_taskdiff.json`; r2, r3 incumbent regraded: 147/185 each.
