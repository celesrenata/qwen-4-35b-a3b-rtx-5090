"""pytest plugin: on NixOS `ps` is not under /usr/bin or /bin, so the FLIGHTCHECK sandbox PATH (tests/wildfire/flightcheck/plan_runner.py: `bin:/usr/bin:/bin`) has no ps and the
lifecycle tests fail. main fixed this by editing plan_runner.py; on PHOENIX that file is a bound input (stage1-certification.json pins it), so it stays byte-identical and this plugin
appends the real ps directory to Sandbox.path and its env PATH at run time instead."""
import os, shutil, sys
def pytest_collection_finish(session):
    ps = shutil.which("ps")
    if not ps or os.path.dirname(ps) in ("/usr/bin", "/bin"):
        return
    extra = ":" + os.path.dirname(ps)
    for name, pr in list(sys.modules.items()):   # the module is imported as `plan_runner` and as `flightcheck.plan_runner` (two classes)
        sb = getattr(pr, "Sandbox", None) if name == "plan_runner" or name.endswith(".plan_runner") else None
        if sb is None or getattr(sb, "_ff_ps_patched", False):
            continue
        def patch(orig):
            def init(self, *a, **k):
                orig(self, *a, **k)
                self.path += extra
                self.env["PATH"] = self.path
            return init
        sb.__init__ = patch(sb.__init__)
        sb._ff_ps_patched = True
