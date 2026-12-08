"""Run a GENERATED experiment plan end to end against the stub engine (FOXFIRE FLIGHTCHECK, directive section 1).

What is real: the plan generator (tools/wildfire/gen_wildfire2_*.py through gen_wildfire2_campaign), the campaign controller (tools/wildfire/campaign.py `Controller.run`, which
starts `exec-plan` in its own process group, checks the single-use authorization in a TEMPORARY ledger, runs every step through the quantize executor with the plan's
hermetic environment, then checks the release: process group gone, ports free, no compute app), the commands, their arguments, HOME directories, run roots, evidence paths, and
the analysis tools the plan's steps call.

What is substituted (SUBSTITUTIONS, printed by the certification report): the hardware-dependent components only. Nothing else in a plan is edited.

How each real step resolves HOME and the run root (read from the generated plan, not assumed): the harness step `baseline_harness.py run --step ID ...` runs its command with the
step's own `env` block; HOME is `${FOXFIRE_RUN_ROOT}/home` for CPU steps and for most benchmark steps (shared by every cell of the plan), or `${FOXFIRE_RUN_ROOT}/<cell>/home` where the
generator sets it (Plan C and the B1 cells). The harness writes `<run root>/<plan id>/<cell>.stdout|.stderr|.stdout.gpu.jsonl`, where `<plan id>` is the id of the executed spec."""
from __future__ import annotations
import copy
import hashlib
import json
import os
import pathlib
import shutil
import socket
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field

import yaml

REPO = pathlib.Path(__file__).resolve().parents[3]
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tools"))
import campaign as cp  # noqa: E402
import gen_campaign_f as gfc  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
from foxfire_quantize import ledger  # noqa: E402

SUBSTITUTIONS = [
    {"id": "engine-binaries", "real": "${FOXFIRE_ENGINE_BIN*}: Basalt engine binaries from the Nix store (CUDA)", "stub": "tests/wildfire/flightcheck/stub_engine.py behind a wrapper script per engine key",
     "why": "needs the GPU and the multi-GB pack"},
    {"id": "packs", "real": "${FOXFIRE_PACK}, ${FOXFIRE_PACK_DFLASH2}: 44-45 GB packs", "stub": "small files in the sandbox", "why": "weights are not read by the stub"},
    {"id": "nvidia-smi", "real": "FL_NVIDIA_SMI=/run/current-system/sw/bin/nvidia-smi", "stub": "shims/nvidia_smi.py reading a synthetic GPU state file (engine child holds ~24 GB while alive; a dead pid holds nothing)",
     "why": "no GPU on this host"},
    {"id": "nsys", "real": "${FOXFIRE_NSYS_BIN} (Nsight Systems 2026.1.3)", "stub": "shims/nsys.py: honours --delay/--duration/--kill, writes .nsys-rep and .sqlite after the target exits", "why": "needs the GPU"},
    {"id": "path", "real": "PATH=/run/current-system/sw/bin in every step env", "stub": "<sandbox>/bin:/usr/bin:/bin", "why": "NixOS system profile does not exist on this host"},
    {"id": "port", "real": "loopback port 18190 in every argv and in the manifest ports", "stub": "a free loopback port chosen by bind(0), substituted textually", "why": "isolation from anything else on this host"},
    {"id": "smi-interval", "real": "--smi-interval 0.5 (GPU sample period of the harness)", "stub": "0.05 (ten times faster)", "why": "keeps the CPU run short; the sample-count thresholds are unchanged"},
    {"id": "expected-sha256", "real": "--expected-sha256 <frozen engine binary hash>", "stub": "the hash of the sandbox engine wrapper", "why": "the stub binary cannot have the frozen hash; the check itself is unchanged"},
    {"id": "run-root", "real": "FOXFIRE_RUN_ROOT=/var/lib/foxfire/runs/<id>", "stub": "<sandbox>/runs/w1", "why": "isolated temporary directory"},
    {"id": "stage-dir", "real": "/var/lib/foxfire/stage (host staging directory; holds the Plan C verdict the D1-A precondition reads)", "stub": "<sandbox>/stage, substituted textually in argv", "why": "isolation: the host staging directory is never read or written"},
    {"id": "signal-mask", "real": "processes of the window start from systemd with an empty signal mask", "stub": "the sandbox unblocks SIGINT and SIGTERM in the runner before it starts anything",
     "why": "a runner started in the background of a shell inherits SIGINT blocked; the graceful-stop path would not be the one esnixi runs"},
    {"id": "ledger", "real": "docs/QUANTIZATION_EXECUTION_LEDGER.md of the repository", "stub": "a temporary ledger in the sandbox with a rehearsal authorization", "why": "the real ledger is never written"},
    {"id": "production-stop", "real": "systemctl/sudo/qwen4-window.sh production stop and start", "stub": "shims/prod_guard.py: records the call, does nothing", "why": "production is never touched"},
]
STAGE_DIR = "/var/lib/foxfire/stage"
ENGINE_KEYS = ("UP", "UPGL", "UPW2", "UP135", "UPDF")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _exe(path: pathlib.Path, text: str) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def sha256_file(p) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def listing() -> list[tuple[int, int, int, str]]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,args="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        p = line.split(None, 3)
        if len(p) == 4 and all(x.isdigit() for x in p[:3]):
            rows.append((int(p[0]), int(p[1]), int(p[2]), p[3]))
    return rows


