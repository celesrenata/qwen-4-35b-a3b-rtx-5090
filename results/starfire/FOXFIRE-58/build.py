from pathlib import Path
import os,difflib,shutil
root=Path(os.environ['B'])
patch=[]
def change(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
def save(file,s):
 a=(root/file).read_text()
 patch.extend(difflib.unified_diff(a.splitlines(True),s.splitlines(True),fromfile='a/'+file,tofile='b/'+file))
 (Path('candidate')/file).write_text(s)
file='serve/engine/process.py'
s=(root/file).read_text()
s=change(s,'    def generate_batched(self, ids, max_new, sampling, cancel, embeddings=None, session=None, stop_soon=None,','''    # Only a single Service.run owns a continuation. Never share it between requests.
    def begin_tool_reply(self, prompt):
        if (not self.batch or not self.info.get("text_prompt") or prompt.tail
                or os.getenv("FOXFIRE_TOOL_CONTINUATION") != "1"):
            return None
        lease = {"owner": self, "suffix": [], "held": None}
        prompt._tool_reply = lease
        return lease

    def end_tool_reply(self, prompt, lease):
        prompt._tool_reply = None
        held, lease["held"] = lease["held"], None
        if held is not None and held["gen"] == self.gen and self.alive():
            try:
                self._send(f"PFREE {held['handle']}")
            except EngineDied:
                pass

    def generate_batched(self, ids, max_new, sampling, cancel, embeddings=None, session=None, stop_soon=None,''')
s=change(s,'''        handle, n = self._hold_prompt(ids, embeddings)
        held = {"handle": handle, "gen": self.gen}      # the prompt on this engine process (a restart loses it)
        try:
            if isinstance(ids, PromptText):     # counted: an over-long prompt is refused here, before the stream starts''','''        lease = getattr(ids, "_tool_reply", None)
        held = lease["held"] if lease else None
        if lease and lease["owner"] is not self:
            raise EngineDied("engine changed during tool continuation")
        if held is None or held["gen"] != self.gen:
            handle, n = self._hold_prompt(ids, embeddings)
            held = {"handle": handle, "gen": self.gen, "base_n": n}
            if lease:
                lease["held"] = held
        suffix = lease["suffix"] if lease else ()
        n = held["base_n"] + len(suffix)
        try:
            if suffix and ids.n != held["base_n"]:
                raise EngineError("tool continuation changed prompt length")
            if isinstance(ids, PromptText) and not suffix:''')
s=change(s,'''            if held["gen"] == self.gen and self.alive():
                try:
                    self._send(f"PFREE {held['handle']}")''','''            if not lease and held["gen"] == self.gen and self.alive():
                try:
                    self._send(f"PFREE {held['handle']}")''')
s=change(s,'''            return f"#{handle}" + ("+" + ",".join(str(int(t)) for t in extra) if extra else "")''','''            # n already includes prior reply segments. extra is only this pass's output.
            lease = getattr(ids, "_tool_reply", None)
            added = lease["suffix"] + extra if lease else extra
            return f"#{handle}" + ("+" + ",".join(str(int(t)) for t in added) if added else "")''')
save(file,s)
file='serve/service.py'
s=(root/file).read_text()
s=change(s,'''        raw_ids = []                                    # every generated id (--debug)''','''        raw_ids = []                                    # every generated id (--debug)
        tool_lease = None''')
s=change(s,'''                    prompt, thought = ids, 0            # reasoning tokens so far''','''                    if (force and thinking and not emb and isinstance(ids, PromptText)
                            and self.dialect.name == "qwen4" and hasattr(self.engine, "begin_tool_reply")):
                        tool_lease = self.engine.begin_tool_reply(ids)
                    prompt, thought = ids, 0            # reasoning tokens so far''')
s=change(s,'''                        base_len = len(prompt.ids()) if isinstance(prompt, PromptText) else len(prompt)
                        prompt = prompt + seg + extra''','''                        if tool_lease is not None:
                            base_len = len(ids) + len(tool_lease["suffix"])
                            tool_lease["suffix"].extend(seg)
                            tool_lease["suffix"].extend(extra)
                            extended_len = len(ids) + len(tool_lease["suffix"])
                        else:
                            base_len = len(prompt.ids()) if isinstance(prompt, PromptText) else len(prompt)
                            prompt = prompt + seg + extra
                            extended_len = len(prompt)''')
s=change(s,'0 < gprompt0 < len(prompt):','0 < gprompt0 < extended_len:')
s=change(s,'''        finally:
            if emb:
                Path(emb).unlink(missing_ok=True)
        last_evs''','''        finally:
            if tool_lease is not None:
                tool_lease["owner"].end_tool_reply(ids, tool_lease)
            if emb:
                Path(emb).unlink(missing_ok=True)
        last_evs''')
save(file,s)
Path('continuation.patch').write_text(''.join(patch))
