# Third-party source provenance

`third_party/` is git-ignored. It holds independent clones, not vendored copies, so no third-party source is
redistributed by this repository.

| Path | Origin | HEAD | License | Notes |
|---|---|---|---|---|
| third_party/basalt | https://github.com/jesdga95/basalt.git (blobless clone) | 53aa09a656f1d754ac9bdcc9ed01a174c100c1ac | MIT (c) 2026 Jesus Gulfo | Pristine reference tree. |
| third_party/basalt-patched | same | same | MIT | Working tree carries uncommitted edits to tools/convert/{checkpoint,model_sections,test_convert}.py. The series in patches/basalt/ is the authoritative record; the working tree is a scratch copy. |

`tools/convert/qwen-community-license-1.0.txt` inside the Basalt tree is the Qwen community license for Qwen4 weights
and applies to model artifacts, not to the converter code. Do not redistribute converted checkpoints without reviewing it.

Model weights under `work/` are not part of this repository (git-ignored) and keep their upstream licenses.

## Skipped test
`tests/quantize/test_leak_check.py::test_real_calibration_set_has_no_held_out_samples` is skipped by design unless
`FOXFIRE_CALIBRATION_JSONL` and `FOXFIRE_HELDOUT_HASHES` are set. It is a real-data guard with no data to run against
until the calibration corpus is built (Phase II section 6). It is not a defect.

## Property tests
Before Phase II, exactly one Hypothesis test existed (`test_pack_select.py`, guarded by a try-import). Hypothesis was
absent from the venv, so that guard was silently disabled. Hypothesis is now installed in `.venv` and listed in
`requirements-dev.txt`.