@dataclass
class Sandbox:
    tmp: pathlib.Path
    port: int = field(default_factory=free_port)
    engine_cfg: dict = field(default_factory=dict)       # stub-config.json overrides, for every engine

    def __post_init__(self):
        # esnixi starts the window's processes from systemd with an empty signal mask. A runner launched in the background of a shell can inherit SIGINT blocked, and every child (controller,
        # harness, server) would then ignore the SIGINT of a graceful stop: certification found this as a 60 s SIGTERM escalation of every profiled B1 cell. The sandbox starts from the empty mask.
        import signal
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT, signal.SIGTERM})
        t = self.tmp = self.tmp.resolve()          # the controller resolves its cwd: a symlinked temporary directory would be a different plan
        self.root, self.bin, self.run_root = t / "repo", t / "bin", t / "runs" / "w1"
        self.state, self.calls = t / "gpu-state.json", t / "prod-calls.log"
        self.stage = t / "stage"
        self.stage.mkdir(parents=True, exist_ok=True)
        self.manifest_path, self.ledger_path = t / "manifest.json", t / "repo" / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
        self.run_root.mkdir(parents=True)
        self.calls.write_text("")
        self.state.write_text(json.dumps({"total_mib": 32607, "base_mib": 600, "procs": {}}))
        self.root.mkdir()
        for d in ("tools", "pins", "results"):                          # read-only trees: the repository's own files, so the plan hashes the real inputs
            (self.root / d).symlink_to(REPO / d)
        (self.root / "docs").mkdir()
        py = sys.executable
        shims = HERE / "shims"
        _exe(self.bin / "nvidia-smi", f"#!{py}\nimport sys; sys.path.insert(0, {str(shims)!r}); import nvidia_smi; sys.exit(nvidia_smi.main(sys.argv[1:], {str(self.state)!r}))\n")
        _exe(self.bin / "nsys", f"#!{py}\nimport sys; sys.path.insert(0, {str(shims)!r}); import nsys; sys.exit(nsys.main(sys.argv[1:]))\n")
        for name in ("systemctl", "sudo", "qwen4-window.sh"):
            _exe(self.bin / name, f"#!{py}\nimport sys; sys.path.insert(0, {str(shims)!r}); import prod_guard; sys.exit(prod_guard.main({name!r}, sys.argv[1:], {str(self.calls)!r}))\n")
        self.path = f"{self.bin}:/usr/bin:/bin" + (f":{os.path.dirname(_ps)}" if (_ps := shutil.which("ps")) and os.path.dirname(_ps) not in ("/usr/bin", "/bin") else "")  # NixOS has no ps under /usr/bin or /bin
        self.env: dict[str, str] = {"PATH": self.path, "HOME": str(t / "home"), "FOXFIRE_RUN_ROOT": str(self.run_root), "FOXFIRE_REPO_ROOT": str(self.root), "FOXFIRE_PY": py,
                                    "FL_NVIDIA_SMI": str(self.bin / "nvidia-smi")}
        self.engines: dict[str, pathlib.Path] = {}
        for key in ENGINE_KEYS:
            self._engine(key)
        servepy = t / "serve-python"
        _exe(servepy / "bin" / "python3", f"#!/bin/sh\nexec {py} \"$@\"\n")
        self.env["FOXFIRE_SERVE_PY"] = str(servepy)
        for v in ("FOXFIRE_PACK", "FOXFIRE_PACK_DFLASH2"):
            f = t / "packs" / (v.lower() + ".basalt")
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"stub pack")
            self.env[v] = str(f)
        nsys_root = t / "nsys-root"
        (nsys_root / "bin").mkdir(parents=True)
        (nsys_root / "bin" / "nsys").symlink_to(self.bin / "nsys")
        self.env.update(FOXFIRE_NSYS_BIN=str(nsys_root / "bin" / "nsys"), FOXFIRE_NSYS_ROOT=str(nsys_root))
        enc = t / "checkpoint"
        enc.mkdir()
        (enc / "encoding_qwen4.py").write_text("# stub encoder\n")
        self.env["FOXFIRE_ENCODER_DIR"] = str(enc)
        self.env["FOXFIRE_ENGINE_BIN"], self.env["FOXFIRE_ENGINE_ROOT"], self.env["FOXFIRE_CLOSURE_MANIFEST"] = (self.env["FOXFIRE_ENGINE_BIN_UP"], self.env["FOXFIRE_ENGINE_ROOT_UP"],
                                                                                                                  self.env["FOXFIRE_CLOSURE_MANIFEST_UP"])

    def _engine(self, key: str) -> None:
        eng = self.tmp / "engines" / key
        cfg = {"gpu_state": str(self.state), "call_log": str(self.calls), "tools_dir": str(REPO / "tools" / "wildfire"), **self.engine_cfg}
        (eng).mkdir(parents=True, exist_ok=True)
        (eng / "stub-config.json").write_text(json.dumps(cfg))
        _exe(eng / "bin" / "basalt", f"#!{sys.executable}\n# stub engine {key}\nimport sys; sys.path.insert(0, {str(HERE)!r}); import stub_engine; sys.exit(stub_engine.main(sys.argv))\n")
        cm = self.tmp / "engines" / f"closure-{key}.txt"
        cm.write_text(f"closure of stub {key}\n")
        sfx = gfc.SUFFIX.get(key, "_" + key)
        self.env.update({f"FOXFIRE_ENGINE_BIN{sfx}": str(eng / "bin" / "basalt"), f"FOXFIRE_ENGINE_ROOT{sfx}": str(eng), f"FOXFIRE_CLOSURE_MANIFEST{sfx}": str(cm)})
        self.engines[key] = eng

    def write_engine_config(self, **kw) -> None:
        for eng in self.engines.values():
            p = eng / "stub-config.json"
            d = json.loads(p.read_text())
            d.update(kw)
            p.write_text(json.dumps(d))

    # -- synthetic GPU
    def gpu_pids(self, *_a, **_k) -> list[int]:
        d = json.loads(self.state.read_text())
        out = []
        for k in d["procs"]:
            try:
                os.kill(int(k), 0)
                out.append(int(k))
            except ProcessLookupError:
                pass
        return out

    def gpu_used(self, *_a, **_k) -> float:
        d = json.loads(self.state.read_text())
        return float(d["base_mib"] + sum(v for k, v in d["procs"].items() if int(k) in self.gpu_pids()))

    def prod_calls(self) -> list[str]:
        return [x for x in self.calls.read_text().splitlines() if x.strip()]

    # -- processes of this sandbox (found by their command line: every path of the sandbox is inside the unique temporary directory)
    def processes(self) -> list[tuple[int, int, int, str]]:
        me = os.getpid()
        return [r for r in listing() if str(self.tmp) in r[3] and r[0] != me]

    def cleanup(self) -> list[int]:
        """Scoped teardown: SIGKILL only processes whose command line names this sandbox's temporary directory."""
        import signal
        gone = []
        for pid, _pp, _pg, _a in self.processes():
            try:
                os.kill(pid, signal.SIGKILL)
                gone.append(pid)
            except ProcessLookupError:
                pass
        return gone


