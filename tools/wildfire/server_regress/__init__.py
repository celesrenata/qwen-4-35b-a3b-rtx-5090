"""Server-mode concurrency and cache-reuse regression harness (OVERDRIVE phase 2 FEAT-002). Standard library only; CPU only.
client: HTTP client and server child process. scenarios: the gate cells. compare: token-exact comparison and the SHA-256 manifest.
workload: workload-identity assertions (a pure function). runner: the run and reference modes behind tools/wildfire/server_regress.py."""
