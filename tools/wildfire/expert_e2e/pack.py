"""Read-only access to a BASALTMF v2 pack's `experts` and `experts.layout` sections (the file is opened 'rb' only)."""
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import pack_equiv as pe  # noqa: E402
def parse_layout(text):
    """`experts.layout` text -> (n_expert, {layer: (gu_type, d_type, offset, blob_bytes)}). Line: `layer gu_type d_type offset blob_bytes`; `# ... n_expert N ...` header."""
    n_expert, layers = 0, {}
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("#"):
            if "n_expert " in line:
                n_expert = int(line.split("n_expert ", 1)[1].split(",", 1)[0].split()[0])
            continue
        p = line.split()
        if len(p) != 5:
            raise ValueError(f"bad experts.layout line: {line!r}")
        layer, gu, d, off, nb = (int(v) for v in p)
        layers[layer] = (gu, d, off, nb)
    if not n_expert or not layers:
        raise ValueError("experts.layout names no n_expert or no layers")
    return n_expert, layers
class ExpertPack:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.table = pe.read_table(self.path)
        for name in ("experts", "experts.layout"):
            if name not in self.table:
                raise ValueError(f"{self.path}: no `{name}` section")
        with open(self.path, "rb") as f:
            e = self.table["experts.layout"]
            f.seek(e["offset"])
            text = f.read(e["bytes"]).decode()
        self.n_expert, self.layers = parse_layout(text)
    def blob(self, layer, expert):
        gu, d, off, nb = self.layers[layer]
        if not 0 <= expert < self.n_expert:
            raise IndexError(f"expert {expert} outside 0..{self.n_expert - 1}")
        sec = self.table["experts"]
        at = off + expert * nb
        if at + nb > sec["bytes"]:
            raise ValueError(f"blob of layer {layer} expert {expert} lies outside the experts section")
        with open(self.path, "rb") as f:
            f.seek(sec["offset"] + at)
            data = f.read(nb)
        if len(data) != nb:
            raise ValueError("short read")
        return data
