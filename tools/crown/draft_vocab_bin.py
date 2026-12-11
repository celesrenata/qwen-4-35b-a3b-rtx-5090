#!/usr/bin/env python3
"""Convert a data/draft-vocab/*.txt id list to the int32 file `basalt --draft-vocab` takes, applying the engine's
draft_list_check rules (include/basalt/models/qwen4exp/decode/dflash2_vocab.hpp): ids in range, none twice, one or two
ascending runs, at most n_vocab - 1024 ids.  Usage: draft_vocab_bin.py IN.txt OUT.bin [n_vocab=248320]"""
import array, hashlib, sys

def main():
    src, dst = sys.argv[1], sys.argv[2]
    n_vocab = int(sys.argv[3]) if len(sys.argv) > 3 else 248320
    ids = [int(t) for l in open(src) if not l.startswith("#") for t in l.split()]
    if not ids or len(ids) > n_vocab - 1024: sys.exit("bad count %d" % len(ids))
    if len(set(ids)) != len(ids): sys.exit("duplicate id")
    if min(ids) < 0 or max(ids) >= n_vocab: sys.exit("id outside the vocabulary")
    if sum(1 for a, b in zip(ids, ids[1:]) if b < a) > 1: sys.exit("more than two ascending runs")
    a = array.array("i", ids)
    if a.itemsize != 4: sys.exit("int is not 32 bits")
    if sys.byteorder != "little": a.byteswap()
    data = a.tobytes()
    open(dst, "wb").write(data)
    print("%d ids, %d bytes, sha256 %s" % (len(ids), len(data), hashlib.sha256(data).hexdigest()))

main()
