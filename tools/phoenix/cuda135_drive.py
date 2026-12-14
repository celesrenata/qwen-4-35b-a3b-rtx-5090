#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5 comparison driver: breakout_drive.py (unchanged) with one addition for the large-chunk cells. Before the engine starts, the `--prefill` value of the engine command
(after `--`) is replaced with the chunk CX-chunk chose at window time from BREAKOUT's own prefill result (a JSON file `{"chunk": "4096", ...}`); when the file is missing or malformed
the cell's own default (--chunk-default) stays and the choice is recorded as such. Every run of a cell, and both toolchains, read the same file, so the chunk is matched.
  cuda135_drive.py generate --chunk-file F --chunk-default N <breakout_drive generate options> -- ENGINE COMMAND
The chosen value and its source are written to <out>/chunk-used.json (the validator records it)."""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import breakout_drive as bd  # noqa: E402
CHOICES = ("1024", "2048", "4096", "8192", "16384")
def take(argv: list[str], flag: str) -> tuple[list[str], str | None]:
    if flag not in argv:
        return argv, None
    i = argv.index(flag)
    v = argv[i + 1]
    return argv[:i] + argv[i + 2:], v
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    sep = argv.index("--") if "--" in argv else len(argv)
    head, tail = argv[:sep], argv[sep:]
    head, chunk_file = take(head, "--chunk-file")
    head, default = take(head, "--chunk-default")
    out = None
    if "--out" in head:
        out = pathlib.Path(head[head.index("--out") + 1])
    if chunk_file is not None and "--prefill" in tail:
        chosen, source = default, "cell default (chunk file missing or unusable)"
        try:
            d = json.loads(pathlib.Path(chunk_file).read_text())
            if str(d.get("chunk")) in CHOICES:
                chosen, source = str(d["chunk"]), f"{chunk_file} ({d.get('source', '?')})"
        except (OSError, ValueError, AttributeError):
            pass
        i = tail.index("--prefill")
        tail[i + 1] = chosen
        if out is not None:
            out.mkdir(parents=True, exist_ok=True)
            (out / "chunk-used.json").write_text(json.dumps({"chunk": chosen, "source": source, "default": default}, sort_keys=True) + "\n")
    return bd.main(head + tail)
if __name__ == "__main__":
    sys.exit(main())
