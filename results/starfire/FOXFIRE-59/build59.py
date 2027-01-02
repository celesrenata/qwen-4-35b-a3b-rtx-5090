from pathlib import Path
import os,difflib
src=Path('../FOXFIRE-58/candidate/serve/service.py')
dst=Path('candidate/serve/service.py')
s=src.read_text()
def change(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b,1)
change('import threading','import os\nimport threading')
change('        self.status_lock = threading.Lock()', '''        self.status_lock = threading.Lock()
        self._json_cv = threading.Condition()
        self._json_active = set()
        self._json_priority = os.getenv("FOXFIRE_MIXED_JSON") == "1"''')
change('    def run(self, ids, thinking,', '''    def _yield_to_json(self, cancel):
        # Snapshot incumbents once. Arrivals never extend a continuation's wait.
        with self._json_cv:
            if len(self._json_active) < 4:
                return
            pending = self._json_active.copy()
            deadline = time.monotonic() + 0.75
            while pending.intersection(self._json_active) and not cancel.is_set():
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                self._json_cv.wait(min(left, 0.025))

    def run(self, ids, thinking,''')
change('        tool_lease = None','''        tool_lease = None
        json_ticket = None
        did_yield = False''')
change('                    soft_stops = "stop_soon" in inspect.signature(self.engine.generate).parameters','''                    if (par and self._json_priority and not tools and has_grammar
                            and self.dialect.name == "qwen4"):
                        json_ticket = object()
                        with self._json_cv:
                            self._json_active.add(json_ticket)
                    soft_stops = "stop_soon" in inspect.signature(self.engine.generate).parameters''')
change('                        gen = self.engine.generate(prompt, cap, sampling, cancel, embeddings=emb,','''                        if (tool_lease and tool_lease["suffix"] and self._json_priority and not did_yield):
                            did_yield = True
                            self._yield_to_json(cancel)
                        gen = self.engine.generate(prompt, cap, sampling, cancel, embeddings=emb,''')
change('            if tool_lease is not None:\n                tool_lease["owner"]','''            if json_ticket is not None:
                with self._json_cv:
                    self._json_active.discard(json_ticket)
                    self._json_cv.notify_all()
            if tool_lease is not None:
                tool_lease["owner"]''')
dst.write_text(s)
def diff(a,b,file):return ''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/'+file,tofile='b/'+file))
Path('scheduler.patch').write_text(diff(src.read_text(),s,'serve/service.py'))
Path('combined.patch').write_text(''.join(diff((Path(os.environ['B'])/f).read_text(),(Path('candidate')/f).read_text(),f) for f in ('serve/service.py','serve/engine/process.py')))
