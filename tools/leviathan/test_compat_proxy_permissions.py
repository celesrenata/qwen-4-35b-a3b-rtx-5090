#!/usr/bin/env python3
"""LV-05: the FOXFIRE compat front's request-level tool permissions (deploy/foxfire/compat_proxy.py rewrite and the live handler) are enforced
before the engine sees the request, and do not depend on the engine's own allowed-tools handling (upstream #2148, Responses `allowed_tools`).
Stdlib unittest: python3 tools/leviathan/test_compat_proxy_permissions.py"""
import argparse, asyncio, importlib.util, json, pathlib, stat, unittest

P = pathlib.Path(__file__).resolve().parents[2] / "deploy/foxfire/compat_proxy.py"
spec = importlib.util.spec_from_file_location("compat_proxy", P); cp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cp)
LEG = {"inkling-2-mini"}; ENG = "qwen4-35b-a3b"


def tool(name, ro=None):
    f = {"name": name, "parameters": {"type": "object", "properties": {}}}
    if ro is not None:
        f["x-readonly"] = ro
    return {"type": "function", "function": f}


def names(j):
    return [t["function"]["name"] for t in j.get("tools", [])]


def rw(j):
    b, meta = cp.rewrite(json.dumps(j).encode(), LEG, ENG)
    return json.loads(b), meta


class Rewrite(unittest.TestCase):
    TOOLS = [tool("read_file", True), tool("write_file", False), tool("bash")]

    def test_allow_tools_strips_the_rest_and_the_field(self):
        j, meta = rw({"model": "x", "tools": self.TOOLS, "foxfire_permissions": {"allow_tools": ["read_file"]}})
        self.assertEqual(names(j), ["read_file"]); self.assertNotIn("foxfire_permissions", j); self.assertEqual(meta["tools_withheld"], 2)

    def test_disallowed_tool_is_stripped_even_when_the_engine_side_choice_permits_it(self):
        # the engine-side allowed_tools choice (Responses API, #2148) names write_file; the request-level permission does not allow it
        j, _ = rw({"model": "x", "tools": self.TOOLS, "tool_choice": {"type": "allowed_tools", "mode": "auto", "tools": [{"type": "function", "name": "write_file"}, {"type": "function", "name": "read_file"}]},
                   "foxfire_permissions": {"allow_tools": ["read_file"]}})
        self.assertEqual(names(j), ["read_file"])
        j, _ = rw({"model": "x", "tools": self.TOOLS, "tool_choice": {"type": "function", "function": {"name": "bash"}}, "foxfire_permissions": {"allow_tools": ["read_file"]}})
        self.assertEqual(names(j), ["read_file"])

    def test_nothing_left_removes_tools_and_tool_choice(self):
        j, _ = rw({"model": "x", "tools": self.TOOLS, "tool_choice": "required", "foxfire_permissions": {"allow_tools": ["nope"]}})
        self.assertNotIn("tools", j); self.assertNotIn("tool_choice", j)

    def test_ask_only_keeps_x_readonly_true_only(self):
        j, _ = rw({"model": "x", "tools": self.TOOLS, "foxfire_permissions": {"mode": "ask_only"}})
        self.assertEqual(names(j), ["read_file"])

    def test_without_permissions_tools_and_tool_choice_pass_unchanged(self):
        src = {"model": "x", "tools": self.TOOLS, "tool_choice": {"type": "allowed_tools", "mode": "auto", "tools": [{"type": "function", "name": "bash"}]}}
        b, _ = cp.rewrite(json.dumps(src).encode(), LEG, ENG)
        self.assertEqual(json.loads(b), src)

    def test_legacy_model_is_renamed_and_non_json_passes(self):
        j, _ = rw({"model": "inkling-2-mini"}); self.assertEqual(j["model"], ENG)
        b, _ = cp.rewrite(b"not json", LEG, ENG); self.assertEqual(b, b"not json")


class Live(unittest.IsolatedAsyncioTestCase):
    async def test_upstream_never_receives_a_withheld_tool(self):
        seen = {}

        async def upstream(r, w):
            raw = await r.readuntil(b"\r\n\r\n"); hdr = {}
            for l in raw.decode("latin-1").split("\r\n")[1:]:
                if ":" in l:
                    k, v = l.split(":", 1); hdr[k.strip().lower()] = v.strip()
            seen["body"] = json.loads(await r.readexactly(int(hdr["content-length"])))
            w.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}"); await w.drain(); w.close()
        us = await asyncio.start_server(upstream, "127.0.0.1", 0); uport = us.sockets[0].getsockname()[1]
        cp.A = argparse.Namespace(upstream=f"127.0.0.1:{uport}", legacy_set=LEG, engine_model=ENG, telemetry="", max_body_mib=4)
        ps = await asyncio.start_server(cp.handle, "127.0.0.1", 0); pport = ps.sockets[0].getsockname()[1]
        body = json.dumps({"model": "inkling-2-mini", "tools": Rewrite.TOOLS, "tool_choice": {"type": "allowed_tools", "mode": "auto", "tools": [{"type": "function", "name": "write_file"}]},
                           "foxfire_permissions": {"allow_tools": ["read_file"]}}).encode()
        r, w = await asyncio.open_connection("127.0.0.1", pport)
        w.write(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(body) + body); await w.drain()
        await asyncio.wait_for(r.read(-1), 10); w.close()
        ps.close(); us.close()
        self.assertEqual(names(seen["body"]), ["read_file"]); self.assertNotIn("foxfire_permissions", seen["body"]); self.assertEqual(seen["body"]["model"], ENG)


class Mode(unittest.TestCase):
    def test_compat_proxy_file_mode_is_unchanged(self):
        self.assertEqual(stat.S_IMODE(P.stat().st_mode), 0o644)


if __name__ == "__main__":
    unittest.main()
