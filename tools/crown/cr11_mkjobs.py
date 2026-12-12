#!/usr/bin/env python3
"""CR11 job generator.
  cr11_mkjobs.py env  [--out FILE]      write cr11.env for job_cr11_t0.sh (engine rc-k8v5, rc control, tests, packs, sha256s)
  cr11_mkjobs.py corpus [--run r1]       write the four matched 185-task corpus jobs with tools/overclock/mkjob.py, then add a pack sha256 gate to each:
        crown-D  R0M-KV pack, nvfp4      crown-A  new pack, --kv int8      crown-B  new pack, --kv k8v5      crown-C  new pack, nvfp4 (default)
All use --spec 8 --drafter dflash2 and the harness defaults (--max-context 149504 --max-running 6, greedy, FP32 indexer, --passes 6:full)."""
import argparse, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
MKJOB = HERE.parent / "overclock" / "mkjob.py"
JOBS = HERE.parent / "overclock" / "jobs"
ENGINE = "/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2"
ENGINE_SHA = "7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4"
TESTS = "/nix/store/anlfaw0f1sad488nix59r0v12bl0205l-basalt-qwen4-crown-rc-k8v5-tests-0.7.2"
RC = "/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2"
RC_SHA = "11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc"
PACK = "/var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt"
PACK_SHA = "28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a"
R0MKV = "/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
R0MKV_SHA = "713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c"

ARMS = {  # tag -> (pack, pack sha256, extra)
    "crown-D": (R0MKV, R0MKV_SHA, ""),
    "crown-A": (PACK, PACK_SHA, "--kv int8"),
    "crown-B": (PACK, PACK_SHA, "--kv k8v5"),
    "crown-C": (PACK, PACK_SHA, ""),
}


def env_text():
    return "".join(f"{k}={v}\n" for k, v in (
        ("CR11_ENGINE", ENGINE), ("CR11_ENGINE_SHA256", ENGINE_SHA), ("CR11_TESTS", TESTS), ("CR11_RC", RC), ("CR11_RC_SHA256", RC_SHA),
        ("CR11_PACK", PACK), ("CR11_PACK_SHA256", PACK_SHA), ("CR11_R0MKV", R0MKV), ("CR11_R0MKV_SHA256", R0MKV_SHA)))


def corpus_job(tag, run, jobs_dir=JOBS):
    pack, sha, extra = ARMS[tag]
    cmd = [sys.executable, str(MKJOB), "--tag", tag, "--engine", ENGINE, "--binsha", ENGINE_SHA, "--pack", pack, "--spec", "8", "--drafter", "dflash2", "--run", run]
    if extra: cmd += ["--extra", extra]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    p = jobs_dir / f"job_{tag}_{run}.sh"; t = p.read_text()
    gate = 'echo "engine hash differs" >&2; exit 2; }\n'
    assert t.count(gate) == 1
    t = t.replace(gate, gate + f'[ "$(sha256sum {pack} | cut -d" " -f1)" = {sha} ] || {{ echo "pack hash differs" >&2; exit 2; }}\n')
    p.write_text(t); return p


def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("env"); e.add_argument("--out", default=str(HERE / "jobs" / "cr11.env"))
    c = sub.add_parser("corpus"); c.add_argument("--run", default="r1")
    a = ap.parse_args(argv)
    if a.cmd == "env": pathlib.Path(a.out).write_text(env_text()); print(a.out)
    else:
        for tag in ARMS: print(corpus_job(tag, a.run))


if __name__ == "__main__":
    main()
