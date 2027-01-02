from pathlib import Path
import shutil
root=Path('profile/serve')
shutil.copytree('candidate/serve',root,dirs_exist_ok=True)
p=root/'service.py'
s=p.read_text()
s=s.replace('import collections\n','import collections\nimport os, json, hashlib\n',1)
s=s.replace('        tool_lease = None','''        tool_lease = None
        ff58 = dict(stamp=time.monotonic(), passes=[], reencode=[], assembly=[])
        ff58["mode"] = Path(os.environ["FF58_MODE"]).read_text().strip()
        ff58["key"] = hashlib.sha256(ids.text.encode()).hexdigest() if isinstance(ids,PromptText) else "other"''',1)
s=s.replace('if (force and thinking and not emb and isinstance(ids, PromptText)','if (ff58["mode"].startswith(("B","C")) and force and thinking and not emb and isinstance(ids, PromptText)')
s=s.replace('                        gen = self.engine.generate(prompt, cap, sampling, cancel, embeddings=emb,','''                        ff58["passes"].append([time.monotonic(),None,None])
                        gen = self.engine.generate(prompt, cap, sampling, cancel, embeddings=emb,''',1)
s=s.replace('                            for t in gen:\n                                # The engine settles','''                            for t in gen:
                                if t is not None and ff58["passes"][-1][1] is None:
                                    ff58["passes"][-1][1]=time.monotonic()
                                # The engine settles''',1)
s=s.replace('                        run_last = getattr(self.engine, "last", None)\n                        with self.status_lock:', '''                        ff58["passes"][-1][2]=time.monotonic()
                        run_last = getattr(self.engine, "last", None)
                        with self.status_lock:''',1)
s=s.replace('                        if tool_lease is not None:\n                            base_len', '''                        ff58_start=time.monotonic()
                        if tool_lease is not None:
                            base_len''',1)
s=s.replace('                            prompt = prompt + seg + extra','''                            ff58["reencode"].append(time.monotonic()-ff58_start)
                            prompt = prompt + seg + extra''',1)
s=s.replace('                        # the engine takes no turn checkpoint', '''                        ff58["assembly"].append(time.monotonic()-ff58_start)
                        # the engine takes no turn checkpoint''',1)
s=s.replace('        last_evs = cut(parser.finish())','''        ff58.update(ledger=ids.text.split("Ledger ")[1].split(".")[0],ids=list(map(int,raw_ids)),finished=time.monotonic(),held=tool_lease is not None,n=len(ids))
        with open(os.environ["FF58_TRACE"],"a") as capture:
            capture.write(json.dumps(ff58)+"\\n")
        last_evs = cut(parser.finish())''',1)
p.write_text(s)
s=s.replace('and self._json_priority and not did_yield','and ff58["mode"].startswith("C") and self._json_priority and not did_yield').replace('par and self._json_priority and not tools','par and ff58["mode"].startswith("C") and self._json_priority and not tools')
p.write_text(s)
s=s.replace('                            self._yield_to_json(cancel)','''                            ff59_tick = time.monotonic()
                            self._yield_to_json(cancel)
                            ff58["wait59"] = time.monotonic()-ff59_tick''')
p.write_text(s)
s=s.replace('ledger=ids.text.split("Ledger ")','ledger=(ids.text if isinstance(ids,PromptText) else self.tok.decode(ids[:1536])).split("Ledger ")').replace('if isinstance(ids,PromptText) else "other"','if isinstance(ids,PromptText) else hashlib.sha256(__import__("array").array("I",ids).tobytes()).hexdigest()')
p.write_text(s)
