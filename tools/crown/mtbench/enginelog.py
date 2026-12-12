"""The engine's own request, reuse and memory lines, parsed in one place.

Patterns copied from the crown-mem track's prefix_log.py (esnixi: /var/lib/foxfire/crown/mem/jobs/prefix_log.py), which pins them to the
C++ format strings. The same `prompt N tokens = R reused + X read` format string is in the c072w and crown-mem binaries, so one parser
serves both engines. Copied rather than imported: that file belongs to another track and is not in this repository.
  request end   basalt serve: prompt N tokens = R reused + X[ of F] read in T ms (S tok/s), G generated in D ms (V tok/s), ...
  respell       basalt serve: prompt kept the ids of <source> from token K on: the same bytes in other pieces (+D tokens; H held ids, P of them past the first difference)
  share         basalt serve: host K/V share: slot T reuses N positions of slot S's checkpoint: l of L layers shared, C chunk mappings without a copy, M MiB of boundary copied, ...
  pool          basalt serve: host K/V: slot B backs|gives back ... pool X of Y MiB committed ...
  ledger        basalt serve: KV ledger: ... host X MiB committed|pinned ...
"""
import re

DONE = re.compile(r"basalt serve: prompt (\d+) tokens = (\d+) reused \+ (\d+)(?: of (\d+))? read in ([\d.]+) ms \(([\d.]+) tok/s\), (\d+) generated in ([\d.]+) ms \(([\d.]+) tok/s\)")
SHARE = re.compile(r"host K/V share: slot (\d+) reuses (\d+) positions of slot (\d+)'s checkpoint: (\d+) of (\d+) layers shared, (\d+) chunk mappings without a copy, ([\d.]+) MiB of boundary copied")
RESPELL = re.compile(r"prompt kept the ids of ([^\n]*?) from token (\d+) on: the same bytes in other pieces \(([+-]\d+) tokens; (\d+) held ids, (\d+) of them past the first difference\)")
LEDGER = re.compile(r"KV ledger: [^\n]*?host ([\d.]+) MiB (?:committed|pinned)")
POOL = re.compile(r"host K/V: slot \d+ (?:backs|gives back)[^\n]*?pool ([\d.]+) of ([\d.]+) MiB committed")
CRASH = re.compile(r"Segmentation fault|core dumped|SIGSEGV|SIGABRT|illegal memory access|CUDA error|terminate called")
ERRLINE = re.compile(r"^ERR |basalt serve: error|failed to|cannot back", re.M)


def done_lines(log):
    """one dict per request-end line, in log order; `of` is the prompt's full length when the line says `X of F read` (else X)"""
    return [dict(prompt=int(m[0]), reused=int(m[1]), read=int(m[2]), of=int(m[3] or m[2]), prefill_ms=float(m[4]), prefill_tok_s=float(m[5]),
                 generated=int(m[6]), decode_ms=float(m[7]), decode_tok_s=float(m[8])) for m in DONE.findall(log)]


def share_lines(log):
    return [dict(slot=int(m[0]), positions=int(m[1]), source=int(m[2]), layers_shared=int(m[3]), layers=int(m[4]), chunks=int(m[5]), boundary_mib=float(m[6]))
            for m in SHARE.findall(log)]


def respell_lines(log):
    return [dict(source=m[0], at=int(m[1]), delta=int(m[2]), held=int(m[3]), past_first_difference=int(m[4])) for m in RESPELL.findall(log)]


def ledger_host_mib(log):
    """the last `KV ledger ... host X MiB committed|pinned` value, or None"""
    v = LEDGER.findall(log)
    return float(v[-1]) if v else None


def pool_last_mib(log):
    """the last `pool X of Y MiB committed` pair (X, Y), or None"""
    v = POOL.findall(log)
    return (float(v[-1][0]), float(v[-1][1])) if v else None


def crashed(log):
    return bool(CRASH.search(log))


def err_lines(log, limit=8):
    return [l[:200] for l in log.splitlines() if ERRLINE.search(l)][:limit]
