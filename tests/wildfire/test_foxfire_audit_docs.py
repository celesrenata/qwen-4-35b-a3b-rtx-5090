"""The Stage C source-audit documents: every `path:line` citation resolves in the pinned upstream tree (the file exists and the line is inside it), and every
quantity or component the directive names has a row."""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PIN = ROOT / "work/upstream/basalt"
DOCS = ROOT / "docs"
AUDITS = ("FOXFIRE_DISPATCH_PATH_AUDIT.md", "FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md", "FOXFIRE_SCHEDULER_INSTRUMENTATION.md",
          "FOXFIRE_DFLASH2_ZERO_PROPOSAL_INVESTIGATION.md", "FOXFIRE_G02_VRAM_BUDGET.md")
CITE = re.compile(r"`?((?:[\w.+-]+/)*[\w.+-]+\.(?:cpp|hpp|cu|cuh|h)):(\d+)(?:(?:\s*(?:to|-)\s*|:)(\d+))?")
pytestmark = pytest.mark.skipif(not PIN.exists(), reason="the pinned upstream tree is not checked out")


@pytest.fixture(scope="module")
def index():
    out: dict[str, list[pathlib.Path]] = {}
    for p in PIN.rglob("*"):
        if p.suffix in (".cpp", ".hpp", ".cu", ".cuh", ".h") and ".git" not in p.parts:
            out.setdefault(p.name, []).append(p)
    return out


def resolve(path: str, index) -> pathlib.Path | None:
    for base in (PIN, PIN / "src/models/qwen4exp", PIN / "src/models/qwen4exp/decode/verify"):
        if (base / path).is_file():
            return base / path
    if "/" not in path and len(index.get(path, [])) == 1:
        return index[path][0]
    return None


@pytest.mark.parametrize("doc", AUDITS)
def test_every_citation_resolves(doc, index):
    text = (DOCS / doc).read_text()
    cites = CITE.findall(text)
    assert cites, "the document cites no source lines"
    bad = []
    for path, a, b in cites:
        f = resolve(path, index)
        if f is None:
            if "/" not in path:
                continue   # a bare name that is not a file of the pin (an artefact name such as `run_checks.cpp`) is not a citation of the pin
            if path.startswith(("tests/", "tools/", "docs/", "results/", "patches/")):
                continue   # our repository, not the pin
            bad.append(f"{path}:{a} (no such file in the pin)")
            continue
        n = len(f.read_text(errors="replace").splitlines())
        for ln in (a, b):
            if ln and not (1 <= int(ln) <= n):
                bad.append(f"{path}:{ln} beyond the file's {n} lines")
    assert not bad, bad


def test_dispatch_audit_covers_every_component_and_level():
    t = (DOCS / "FOXFIRE_DISPATCH_PATH_AUDIT.md").read_text()
    for c in ("Routed experts", "Shared experts", "Hyper-connections", "GDN projections and mid-layer", "Sparse attention", "Output head", "PLE gathers", "State commit",
              "Draft execution"):
        assert re.search(r"^\| " + re.escape(c), t, re.M), c
    for lvl in ("1 session", "2, 4, 6 sessions", "Level 4 and 6", "MTP2"):
        assert lvl in t, lvl
    for q in ("Kernel family", "Launch geometry", "Tensor Core usage", "Graph shape", "Expert scheduling"):
        assert re.search(r"^\| " + q, t, re.M), q
    assert "Graph replay is never read as evidence of efficient graph contents" in t
    for cls in ("source-derived", "needs scheduler events", "needs graph-node trace"):
        assert cls in t


def test_tensorfire_audit_has_a_row_for_every_directive_quantity():
    t = (DOCS / "FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md").read_text()
    for q in ("Selected experts per sequence", "Unique experts across the batch", "Expert overlap between sequences", "Tokens routed per expert", "Routing occupancy distribution",
              "Padding and unused computation", "Expert-weight bytes read", "Repeated expert-weight reads", "Effective memory bandwidth", "Native FP4 versus fallback dispatch",
              "Time in expert computation and routing", "Small-M GEMV versus GEMM mixture"):
        assert re.search(r"^\| " + re.escape(q), t, re.M), q
    assert "Expert residency versus expert-weight reuse" in t
    assert "no replacement kernel is built" in t.lower()


def test_tensorfire_fields_exist_in_the_counter_summary():
    """Every field the table names is emitted by the host-side summary the engine test pins."""
    t = (DOCS / "FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md").read_text()
    patch = (ROOT / "patches/basalt/0017-qwen4exp-expert-routing-counters.patch").read_text()
    for f in ("seg_selected_mean", "unique_per_layer", "unique_total", "unique_mean", "overlap_mean", "shared_mean", "tokens_per_expert", "tokens_per_expert_max", "occupancy_mean",
              "pad_entries", "weight_bytes_unique", "weight_bytes_per_entry", "repeat_bytes_avoided"):
        assert f in t and f'\\"{f}\\"' in patch.replace('\\\\"', '\\"') or f in patch, f
