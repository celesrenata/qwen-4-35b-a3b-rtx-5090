#!/usr/bin/env python3
"""Host freeze and validate with reuse of verified immutable identities (PHOENIX closeout B, task 3). Runs tools/wildfire/campaign.py `freeze` or `validate` unchanged, in one process,
with the executor's file hash (`foxfire_quantize.executor._sha256_file`) replaced by a verified-reuse hash. `campaign.py`, `executor.py` and every plan stay byte-identical, and the digests
are the digests a full hash returns, so `plan_sha256` is unchanged (tests/quantize/test_hash_reuse.py compares them).
    cached_freeze.py freeze|validate [campaign.py arguments]      (exec-plan and run are refused: the in-window freeze at execution keeps the full hash)
Why: the profile of a freeze (docs/infra/CLOSEOUT_B.md) hashes the same 44 GB pack once per plan (`inputs: ${FOXFIRE_PACK}`), once per plan again at `validate`, the engine tree once per plan,
and the same engine/nsys/python executable once per command. A file's sha256 is reused only while ALL hold: same real path; same (device, inode, size, mtime_ns, ctime_ns) (ctime cannot be set
from user space, so a rewrite with a restored mtime still invalidates); the same digest of three 1 MiB samples (head, middle, tail); and the entry was FULLY hashed no more than
FOXFIRE_HASH_MAX_AGE_S ago (default 21600 s: the periodic full re-verify). FOXFIRE_HASH_VERIFY=full ignores the cache. Within a process the memo is always on. Across processes it exists only when
FOXFIRE_HASH_CACHE names a file owned by the current user and not group/world writable (mode 0600, atomic replace; anything else is ignored). Nothing is written when it is unset.
Prints a one-line reuse summary on stderr."""
from __future__ import annotations
import atexit, hashlib, json, os, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
CACHE_ENV, MAX_AGE_ENV, VERIFY_ENV = "FOXFIRE_HASH_CACHE", "FOXFIRE_HASH_MAX_AGE_S", "FOXFIRE_HASH_VERIFY"
DEFAULT_MAX_AGE_S = 6 * 3600
PROBE = 1 << 20
MEMO: dict = {}
LOADED: set = set()
DIRTY = [False]
STATS = {"hashed_files": 0, "hashed_bytes": 0, "reused_files": 0, "reused_bytes": 0, "seconds_hashing": 0.0}
def full_sha256(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    return h.hexdigest()
def probe(p: str, size: int) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for off in (0, max(0, size // 2 - PROBE // 2), max(0, size - PROBE)):
            f.seek(off)
            h.update(f.read(PROBE))
    return h.hexdigest()
def cache_file() -> pathlib.Path | None:
    v = os.environ.get(CACHE_ENV)
    if not v:
        return None
    p = pathlib.Path(v)
    try:
        st = p.stat()
    except OSError:
        return p if p.parent.is_dir() else None
    return p if st.st_uid == os.geteuid() and not st.st_mode & 0o022 else None
def load_disk() -> None:
    cf = cache_file()
    if cf is None or str(cf) in LOADED:
        return
    LOADED.add(str(cf))
    try:
        for k, v in json.loads(cf.read_text()).get("files", {}).items():
            MEMO.setdefault(k, v)
    except (OSError, ValueError, AttributeError):
        pass
def save_disk() -> None:
    if not DIRTY[0]:
        return
    DIRTY[0] = False
    cf = cache_file()
    if cf is None:
        return
    try:
        cur = json.loads(cf.read_text()).get("files", {}) if cf.exists() else {}
    except (OSError, ValueError, AttributeError):
        cur = {}
    cur.update(MEMO)
    tmp = cf.with_name(cf.name + f".{os.getpid()}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"schema": "foxfire-hash-cache-v1", "files": cur}, f)
        os.replace(tmp, cf)
    except OSError:
        pass
atexit.register(save_disk)
def verified_sha256(p) -> str:
    real = os.path.realpath(p)
    st = os.stat(real)
    t0 = time.monotonic()
    if os.environ.get(VERIFY_ENV) == "full":
        return full_sha256(real)
    load_disk()
    key = [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
    try:
        max_age = float(os.environ.get(MAX_AGE_ENV, DEFAULT_MAX_AGE_S))
    except ValueError:
        max_age = DEFAULT_MAX_AGE_S
    pr = probe(real, st.st_size)
    e = MEMO.get(real)
    if e and e.get("key") == key and e.get("probe") == pr and 0 <= time.time() - e.get("verified_at", 0) <= max_age:
        STATS["reused_files"] += 1
        STATS["reused_bytes"] += st.st_size
        return e["sha256"]
    digest = full_sha256(real)
    st2 = os.stat(real)
    if [st2.st_dev, st2.st_ino, st2.st_size, st2.st_mtime_ns, st2.st_ctime_ns] == key:       # not written while it was hashed
        MEMO[real] = {"key": key, "probe": pr, "sha256": digest, "verified_at": time.time()}
        DIRTY[0] = True
    STATS["hashed_files"] += 1
    STATS["hashed_bytes"] += st.st_size
    STATS["seconds_hashing"] += time.monotonic() - t0
    return digest
def install(xe) -> None:
    xe._sha256_file = verified_sha256
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("freeze", "validate"):
        print("cached_freeze: only `freeze` and `validate` (campaign.py arguments follow); the freeze at execution keeps the full hash", file=sys.stderr)
        return 2
    import campaign
    install(campaign.xe)
    t0 = time.monotonic()
    rc = campaign.main(argv)
    print(f"cached_freeze: {argv[0]} rc={rc} wall={time.monotonic() - t0:.1f}s hashed {STATS['hashed_files']} files {STATS['hashed_bytes'] / 2**30:.2f} GiB, reused {STATS['reused_files']} files "
          f"{STATS['reused_bytes'] / 2**30:.2f} GiB", file=sys.stderr)
    return rc
if __name__ == "__main__":
    sys.exit(main())
