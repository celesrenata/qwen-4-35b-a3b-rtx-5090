"""pytest plugin for detection only: writes the running node id to $FF_CURRENT so tools/infra/port_poll.py can attribute listening ports."""
import os
def pytest_runtest_logstart(nodeid, location):
    open(os.environ["FF_CURRENT"], "w").write(nodeid)
def pytest_runtest_logfinish(nodeid, location):
    open(os.environ["FF_CURRENT"], "w").write("")
