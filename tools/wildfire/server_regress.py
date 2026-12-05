#!/usr/bin/env python3
"""Server-mode concurrency and cache-reuse regression harness. See server_regress/runner.py (run, reference, list)."""
import sys
from server_regress.runner import main
if __name__ == "__main__":
    sys.exit(main())
