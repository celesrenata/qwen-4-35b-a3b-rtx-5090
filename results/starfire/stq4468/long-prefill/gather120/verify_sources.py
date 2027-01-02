"""Reconstruct the patched sources from a local Git object database."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

revision = 'b10bb5c4e559155273970451ce51dd3029fcb9c5'
manifest = json.loads(Path('source-manifest.json').read_text())
patch = 'clean-port/tile4Limit.patch'
kernel = 'src/prefill/moe_stq.cu'

def apply(root, path, reverse=False):
    subprocess.run(['git', 'apply', '--whitespace=nowarn', *(['-R'] if reverse else []),
                    Path(path).resolve()], cwd=root, check=True)

def verify(root, name, index):
    for key, hashes in manifest[name].items():
        if sha256((root/key).read_bytes()).hexdigest() != hashes[index]:
            raise ValueError(key)

with TemporaryDirectory() as temp:
    root = Path(temp)
    for key in manifest[patch]:
        source = subprocess.check_output(['git','-C',sys.argv[1],'show',revision+':'+key])
        (root/key).parent.mkdir(parents=True, exist_ok=True)
        (root/key).write_bytes(source)
    verify(root, patch, 0)
    apply(root, patch)
    verify(root, patch, 1)
    delta = 'patches/tile4Limit.patch'
    verify(root, delta, 1)
    apply(root, delta, reverse=True)
    verify(root, delta, 0)
    apply(root, delta)
    verify(root, patch, 1)
    from sector import sector
    from raw import raw
    from scale import scale
    base = (root/kernel).read_text()
    for phase, transform in enumerate((sector, raw, scale), 1):
        for arm in Path(f'arms{phase}').read_text().split():
            if arm == 'tile4Limit':
                continue
            apply(root, f'patches/{arm}.patch')
            if (root/kernel).read_text() != transform(base, arm):
                raise ValueError(arm)
            (root/kernel).write_text(base)
    print('Verified baseline, pairsmall delta and all candidate patches')
