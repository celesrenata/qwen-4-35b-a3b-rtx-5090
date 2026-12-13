"""The engine's own CR-08 lines, parsed (one place; prefix_bench.py reads them, test_prefix_log.py pins them to the C++ format strings).

  request end   basalt serve: prompt N tokens = R reused + X[ of F] read in T ms (S tok/s), G generated in D ms (V tok/s), ...
  respell       basalt serve: prompt kept the ids of <source> from token K on: the same bytes in other pieces (+D tokens; H held ids, P of them past the first difference)
  share         basalt serve: host K/V share: slot T reuses N positions of slot S's checkpoint: l of L layers shared, C chunk mappings without a copy, M MiB of boundary copied, ...
  pool          basalt serve: host K/V: slot B backs|gives back ... pool X of Y MiB committed ...
  ledger        basalt serve: KV ledger: ... host X MiB committed|pinned ..."""
import re

DONE = re.compile(r"basalt serve: prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read in ([\d.]+) ms \(([\d.]+) tok/s\), (\d+) generated in ([\d.]+) ms \(([\d.]+) tok/s\)")
SHARE = re.compile(r"host K/V share: slot (\d+) reuses (\d+) positions of slot (\d+)'s checkpoint: (\d+) of (\d+) layers shared, (\d+) chunk mappings without a copy, ([\d.]+) MiB of boundary copied")
RESPELL = re.compile(r"prompt kept the ids of ([^\n]*?) from token (\d+) on: the same bytes in other pieces \(([+-]\d+) tokens; (\d+) held ids, (\d+) of them past the first difference\)")
LEDGER_BOOT = re.compile(r"KV ledger: [^\n]*?host ([\d.]+) MiB committed")
POOL_LAST = re.compile(r"host K/V: slot \d+ (?:backs|gives back)[^\n]*?pool ([\d.]+) of [\d.]+ MiB committed")


def done_lines(log):
    return [dict(prompt=int(m[0]), reused=int(m[1]), read=int(m[2]), of=int(m[3] or m[2]), prefill_ms=float(m[4]), prefill_tok_s=float(m[5]),
                 generated=int(m[6]), decode_ms=float(m[7]), decode_tok_s=float(m[8])) for m in DONE.findall(log)]


def share_lines(log):
    return [dict(slot=int(m[0]), positions=int(m[1]), source=int(m[2]), layers_shared=int(m[3]), layers=int(m[4]), chunks=int(m[5]), boundary_mib=float(m[6]))
            for m in SHARE.findall(log)]


def respell_lines(log):
    return [dict(source=m[0], at=int(m[1]), delta=int(m[2]), held=int(m[3]), past_first_difference=int(m[4])) for m in RESPELL.findall(log)]


def ledger_boot_mib(log):
    m = LEDGER_BOOT.search(log)
    return float(m.group(1)) if m else None


def pool_last_mib(log):
    v = POOL_LAST.findall(log)
    return float(v[-1]) if v else None
