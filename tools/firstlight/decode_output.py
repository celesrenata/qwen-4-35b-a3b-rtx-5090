#!/usr/bin/env python3
"""Decode the generated token ids of a FIRST LIGHT run to text (CPU only, after the run).

`basalt` has no tokenizer in generate mode, so the run records ids; this reads each `<step>.stdout` of a run directory, takes the
`output  :` ids, decodes them with the PACK's tokenizer (Basalt `tools/tokenizer.py`), and writes `decoded.json` beside the logs
(or to --out) with the prompt text, the output text, the EOS position and how the run ended.

    decode_output.py RUN_DIR --pack PACK.basalt [--out FILE]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import validate  # noqa: E402


def load_decoder(pack: pathlib.Path):
    sys.path.insert(0, str(ROOT / "third_party" / "basalt" / "tools"))
    from model_file import ModelFile
    from tokenizer import Tokenizer
    meta = json.loads(ModelFile(str(pack)).read("meta"))
    tok = Tokenizer.from_metadata(meta["gguf_kv"])
    return tok.decode


def decode_run(run_dir: pathlib.Path, decode) -> dict:
    out = {}
    for f in sorted(run_dir.glob("*.stdout")):
        parsed = validate.parse_generate_stdout(f.read_text(errors="replace"))
        if parsed["output"] is None:
            out[f.stem] = {"error": "no `output  :` line (the run did not finish)"}
            continue
        max_new = validate.FL01_MAX_NEW.get(f.stem, len(parsed["output"]))
        rep = validate._eos_report(parsed["output"], max_new)
        out[f.stem] = {"prompt_ids": parsed["prompt"], "prompt_text": decode(parsed["prompt"]) if parsed["prompt"] else None,
                       "output_ids": parsed["output"], "output_text": decode(parsed["output"]), **rep}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--pack", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = decode_run(pathlib.Path(a.run_dir), load_decoder(pathlib.Path(a.pack)))
    text = json.dumps(res, indent=1, ensure_ascii=False) + "\n"
    pathlib.Path(a.out or pathlib.Path(a.run_dir) / "decoded.json").write_text(text)
    for step, r in res.items():
        print(step, r.get("ended_by", r.get("error")), repr((r.get("output_text") or "")[:100]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
