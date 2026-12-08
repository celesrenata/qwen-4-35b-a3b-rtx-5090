"""pytest plugin: on NixOS `ps` is not under /usr/bin or /bin, so the FLIGHTCHECK sandbox PATH (tests/wildfire/flightcheck/plan_runner.py: `bin:/usr/bin:/bin`) has no ps and the
lifecycle tests fail. main fixed this by editing plan_runner.py; on PHOENIX that file is a bound input (stage1-certification.json pins it), so it stays byte-identical and this plugin
appends the real ps directory to Sandbox.path and its env PATH at run time instead."""
import os, shutil, sys
def pytest_collection_finish(session):
    pr = sys.modules.get("plan_runner")
    ps = shutil.which("ps")
    if pr is None or not ps or os.path.dirname(ps) in ("/usr/bin", "/bin") or getattr(pr.Sandbox, "_ff_ps_patched", False):
        return
    orig, extra = pr.Sandbox.__init__, ":" + os.path.dirname(ps)
    def init(self, *a, **k):
        orig(self, *a, **k)
        self.path += extra
        self.env["PATH"] = self.path
    pr.Sandbox.__init__ = init
    pr.Sandbox._ff_ps_patched = True
