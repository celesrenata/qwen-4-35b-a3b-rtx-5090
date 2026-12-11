"""CROWN CR-03: the one arm table the screening tools share (cr03_mkjobs.py writes the jobs, cr03_ctxanalyze.py and cr03_selmatch.py grade them).
An arm is an engine flag set; its evidence is the server's own startup line, which prints each engine flag as `name` (a switch) or `name=value`
(serve/config.py engine_item): `--indexer-fp8` -> `indexer-fp8`, `--indexer-repr e4m3g4` -> `indexer-repr=e4m3g4`,
`--indexer-fp32-layers 1,2,3` -> `indexer-fp32-layers=1,2,3`.  The default arm prints none of them."""
import re
# name -> (flag words, B per pooled row at idx_dim 128, FP32 scales per row); the byte counts are qsa_key_format.hpp's qsa_key_row_bytes
ROW_BYTES = {"fp32": 512, "e4m3": 128, "e4m3r": 132, "e4m3g2": 136, "e4m3g4": 144, "e4m3g8": 160, "i8r": 132, "i8g4": 144, "f16": 256, "bf16": 256}
LAYERS = 10   # QSA layers of the model
CELLS_PER_ROW = 4
OVERHEAD = 10   # B per cell of the other per-cell indexer state (data_gpu_model.json: 1290 = 10 * 512 / 4 + 10)
def bytes_per_cell(name):
    """the CR-03 report's formula: B/cell = layers * row_bytes / 4 + 10 (selective FP32 layers are priced by arm_bytes_per_cell)"""
    return LAYERS * ROW_BYTES[name] // CELLS_PER_ROW + OVERHEAD
def arm_bytes_per_cell(name, fp32_layers=()):
    if name == "selective":
        n32 = len(fp32_layers)
        return ((LAYERS - n32) * ROW_BYTES["e4m3"] + n32 * ROW_BYTES["fp32"]) // CELLS_PER_ROW + OVERHEAD
    return bytes_per_cell(name)
def flag_words(name, fp32_layers=None):
    if name == "fp32":
        return []
    if name == "e4m3":
        return ["--indexer-fp8"]   # the legacy control: the flag that ran in LV-05's FP8 arm
    if name == "selective":
        return ["--indexer-repr", "e4m3", "--indexer-fp32-layers", ",".join(str(x) for x in fp32_layers)]
    return ["--indexer-repr", name]
def flags(name, fp32_layers=None):
    return " ".join(flag_words(name, fp32_layers))
def expected_tokens(name, fp32_layers=None):
    """the indexer tokens the arm's own startup line must show, and no others"""
    if name == "fp32":
        return set()
    if name == "e4m3":
        return {"indexer-fp8"}
    if name == "selective":
        return {"indexer-repr=e4m3", "indexer-fp32-layers=" + ",".join(str(x) for x in fp32_layers)}
    return {"indexer-repr=" + name}
TOKEN = re.compile(r"(?<![\w-])indexer-(?:fp8|repr=[\w]+|fp32-layers=[\d,]+)(?![\w-])")
def banner_tokens(lines):
    """the indexer tokens of the server's startup lines ([server] ... ctx=...)"""
    out = set()
    for l in lines:
        if l.startswith("[server]") and " ctx=" in l:
            out |= set(TOKEN.findall(l))
    return out
def cmd_tokens(cmd):
    """the same tokens from a recorded server command line"""
    out = set()
    for i, w in enumerate(cmd):
        if w == "--indexer-fp8":
            out.add("indexer-fp8")
        elif w == "--indexer-repr" and i + 1 < len(cmd):
            out.add("indexer-repr=" + cmd[i + 1])
        elif w == "--indexer-fp32-layers" and i + 1 < len(cmd):
            out.add("indexer-fp32-layers=" + cmd[i + 1])
    return out
