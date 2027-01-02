import os,difflib
from pathlib import Path
def diff(x,y,f):
 return ''.join(difflib.unified_diff(x.splitlines(True),y.splitlines(True),fromfile='a/'+f,tofile='b/'+f))
def change(x,y):
 global s
 assert s.count(x)==1,x
 s=s.replace(x,y)
base=Path('../FOXFIRE-59/off/candidate')
f='serve/service.py'
s=old=(base/f).read_text()
change('        self._json_priority =', '''        self._adaptive_mixed = os.getenv("FOXFIRE_ADAPTIVE_MIXED") == "1"
        self._json_priority =''')
change('        prompt.max_new = max_new\n        return prompt,', '''        prompt.max_new = max_new
        prompt._mixed_effort = kwargs.get("reasoning_effort")
        return prompt,''')
change('    def _yield_to_json(self, cancel):','''    def _mixed_wait(self, ids, cancel, opening, thought):
        # Keep the dependency one-way. JSON never waits on a tool.
        with self._json_cv:
            count = len(self._json_active)
            if not count or (not opening and count < 5):
                return
            # Before PT the count is a display estimate only. Never use this for
            # the context limit or grammar offset.
            scale = min(1., len(ids) / 180000.)
            if opening:
                # Long native prompt transfers compete with short JSON reads.
                budget = min(.72, (.055 + .65 * scale) * min(1., count / 5))
                remaining = 0
            else:
                # Limit the delay on long reasoning paths and at low pressure.
                low = getattr(ids, "_mixed_effort", None) == "low"
                budget = (.18 + .33 * scale) * min(1., count / 7)
                if not low or thought > 96:
                    budget *= .55
                remaining = max(2, count // 2)
            pending = self._json_active.copy()
            deadline = time.monotonic() + budget
            while len(pending & self._json_active) > remaining and not cancel.is_set():
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                self._json_cv.wait(min(left, .02))

    def _yield_to_json(self, cancel):''')
change('        json_ticket = None','''        adaptive = self._adaptive_mixed
        json_ticket = None''')
change('and os.getenv("FOXFIRE_NATIVE_OPENING") == "1"','and (adaptive or os.getenv("FOXFIRE_NATIVE_OPENING") == "1")')
change('if (par and self._json_priority and not tools','if (par and (adaptive or self._json_priority) and not tools')
change('''                        if (tool_lease and tool_lease["suffix"] and self._json_priority and not did_yield):
                            did_yield = True
                            self._yield_to_json(cancel)''','''                        continuing = bool(tool_lease and tool_lease["suffix"])
                        native_open = bool(getattr(ids, "_forced_tail_n", None))
                        if adaptive and not did_yield and (continuing or native_open):
                            did_yield = True
                            self._mixed_wait(ids, cancel, native_open, thought)
                        elif continuing and self._json_priority and not did_yield:
                            did_yield = True
                            self._yield_to_json(cancel)''')
inc=combined=''
for f in ('serve/service.py','serve/engine/process.py'):
 old=(base/f).read_text()
 if f.endswith('process.py'):
  s=old
  change('or os.getenv("FOXFIRE_TOOL_CONTINUATION") != "1"):', '''or (os.getenv("FOXFIRE_TOOL_CONTINUATION") != "1"
                    and os.getenv("FOXFIRE_ADAPTIVE_MIXED") != "1")):''')
 (Path('candidate')/f).write_text(s)
 inc+=diff(old,s,f);combined+=diff((Path(os.environ['B'])/f).read_text(),s,f)
Path('adaptive.patch').write_text(inc)
Path('combined.patch').write_text(combined)
