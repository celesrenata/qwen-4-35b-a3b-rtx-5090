"""Routing generator for the expert benchmark: M routed rows x top-k distinct experts per row from per-expert probabilities.
Sources (each case records which one and whether it is measured or an assumption):
  uniform       every expert equally likely (the control; also what 'total rows / experts' implicitly assumes)
  zipf          p(e) proportional to (rank + 1)^-s over a seeded random permutation of the experts: an ASSUMED skew, not data
  profile_rank  the same Zipf law over the within-layer order of the engine's expert profile file. The file stores only a RANKING (header, ranked (layer, expert)
                pairs, a rank table), never a frequency. results/firstlight/expert-profile-qwen4exp-40x256.prof ranks every layer's experts in index order
                (rank = expert * 40 + layer), so it carries no routing information: `profile_info()['identity_order']` is True and the case is labelled as such
  occupancy_log empirical: per-expert counts parsed from patch 0007's `route occupancy counts` lines (BASALT_QWEN4_ROUTE_OCC=2). The only MEASURED source;
                it exists only after an engine run (docs/TENSORFIRE_E2E_PLAN.md)
Rows are sampled without replacement per row (Gumbel top-k, i.e. Plackett-Luce), so a token never repeats an expert."""
import re
import struct
import numpy as np
MS = (1, 2, 4, 8, 16, 32, 64)
ROUTING_MAGIC = "BASALT-E2E-ROUTING 1"
def read_profile(path):
    """Engine expert profile (src/core/expert_cache.cpp): u32 {version, n_layers, n_expert, want, n_ranked}, n_ranked x (u16 layer, u16 expert), i32 rank table [n_layers * n_expert]."""
    b = open(path, "rb").read()
    if len(b) < 20:
        raise ValueError("profile shorter than its header")
    version, nl, ne, want, nr = struct.unpack_from("<5I", b, 0)
    need = 20 + nr * 4 + nl * ne * 4
    if nr > want or len(b) != need:
        raise ValueError(f"profile is {len(b)} bytes, header implies {need} (ranked {nr}, want {want})")
    pairs = np.frombuffer(b, "<u2", 2 * nr, 20).reshape(nr, 2).astype(np.int64)
    table = np.frombuffer(b, "<i4", nl * ne, 20 + nr * 4).reshape(nl, ne).astype(np.int64)
    return {"version": version, "n_layers": nl, "n_expert": ne, "want": want, "ranked": pairs, "rank_table": table}
def profile_info(prof):
    """What the profile can say: whether the ranking is the plain expert-major index order (then it carries no routing frequency)."""
    nl, ne, pairs = prof["n_layers"], prof["n_expert"], prof["ranked"]
    idx = np.arange(len(pairs))
    identity = bool(len(pairs) == nl * ne and (pairs[:, 0] == idx % nl).all() and (pairs[:, 1] == idx // nl).all())
    return {"n_layers": nl, "n_expert": ne, "n_ranked": int(len(pairs)), "identity_order": identity,
            "carries_frequency": False, "informative": not identity}
def probs_uniform(E):
    return np.full(E, 1.0 / E)
def _zipf(E, s):
    w = (np.arange(E) + 1.0) ** -float(s)
    return w / w.sum()
def probs_zipf(E, s, seed):
    perm = np.random.default_rng(seed).permutation(E)
    p = np.empty(E)
    p[perm] = _zipf(E, s)
    return p
def probs_profile_rank(prof, layer, s):
    """Zipf weight from the layer's within-layer rank (rank table of the profile)."""
    r = prof["rank_table"][layer]
    order = np.argsort(np.argsort(r, kind="stable"), kind="stable")   # 0 = the best-ranked expert of this layer
    return _zipf(len(r), s)[order]
def parse_occupancy_log(text):
    """patch 0007 lines `route occupancy counts: layer L p0 P c0,c1,...` -> list of (layer, p0, counts)."""
    out = []
    for m in re.finditer(r"route occupancy counts: layer (\d+) p0 (\d+) ([0-9,]+)", text):
        out.append((int(m.group(1)), int(m.group(2)), np.array([int(v) for v in m.group(3).split(",")], np.int64)))
    return out
def probs_from_counts(counts):
    c = np.asarray(counts, np.float64)
    if c.sum() <= 0:
        raise ValueError("no routed rows in the counts")
    return c / c.sum()
def sample_rows(p, M, K, rng):
    """M x K expert ids, K distinct per row, by Gumbel top-k over log p (zero-probability experts are never chosen while K are available)."""
    p = np.asarray(p, np.float64)
    if (p > 0).sum() < K:
        raise ValueError(f"fewer than {K} experts have probability > 0")
    with np.errstate(divide="ignore"):
        logp = np.log(p)
    key = logp[None, :] + rng.gumbel(size=(M, len(p)))
    return np.argsort(-key, axis=1, kind="stable")[:, :K].astype(np.int32)
BINS = ((0, 0), (1, 1), (2, 2), (3, 4), (5, 8), (9, 16), (17, 32), (33, 64), (65, 128), (129, None))   # the bins patch 0007 prints
def occupancy(ids, E):
    """Rows per expert for routed ids [M, K]: counts, experts hit, max, and the 0007 histogram (experts per bin)."""
    cnt = np.bincount(np.asarray(ids).ravel(), minlength=E)
    hist = [int(((cnt >= lo) & (True if hi is None else cnt <= hi)).sum()) for lo, hi in BINS]
    return {"rows": int(cnt.sum()), "experts_hit": int((cnt > 0).sum()), "max_rows": int(cnt.max()), "hist": hist, "counts": cnt}
def case_label(source, M):
    return f"{source}_M{M}"
def parse_label(label):
    m = re.fullmatch(r"(.+)_M(\d+)", label)
    if not m:
        raise ValueError(f"bad case label {label!r}")
    return m.group(1), int(m.group(2))
def generate_cases(sources, E, K, seed, ms=MS):
    """sources: {name: (probs, evidence)} -> [{label, source, evidence, M, ids [M, K], occupancy}]. One rng per case, seeded from (seed, name, M), so a case never depends on the others."""
    cases = []
    for name, (p, evidence) in sources.items():
        for M in ms:
            rng = np.random.default_rng([seed, M, sum(name.encode())])
            ids = sample_rows(p, M, K, rng)
            occ = occupancy(ids, E)
            cases.append({"label": case_label(name, M), "source": name, "evidence": evidence, "M": M, "ids": ids,
                          "occupancy": {k: v for k, v in occ.items() if k != "counts"}})
    return cases
def write_routing(path, E, K, cases):
    lines = [ROUTING_MAGIC, f"geometry {E} {K}"]
    for c in cases:
        lines.append(f"case {c['label']} {c['M']} " + " ".join(str(int(v)) for v in c["ids"].ravel()))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
def read_routing(path):
    lines = open(path).read().splitlines()
    if not lines or lines[0] != ROUTING_MAGIC:
        raise ValueError("bad routing file header")
    E = K = None
    cases = []
    for ln in lines[1:]:
        p = ln.split()
        if not p:
            continue
        if p[0] == "geometry":
            E, K = int(p[1]), int(p[2])
        elif p[0] == "case":
            M = int(p[2])
            ids = np.array([int(v) for v in p[3:]], np.int32)
            if E is None or ids.size != M * K:
                raise ValueError(f"case {p[1]} has {ids.size} ids, expected {M} x {K}")
            if ids.min() < 0 or ids.max() >= E:
                raise ValueError(f"case {p[1]} has an expert id outside 0..{E - 1}")
            cases.append({"label": p[1], "M": M, "ids": ids.reshape(M, K)})
    return E, K, cases
