from pathlib import Path
import os,difflib
base=Path(os.environ['B'])
f='serve/service.py'
s=(Path('../FOXFIRE-60/candidate')/f).read_text()
anchor='        text, plain, cuts = self.render_text(messages, tools, kwargs)\n        tail = self.dialect.nothink_lead'
assert s.count(anchor)==1
s=s.replace(anchor,'''        if not tools and self.dialect.name == "qwen4" and max_new and max_new > 0:
            mode = os.getenv("FOXFIRE_RECALL")
            if mode:
                from .recall import augment
                proposed = augment(messages, mode)
                if proposed is not messages:
                    # Count the proposed prompt exactly. Never clip original data or answer space.
                    trial, spans, boundaries = self.render_text(proposed, tools, kwargs)
                    count = len(self.tok.encode(trial, parse_special=True, plain=spans, cuts=boundaries))
                    if count + max_new + CTX_SLACK <= self.engine.max_context:
                        messages = proposed
                        print(f"[recall] mode={mode} prompt={count}",flush=True)
'''+anchor)
(Path('candidate')/f).write_text(s)
def diff(f):
 a=base/f
 return ''.join(difflib.unified_diff(a.read_text().splitlines(True) if a.exists() else [],(Path('candidate')/f).read_text().splitlines(True),fromfile='a/'+f if a.exists() else '/dev/null',tofile='b/'+f))
Path('update.patch').write_text(''.join(map(diff,['serve/engine/process.py','serve/service.py','serve/recall.py'])))
