from pathlib import Path
import os,difflib,json
s1='''                                ids, max_new = ids.resolve(max_new, self.engine.max_context)
                                gprompt0 = len(ids) - tail_n'''
s2='''                                if (par and self.dialect.name == "qwen4" and not emb and tail_n
                                        and os.getenv("FOXFIRE_NATIVE_OPENING") == "1"
                                        and hasattr(self.engine, "mark_forced_tail")
                                        and self.engine.mark_forced_tail(ids, tail_n)):
                                    # The batched engine sets gprompt after counting the native text.
                                    gprompt0 = None
                                else:
                                    ids, max_new = ids.resolve(max_new, self.engine.max_context)
                                    gprompt0 = len(ids) - tail_n'''
p1='    def begin_tool_reply(self, prompt):'
p2='''    def mark_forced_tail(self, prompt, tail_n):
        if not self.batch or not self.info.get("text_prompt") or not prompt.tail:
            return False
        # Match PromptText.ids() by encoding the forced opening as a separate segment.
        if len(prompt.body) not in prompt.cuts:
            prompt.cuts.append(len(prompt.body))
        prompt._forced_tail_n = tail_n
        return True

'''+p1
p3='''                max_new = ids.settle(n, int(max_new), self.max_context)
                yield None'''
p4='''                max_new = ids.settle(n, int(max_new), self.max_context)
                tail_n = getattr(ids, "_forced_tail_n", None)
                if tail_n is not None:
                    if not 0 < tail_n < n or not (sampling or {}).get(GRAMMAR_KEY):
                        raise EngineError("invalid forced grammar boundary")
                    sampling = {**sampling, GPROMPT_KEY: n - tail_n}
                yield None'''
def diff(a,b,f):
 return ''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/'+f,tofile='b/'+f))
inc=combined=''
for f,edits in [('serve/service.py',[(s1,s2)]),('serve/engine/process.py',[(p1,p2),(p3,p4)])]:
 old=s=(Path('../candidate')/f).read_text()
 for a,b in edits:
  assert s.count(a)==1
  s=s.replace(a,b)
 (Path('candidate')/f).write_text(s)
 inc+=diff(old,s,f);combined+=diff((Path(os.environ['B'])/f).read_text(),s,f)
Path('native-opening.patch').write_text(inc)
Path('combined.patch').write_text(combined)
v=[]
for k in (4,64,256):
 for w in (16,8,4,1):
  for g in ['mixed'] if w>1 else ['tool','json']:
   ids=[f'{k}-16-{i}' for i in (range(w) if w>1 else [int(g=='tool')])]
   for i,a in enumerate('PDBBD' if w==16 else 'BD'):
    v.append([f'{a}-off-{k}-{w}-{g}-{i}',ids])
json.dump(v,open('resume.json','w'))
