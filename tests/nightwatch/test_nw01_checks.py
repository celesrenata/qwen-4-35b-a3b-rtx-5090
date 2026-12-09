import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "nightwatch" / "gpu"))
import nw01_checks as C

REAL_MTP = "12-08 15:17:47 basalt mtp: draft layer loaded, 318 MiB of VRAM (experts 216, dense 42), files read in 0.02 s (11538 MiB/s)"
SMOKE1_DF2 = "12-08 22:20:33 basalt dflash2: draft head over 40282 listed tokens and 1024 context rows"
SMOKE1_DF2_DISPATCH = "12-08 22:20:35 basalt generate: dflash2: dispatch big=q8 small=q8 selector=bf16"
SMOKE1_DF2_WEIGHTS = "12-08 22:20:29 basalt generate: dflash2: weights requested=stored loaded=q8 big=q8 small=q8 tensors bf16=45 q8=36 nvfp4=0 section_bytes=549472768 device_weight_bytes=549903872"
PACK_LINE = ("12-08 22:20:28 basalt generate: /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt experts "
             "(largest blob 1.77 MB), token embedding Q8_0 in mapped host memory")


SMOKE2_MTP = "12-09 03:25:40 basalt mtp: draft layer loaded, 286 MiB of VRAM (experts 216, dense 0), files read in 0.02 s (10349 MiB/s)"
SMOKE2_HEAD = "12-09 03:25:44 basalt mtp: draft head over 106568 tokens (rows read from the main head)"


def test_one_copy_pack_line_with_dense_zero_matches_and_head_line_matches():
    assert C.mtp_load_lines(SMOKE2_MTP) == [SMOKE2_MTP]
    assert C.mtp_load_lines(SMOKE2_MTP.split(" ", 2)[2]) == [SMOKE2_MTP.split(" ", 2)[2]]
    assert C.mtp_head_lines(SMOKE2_HEAD + "\n" + PACK_LINE + "\n" + SMOKE1_DF2) == [SMOKE2_HEAD]


def test_real_mtp_line_matches_with_and_without_stamp():
    assert C.mtp_load_lines(REAL_MTP) == [REAL_MTP]
    bare = REAL_MTP.split(" ", 2)[2]
    assert C.mtp_load_lines(bare) == [bare]


def test_file_names_and_unrelated_messages_never_match():
    text = "\n".join([PACK_LINE, SMOKE1_DF2, SMOKE1_DF2_DISPATCH, SMOKE1_DF2_WEIGHTS,
                      "basalt generate: loading /x/basalt mtp: draft layer loaded, 318 MiB of VRAM (experts 216, dense 42), files read in 0.02 s",   # embedded, not a whole line
                      "basalt mtp: draft layer loaded, 0 MiB of VRAM (experts 0, dense 0), files read in 0.02 s",                                    # zero sizes
                      "basalt mtp: draft layer loaded",                                                                                              # truncated
                      "the pack r0mkv-mtp1207 has an mtp drafter",
                      "mtp                      0.650 ms/round drafting (41 rounds), MTP prompt 31.3 ms, 275 MiB of VRAM"])                          # the report line is not the load line
    assert C.mtp_load_lines(text) == []
    assert C.mtp_head_lines("the pack r0mkv-mtp1207 has an mtp drafter\n" + PACK_LINE + "\nbasalt generate: draft head over 5 tokens") == []


def test_dflash2_execution_lines_are_found_and_weights_line_is_not_execution():
    assert C.dflash2_exec_lines(SMOKE1_DF2) == [SMOKE1_DF2]
    assert C.dflash2_exec_lines(SMOKE1_DF2_DISPATCH) == [SMOKE1_DF2_DISPATCH]
    assert C.dflash2_exec_lines(SMOKE1_DF2_WEIGHTS) == []        # section presence alone is not execution
    assert C.dflash2_exec_lines(PACK_LINE) == []


def row(source="mtp", T=4, accepted=2, corrupted=False, proposals=None):
    tr = list(range(100, 100 + T))
    return {"window": 1, "session": 0, "pos": 5, "T": T, "source": source, "corrupted": corrupted, "anchor": 1,
            "proposals": proposals or tr[: T - 1], "target_rows": tr, "sampled": tr, "accepted": accepted,
            "reject_row": accepted if accepted < T - 1 else None, "committed": tr[: accepted + 1], "verify_rows": list(range(T))}


def test_window_analysis_counts_and_source():
    s = C.analyze_windows([row(T=1, accepted=0, source="placeholder"), row(), row(accepted=3)])
    assert s["proposed"] == 6 and s["accepted"] == 5 and C.only_mtp(s)
    assert not C.only_mtp(C.analyze_windows([row(source="dflash2")]))
    assert not C.only_mtp(C.analyze_windows([row(), row(source="dflash2")]))
    assert C.only_mtp(C.analyze_windows([row(), row(source="lookup")]))            # the engine's n-gram lookup windows are allowed
    assert not C.only_mtp(C.analyze_windows([row(), row(source="forced_oracle")]))


def test_corruption_evidence_requires_cut_windows_that_commit_only_verified_tokens():
    good = C.analyze_windows([row(corrupted=True, accepted=1), row()])
    assert good["corrupted_windows"] == 1 and good["corrupted_cut"] == 1 and good["corrupted_commit_matches_target_rows"] == 1
    # a corrupted window that was not cut (the corruption never took effect) is visible
    uncut = C.analyze_windows([row(corrupted=True, accepted=3)])
    assert uncut["corrupted_windows"] == 1 and uncut["corrupted_cut"] == 0
    # a window committing a token the verifier did not produce is visible
    bad = row(corrupted=True, accepted=1)
    bad["committed"] = [100, 999]
    assert C.analyze_windows([bad])["corrupted_commit_matches_target_rows"] == 0
    assert not C.analyze_windows([bad])["all_windows_commit_prefix_of_target_rows"]