# ---------------------------------------------------------------------------------------------------------------------------------- the generated plan
_CACHE: dict = {}


def generated_v2(gate: str):
    """-> (spec, manifest record) of one of the five FLIGHTCHECK plans (A3, C, E-A, B1, D1-A) through gen_flightcheck_campaign, the generator of the frozen v2 specs."""
    import gen_flightcheck_campaign as fcc
    key = ("fc", gate)
    if key not in _CACHE:
        if "fc-defs" not in _CACHE:                       # the five definitions are built together (every generator document): once per process
            _CACHE["fc-defs"] = fcc.defs()
        d = _CACHE["fc-defs"][gate]
        cells = {c["id"]: c for c in d["src"]["cells"]}
        with fcc.patched(d["group"], gate, d["src"], d["defn"]):
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(d["defn"], cells), cells)
        est, adm, ports = gfc.admission_of(s)
        rec = {"experiment_id": s["id"], "authorization_step": s["authorization_step"], "gate": gate, "engine_role": "control", "window": 1,
               "spec_path": f"recipes/foxfire/wildfire/wildfire2/{s['id']}.yaml", "memory": dict(gwc.gcs.MEMORY), "ports": ports, "estimate_s": est, "admission_total_s": adm,
               "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}}
        _CACHE[key] = {gate: (s, rec)}
    spec, rec = _CACHE[key][gate]
    return copy.deepcopy(spec), copy.deepcopy(rec)
def generated_v3(gate: str):
    """-> (spec, manifest record) of one of the ASCENSION follow-up plans (E-A3, E-B3) through gen_ascension_fc_campaign."""
    import gen_ascension_fc_campaign as afc
    import gen_flightcheck_campaign as fcc
    key = ("asc", gate)
    if key not in _CACHE:
        if "asc-defs" not in _CACHE:
            _CACHE["asc-defs"] = afc.defs()
        d = _CACHE["asc-defs"][gate]
        cells = {c["id"]: c for c in d["src"]["cells"]}
        with fcc.patched(d["group"], gate, d["src"], d["defn"]):
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(d["defn"], cells), cells)
        est, adm, ports = gfc.admission_of(s)
        rec = {"experiment_id": s["id"], "authorization_step": s["authorization_step"], "gate": gate, "engine_role": "control", "window": 1,
               "spec_path": f"recipes/foxfire/wildfire/wildfire2/{s['id']}.yaml", "memory": dict(gwc.gcs.MEMORY), "ports": ports, "estimate_s": est, "admission_total_s": adm,
               "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}}
        _CACHE[key] = {gate: (s, rec)}
    spec, rec = _CACHE[key][gate]
    return copy.deepcopy(spec), copy.deepcopy(rec)
def generated(gate: str, revision: str | None = None):
    """-> (spec, manifest record) of the plan of `gate` exactly as the generators emit it now (not the committed recipe file). revision "flightcheck": the frozen v2 plan of the five;
    revision "ascension": the ASCENSION Part E follow-up plans."""
    if revision == "flightcheck":
        return generated_v2(gate)
    if revision == "ascension":
        return generated_v3(gate)
    g = {"A1": "a", "A2": "a", "A3": "a", "B1": "b", "B2": "b", "B3": "b", "C": "c", "D1-A": "d1", "D2-A": "d2", "E-A": "e", "E-B": "e", "E-C": "e", "E2": "e"}[gate]
    if revision is None:                                   # the plan as the generators emit it now: the repaired revision where there is one
        revision = "v2" if g == "e" else "v1"
    key = (g, revision)
    if key not in _CACHE:
        spec = gwc.GROUPS[g]
        if g == "e" and revision != "v1":
            defs = gwc.plans_e(revision)
            src_cells = {c["id"]: c for c in gwc.ge.doc(revision)["cells"]}
        else:
            defs = spec["plans"]()
            src_cells = {c["id"]: c for c in gwc.SRC[g]["cells"]}
        built = {}
        for defn in defs:
            s, _exp, _meta = gwc.strip_private(gwc.build_spec(defn, src_cells), src_cells)
            est, adm, ports = gfc.admission_of(s)
            # the manifest record of the plan, with the fields the controller reads (the full host manifest needs the 44 GB pack and the encoder; the stub does not)
            rec = {"experiment_id": s["id"], "authorization_step": s["authorization_step"], "gate": defn["gate"], "engine_role": "control", "window": 1,
                   "spec_path": f"recipes/foxfire/wildfire/wildfire2/{s['id']}.yaml", "memory": dict(gwc.gcs.MEMORY), "ports": ports, "estimate_s": est, "admission_total_s": adm,
                   "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}}
            built[defn["gate"]] = (s, rec)
        _CACHE[key] = built
    spec, rec = _CACHE[key][gate]
    return copy.deepcopy(spec), copy.deepcopy(rec)


def _subst(sb: Sandbox, spec: dict, steps: list[str] | None) -> dict:
    spec = copy.deepcopy(spec)
    if steps is not None:
        keep = [c for c in spec["commands"] if c["id"] in steps or c["id"].startswith("version_")]
        spec["commands"] = keep
    port = str(sb.port)
    for c in spec["commands"]:
        env = c.get("env", {})
        if "PATH" in env:
            env["PATH"] = sb.path
        if "FL_NVIDIA_SMI" in env:
            env["FL_NVIDIA_SMI"] = sb.env["FL_NVIDIA_SMI"]
        argv = []
        for i, a in enumerate(c["argv"]):
            if isinstance(a, str):
                a = a.replace("18190", port).replace(STAGE_DIR, str(sb.stage))
            argv.append(a)
        if "--smi-interval" in argv:
            argv[argv.index("--smi-interval") + 1] = "0.05"
        if "--expected-sha256" in argv and "--engine-bin" in argv:
            binp = argv[argv.index("--engine-bin") + 1]
            for k, v in sb.env.items():
                binp = binp.replace("${" + k + "}", v)
            argv[argv.index("--expected-sha256") + 1] = sha256_file(binp)
        c["argv"] = argv
        for k, v in list(c.items()):
            if isinstance(v, str):
                c[k] = v.replace("18190", port)
    return spec


def prepare(sb: Sandbox, gate: str, steps: list[str] | None = None, revision: str | None = None) -> dict:
    """Generate, substitute, freeze and authorize (temporary ledger) the plan of `gate`. -> manifest."""
    spec, rec = generated(gate, revision)
    spec = _subst(sb, spec, steps)
    path = sb.root / rec["spec_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(spec, sort_keys=False, width=200)
    path.write_text(text)
    reloaded = yaml.safe_load(text)
    rec.update(spec_sha256=cp.spec_canonical_sha256(reloaded), window=1, ports=[sb.port], estimate_s=10 ** 5, run_root=str(sb.run_root), run_dir=str(sb.run_root / f"executor-{spec['id']}"),
               required_evidence=cp.required_evidence(reloaded))
    environ = {**os.environ, **sb.env}
    rec["plan_sha256"] = cp.freeze_plan(rec, reloaded, sb.root, environ).plan_sha256
    manifest = {"campaign_id": "flightcheck-rehearsal", "plans": [rec], "_path": str(sb.manifest_path), "host_frozen": True}
    sb.manifest_path.write_text(json.dumps(manifest))
    ledger.record_authorization(rec["authorization_step"], "flightcheck rehearsal (temporary ledger)", ledger_path=sb.ledger_path, experiment_id=rec["experiment_id"], plan_sha256=rec["plan_sha256"])
    return manifest


@dataclass
class RunResult:
    code: int
    campaign: dict
    plan: dict
    commands: dict           # step id -> executor command record
    run_root: pathlib.Path
    plan_id: str

    def rc(self, step: str):
        return self.commands[step]["returncode"]

    def path(self, *parts) -> pathlib.Path:
        return self.run_root.joinpath(*parts)


def run(sb: Sandbox, gate: str, steps: list[str] | None = None, revision: str | None = None, *, deadline_s: float = 10 ** 6, rt_kw: dict | None = None) -> RunResult:
    """Execute the plan of `gate` (or the listed steps of it; every `version_*` step is kept) through the real controller. Never raises on a failing step: the result says what happened."""
    saved = dict(os.environ)
    os.environ.update(sb.env)
    try:
        manifest = prepare(sb, gate, steps, revision)
        rt = cp.Runtime(**{"gpu_pids": sb.gpu_pids, "gpu_mib": sb.gpu_used, "poll_s": 0.05, **(rt_kw or {})})
        ctl = cp.Controller(manifest, 1, sb.root, sb.run_root, sb.ledger_path, time.time() + deadline_s, rt, environ=dict(os.environ))
        code = ctl.run()
    finally:
        os.environ.clear()
        os.environ.update(saved)
    camp = json.loads((sb.run_root / "campaign-result.json").read_text())
    plan = camp["plans"][0]
    pid = manifest["plans"][0]["experiment_id"]
    rp = sb.run_root / f"executor-{pid}" / "result.json"
    cmds = {c["id"]: c for c in json.loads(rp.read_text())["commands"]} if rp.exists() else {}
    return RunResult(code, camp, plan, cmds, sb.run_root, pid)


# ---------------------------------------------------------------------------------------------------------------------------------- a bare stub server (for unit tests of the stub and of the lifecycle code)
def http_json(port: int, method: str, path: str, body=None, timeout: float = 30.0):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        r = c.getresponse()
        raw = r.read()
        return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode())
    finally:
        c.close()


def start_server(sb: Sandbox, key: str = "UPW2", flags: list[str] | None = None, *, env: dict | None = None, new_session: bool = False, name: str = "server",
                 cell_id: str | None = None, ready_timeout: float = 20.0, wait: bool = True) -> subprocess.Popen:
    """Start the stub engine's `serve` the way a plan would. Stdout and stderr go to <tmp>/<name>.stdout/.stderr."""
    home = sb.tmp / f"{name}-home"
    home.mkdir(exist_ok=True)
    e = {"PATH": sb.path, "HOME": str(home), **(env or {})}
    if cell_id:
        e["FOXFIRE_CELL_ID"] = cell_id
    argv = [sb.env[f"FOXFIRE_ENGINE_BIN{gfc.SUFFIX[key]}"], "serve", sb.env["FOXFIRE_PACK"], "--port", str(sb.port), *(flags or [])]
    p = subprocess.Popen(argv, env=e, stdout=open(sb.tmp / f"{name}.stdout", "ab"), stderr=open(sb.tmp / f"{name}.stderr", "ab"), start_new_session=new_session)
    if wait:
        end = time.monotonic() + ready_timeout
        while time.monotonic() < end and p.poll() is None:
            try:
                if http_json(sb.port, "GET", "/health", timeout=1)[0] == 200:
                    return p
            except OSError:
                pass
            time.sleep(0.05)
    return p


def chat(port: int, content: str, max_tokens: int = 512, stream: bool = True) -> dict:
    """One request through the benchmark clients' own streaming reader (tools/wildfire/spec_bench_client.stream_chat) or a plain JSON reply."""
    import spec_bench_client as sbc
    if stream:
        return sbc.stream_chat(f"http://127.0.0.1:{port}", [{"role": "user", "content": content}], max_tokens)
    st, doc = http_json(port, "POST", "/v1/chat/completions", {"messages": [{"role": "user", "content": content}], "max_tokens": max_tokens, "stream": False})
    return {"status": st, **(doc if isinstance(doc, dict) else {})}
