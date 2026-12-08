"""Pure-stdlib statistics for the R0M-KV fidelity gate (no GPU, no engine imports).

TSV row format (teacher-forced scoring): pos, tok, -logprob(tok), <ignored>, then id:logprob top-256 pairs.
"""
import math, random, pathlib

def read_rows(path):
    r = {}
    for l in pathlib.Path(path).read_text().splitlines():
        p = l.split("\t")
        if len(p) < 4:
            continue
        top = {int(a): float(b) for a, b in (f.split(":") for f in p[4:] if ":" in f)}
        r[int(p[0])] = (int(p[1]), -float(p[2]), top)
    return r

def position_metrics(ra, rb):
    """ra/rb: (tok, nll, top256 dict). Returns dict for one position."""
    _, na, al = ra
    _, nb, bl = rb
    ks = set(al) & set(bl)
    pa = {k: math.exp(al[k]) for k in ks}
    pb = {k: math.exp(bl[k]) for k in ks}
    za, zb = sum(pa.values()), sum(pb.values())
    kld = sum((pa[k] / za) * math.log((pa[k] / za) / (pb[k] / zb)) for k in ks if pa[k] > 0 and pb[k] > 0)
    srt = sorted(al.values(), reverse=True)
    margin = srt[0] - srt[1] if len(srt) > 1 else float("inf")
    ta, tb = max(al, key=al.get), max(bl, key=bl.get)
    return dict(kld=kld, dnll=nb - na, mass=min(za, zb), margin=margin, flip=ta != tb,
                ref_top1=ta, new_top1=tb, tok=ra[0], nll_ref=na, nll_new=nb)

def truncate_top(row, k=256):
    tok, nll, top = row
    keep = sorted(top, key=top.get, reverse=True)[:k]
    return (tok, nll, {i: top[i] for i in keep})

def paired_rows(a, b):
    return [(p, position_metrics(a[p], b[p])) for p in sorted(set(a) & set(b))]

def cluster_bootstrap(clusters, stat_key, n_boot=10000, seed=1234, alpha=0.05):
    """clusters: {name: [value,...]}. Resamples clusters with replacement; returns (mean, lo, hi)."""
    names = sorted(clusters)
    sums = [sum(clusters[n]) for n in names]
    cnts = [len(clusters[n]) for n in names]
    tot_n = sum(cnts)
    mean = sum(sums) / tot_n
    rng = random.Random(seed)
    k = len(names)
    stats = []
    for _ in range(n_boot):
        s = c = 0
        for _ in range(k):
            i = rng.randrange(k)
            s += sums[i]; c += cnts[i]
        stats.append(s / c if c else 0.0)
    stats.sort()
    lo = stats[int(alpha / 2 * n_boot)]
    hi = stats[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return mean, lo, hi

def verdict_upper(ci, threshold):
    """Metric must be <= threshold (gate section 3). PASS: whole CI passes. FAIL: point estimate fails
    or whole CI fails. PROVISIONAL: point passes but the CI contains the threshold."""
    mean, lo, hi = ci
    if hi <= threshold: return "PASS"
    if mean > threshold or lo > threshold: return "FAIL"
    return "PROVISIONAL"

def margin_buckets(rows, edges=(0.25, 0.5, 1.0, 2.0)):
    """rows: iterable of position metric dicts. Returns {bucket_label: (n, flips)}."""
    labels = []
    lo = 0.0
    for e in edges:
        labels.append((lo, e, f"[{lo},{e})")); lo = e
    labels.append((lo, float("inf"), f"[{lo},inf)"))
    out = {l: [0, 0] for _, _, l in labels}
    for r in rows:
        for a, b, l in labels:
            if a <= r["margin"] < b:
                out[l][0] += 1; out[l][1] += int(r["flip"]); break
    return {k: tuple(v) for k, v in out.items()}

def high_confidence_flips(labeled, min_margin=1.0):
    return [(k, r) for k, r in labeled if r["flip"] and r["margin"] >= min_margin]

def extreme_dnll(labeled, top=20, abs_thr=3.0):
    srt = sorted(labeled, key=lambda x: -abs(x[1]["dnll"]))
    return dict(top=srt[:top], beyond=[x for x in srt if abs(x[1]["dnll"]) >= abs_thr])

def mass_summary(masses):
    s = sorted(masses)
    return dict(mean=sum(s) / len(s), p5=s[int(0.05 * (len(s) - 1))])

def mcnemar_exact(b, c):
    """b = ref pass/new fail, c = ref fail/new pass. Two-sided exact binomial p."""
    n = b + c
    if n == 0: return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n * 2
    return min(1.0, p)

def wilson(k, n, z=1.959964):
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def newcombe_paired(a, b, c, d, z=1.959964):
    """Paired difference p_new - p_ref (Newcombe method 10). a=both pass, b=ref only, c=new only, d=both fail."""
    n = a + b + c + d
    p1, p2 = (a + b) / n, (a + c) / n  # ref, new
    l1, u1 = wilson(a + b, n, z); l2, u2 = wilson(a + c, n, z)
    den = math.sqrt((a + b) * (c + d) * (a + c) * (b + d))
    phi = 0.0 if den == 0 else (a * d - b * c) / den
    phi = max(-1.0, min(1.0, phi))
    diff = p2 - p1
    lo = diff - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2 - 2 * phi * (p2 - l2) * (u1 - p1))
    hi = diff + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2 - 2 * phi * (u2 - p2) * (p1 - l1))
    return diff, lo, hi
