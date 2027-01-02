# STARFIRE December 28 16:00 Pacific — GPU NO-GO
Window readiness checked at 16:03–16:07 PST. No service stop/start, routing change, candidate launch, GPU screening, promotion, privilege workaround or lease acquisition. Incumbent systemd MainPID 2659 and basalt child 3620159 unchanged across observations; engine health OK and loaded. Restoration not needed. Local OmniRoute probe endpoint 127.0.0.1:20128 refused connection; end-to-end inference not verified by this run.

## Fresh CPU evidence
- Pytest 464/464 in 46.85s (cpu.exit=0).
- Standalone watchdog 11/11 (watchdog.exit=0).
- Parent restoration supervisor scenarios 9/15 (supervisor.exit=1). The failing inference case returned FLAG_MISMATCH before reaching inference. The generic /proc substring match is ambiguous. With only a test-fixture change (explicit fake PID file and unique fake marker), in disposable copy, 15/15 passed (supervisor-identity-fixture.exit=0). See identity-fixture.patch; not applied to parent. This isolates an identity-selection problem, not proof of real privileged restoration. Production supervisor should bind to the actual systemd unit/cgroup and verify the running executable and parsed flag/value pairs, with no global substring fallback.

## Gates
- Independent privileged supervisor service LoadState=not-found, inactive. No authorization bypass.
- Recorded incumbent binary SHA256 14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b matched on disk. Live wrapper flags confirmed: max-running 16, slot-contexts 262144x16, max-context 262144, resident 35260, RAM pool 49152, NVFP4, FP8 indexer, DFlash2, spec 8, prefill 8192. Actual child /proc executable symlink not readable. Pack not readable; expected hash not reverified.
- Existing screening binary 048a54eaa5fb31b65da7995a31fbdbc447dff8eb31437eebad8b21b139dac5d2 matched prior receipt. Its derivation source /nix/store/qmd4dzkglf9g94rd8l56xsd1y8919l0i-source weights.cpp hash a8807df48b7c807374c64a44aeabf82d7e60fedf62d421ff6687bdd491f55167 differs from current recovered weights.cpp 1302dc47f68ac9ae9cb44a0e0e9a46db80ffc469b3c641ee8af64ecd691c587b. Pinned screening revision b25cb2d cannot be read as a tree in current nested repo. Full recovered linked build and default-off parity not proven.
- Analytical eligibility: B07/B10/S1/S3 only, B10 diagnostic only. S2/S4 require device measurement, AD1 requires integration/ABI verification and measurement. B01/B11/S5 excluded. No GPU admission granted, no lease acquired because preceding gates fail.

Preserve the incumbent; do not begin this GPU window on partial evidence.
