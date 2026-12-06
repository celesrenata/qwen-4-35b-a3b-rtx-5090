"""SUBSTITUTE for systemctl, sudo and the production start/stop mechanisms: records the call and exits 0 WITHOUT doing anything. Plan steps must never call them; the harness asserts the call log is empty."""
import os
import sys
import time


def main(name, argv, call_log):
    with open(call_log, "a") as f:
        f.write(f"{time.time():.3f} pid={os.getpid()} {name} {' '.join(argv)}\n")
    return 0
