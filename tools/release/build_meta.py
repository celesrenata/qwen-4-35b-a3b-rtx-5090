#!/usr/bin/env python3
"""Write results/release/system.json, configuration.json and benchmark_manifest.json (hashes, job identities, timestamps) and the GPU ledger.
The system facts below were read live on esnixi on 2026-12-14 (raw output: results/release/local/system_raw.txt, not for publication) and are
sanitised here: no addresses, hostnames of other machines, credentials or private paths. Run from the repository root after build_release.py."""
import hashlib, json, pathlib, re, subprocess, datetime

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "results/release"
SSH = ["ssh", "-o", "ConnectTimeout=20", "root@192.168.133.3"]

system = {
    "measured_on": "2026-12-14", "host": "esnixi (a real, operating homelab workstation, not a dedicated benchmark rig)",
    "cpu": {"model": "AMD Ryzen 9 3900X 12-Core Processor", "cores": 12, "threads": 24, "sockets": 1, "numa_nodes": 1, "l3": "64 MiB (4 instances)",
            "cpufreq_driver": "amd-pstate-epp", "governor": "powersave", "cpufreq_max_mhz_reported": 5350.1, "cpufreq_min_mhz_reported": 644.6, "observed_idle_core_mhz": 4350,
            "cpu_overclock": "not determined: no overclock configuration was read or changed; cpufreq reports a 5350 MHz maximum and the observed idle clock was 4350 MHz"},
    "motherboard": {"vendor": "ASUSTeK COMPUTER INC.", "model": "ROG CROSSHAIR VIII DARK HERO", "revision": "Rev X.0x", "bios": "AMI 5002 (2025-01-13)"},
    "memory": {"capacity_gib": 128, "type": "DDR4", "modules": "4 x 32 GiB Corsair (CMK128GX4M4E3200C16 kit, rated DDR4-3200 C16)", "configured_speed_mts": 3533, "configured_voltage_v": 1.2,
               "channels": "dual channel (Ryzen 9 3900X), two modules per channel", "ecc": "none", "note": "configured above the kit's rated 3200 MT/s: the memory is overclocked or profile-tuned in BIOS; not changed by this work"},
    "gpu": {"vendor": "NVIDIA", "model": "GeForce RTX 5090", "board_vendor": "not read", "vbios": "98.02.2E.40.AF", "vram_mib": 32607, "compute_capability": "12.0", "power_limit_w": {"current": 575, "default": 575, "min": 400, "max": 575},
            "max_clocks_mhz": {"graphics": 3090, "memory": 14001}, "clock_configuration": "stock (applications clocks not set; persistence mode disabled)", "power_limit_status": "stock (575 W default)",
            "pcie": {"negotiated_under_load": "Gen4 x16 (observed during a 112K-token prefill; Gen1 x16 at idle)", "platform_max": "Gen4 (Ryzen 9 3900X / X570)", "link_gen_max_reported": 4},
            "bar1_aperture_mib": 256, "resizable_bar": "not active by nvidia-smi BAR1 total of 256 MiB", "numa": "single NUMA node (node 0, CPUs 0-23)", "display": "the GPU also drives the desktop display (Display Active: Enabled); desktop processes hold roughly 0.6 GiB",
            "idle_state": {"pstate": "P8", "temperature_c": 35.6, "power_w": 35.5, "memory_used_mib_without_engine": 937}},
    "storage": {"devices": "2 x WD_BLACK SN7100 4 TB NVMe", "root": "btrfs (zstd:3, noatime, discard=async) on nvme0n1p3, 2 TB", "model_pack_location": "root btrfs under /var/lib/foxfire/packs-candidates", "raid": "none (separate btrfs filesystems, no md RAID)",
                "swap": "2 x 32 GiB NVMe swap partitions, priority 100", "free_space": "201 GB free of 2 TB at measurement"},
    "software": {"os": "NixOS 27.05.20261201.c555305 (Axolotl)", "active_generation_at_inventory": "493 (F8-D default); the release generation is 494", "kernel": "Linux 7.3.7 PREEMPT_DYNAMIC", "nvidia_driver": "620.85.02", "cuda_driver_api": "13.5",
                 "cuda_toolkit_engine_build": "13.5 (nvcc 13.5.37, cuda13.5 cudart/nvrtc/cublas 13.10, cccl 13.3.5)", "compiler": "gcc 16.2.0", "python_serve_env": "python 3.14.10 (rooted measured serve interpreter)",
                 "basalt_upstream_source": "c696074aa19b348df8efcdf2ce5da31f3a61293e (Basalt 0.7.2 sources)", "foxfire_flake_commit": "a6eb1f8 (phoenix2 branch: basalt-phx-fp8h)", "foxfire_repo_main_commit_at_benchmark": "28b6c7e9959ddcfc309f4563e35d40d0316bcec8",
                 "patch_set": "crownRc2 patch list + patches/phoenix/fp8-budget + patches/phoenix/h-own, applied to the upstream 0.7.2 sources (flake attribute basalt-phx-fp8h)",
                 "omniroute": "v16.3.1 (local), one vllm provider connection shared by both model aliases"},
    "state_before_benchmark": {"uptime": "3 days 8 h", "mem_total_mib": 128704, "mem_available_mib_before": 101611, "swap_total_mib": 65535, "swap_used_mib_before": 3879,
                               "virtual_machines": "one Windows guest (qemu-system-x86_64, 6 vCPUs, 8 GiB, running since 2026-12-10, about 8.3 GiB resident): left running and untouched",
                               "containers": "4 Docker containers running (3 MCP helper servers and an egress proxy / dnsmasq); k3s inactive", "other_gpu_consumers": "desktop session processes only (about 0.6 GiB); the FOXFIRE engine was stopped by gpuq for each job",
                               "background_workloads": "the benchmark ran beside the normal desktop session, the Windows guest and the containers; none were stopped or throttled",
                               "ambient_temperature": "not measured", "gpu_clocks_power": "stock; no clock, power-limit, memory or cooling changes were made"},
}
json.dump(system, open(OUT / "system.json", "w"), indent=1)

launcher = (OUT / "local/f8h_launcher.txt").read_text()
flags = re.findall(r"^\s+(--[a-z-]+(?: \S+)?)", launcher, flags=re.M)
cfg = {"profile": "f8h-hc16x256k", "nixos_module": "deploy/foxfire/nixos/foxfire.nix (esnixi/foxfire.nix in the flake repo, commit 9eed0db)",
       "engine": {"variant": "basalt-phx-fp8h", "store_path": "/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2", "sha256": "14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b"},
       "pack": {"name": "Qwen4-35B-A3B-NVFP4.basalt (R0M-KV)", "sha256": "713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c"},
       "image_input": "--vision dynamic (added after the release benchmark; see vision.json)", "environment": {k: "1" if k != "BASALT_QWEN4_AS04_GRAPH_MIB" else "0" for k in ("BASALT_QWEN4_PROMPT_WHOLE", "BASALT_QWEN4_NATIVE_WINDOW_ROWS", "BASALT_QWEN4_AS04_LANE1_WS", "BASALT_QWEN4_AS04_LANE1_VMM", "BASALT_QWEN4_AS04_SPEC_ROWS", "BASALT_QWEN4_AS04_GRAPH_MIB", "BASALT_QWEN4_OWN_MIN_RING")},
       "arguments_service": [f.strip() for f in flags],
       "deployment_only_arguments": ["--host", "--port", "--alias qwen4-35b-a3b", "--python <serve env>", "--health-loading 503 (readiness for the compatibility front; absent in the benchmark servers' qualified runs)"],
       "specification_reconciliation": "every environment variable and argument of the owner's specification is present with the same value; the installed profile adds only the deployment arguments above. BASALT_QSA_FP8_BUDGET_MULT=1 (present in the F8-D and rc2 profiles) was removed from the F8-H profiles because the qualified F8-H runs did not set it (it is a no-op at the value 1: the engine's banner shows the same 4096/2048 budgets with and without it)",
       "indexer": {"type": "E4M3 FP8 pooled indexer", "prefill_selection_budget_cells": 2048, "decode_verify_selection_budget_cells": 4096, "engine_line": "indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048"},
       "kv": {"main_attention_kv": "NVFP4", "tiering": "BASIN heterogeneous KV (hot 40,960 cells per layer = 3,600 MiB on the GPU, 49,152 MiB host pool)", "sessions": 16, "context_per_session": 262144, "aggregate_logical_tokens": 4194304},
       "drafter": {"name": "DFlash2", "speculative_window": 8, "draft_head": "40,282 listed tokens, 1,024 context rows (engine line)"}, "prefill_chunk": 8192, "gpu_reserve_mib": 128, "resident_routed_experts": 10240,
       "routed_expert_weights": "NVFP4", "expert_profile": "qwen4exp-40x256.prof from basalt-qwen4-upstream-ref-0.6.2"}
json.dump(cfg, open(OUT / "configuration.json", "w"), indent=1)

log = subprocess.run(SSH + ["cat /var/lib/foxfire/gpuq/runner.log"], capture_output=True, text=True).stdout
start = {}
jobs = []
for l in log.splitlines():
    m = re.match(r"(\S+) start (\S+) attempt", l)
    if m:
        start[m.group(2)] = m.group(1)
    m = re.match(r"(\S+) end (\S+) rc (\d+) -> (\S+)", l)
    if m and m.group(2) in start:
        jobs.append({"id": m.group(2), "start": start[m.group(2)], "end": m.group(1), "state": m.group(4),
                     "seconds": (datetime.datetime.fromisoformat(m.group(1)) - datetime.datetime.fromisoformat(start[m.group(2)])).total_seconds()})
t0 = datetime.datetime.fromisoformat("2026-12-13T22:59:00-08:00")
t_rel = datetime.datetime.fromisoformat("2026-12-14T03:15:00-08:00")
camp = [j for j in jobs if datetime.datetime.fromisoformat(j["start"]) >= t0]
rel = [j for j in jobs if datetime.datetime.fromisoformat(j["start"]) >= t_rel]
ledger = {"campaign_since_2026-12-13T22:59": {"jobs": len(camp), "gpu_hours": round(sum(j["seconds"] for j in camp) / 3600, 2)}, "release_phase_since_2026-12-14T03:15": {"jobs": len(rel), "gpu_hours": round(sum(j["seconds"] for j in rel) / 3600, 2)}}
json.dump({"ledger": ledger, "release_jobs": rel}, open(OUT / "gpu_ledger.json", "w"), indent=1)

SRC_JOBS = {"native_decode.json": "20261214-031841-lv-rel_native", "speculative_decode.json": "20261214-031842-lv-rel_spec", "prefill.json": "20261214-031842-lv-rel_spec (+ nsys 20261214-031845-lv-rel_nsys)",
            "capacity.json": "20261214-031843-lv-rel_cap16, 20261214-031849-lv-rel_conc16, 20261214-035956-lv-rel_x2", "engineering.json": "20261214-031847-lv-rel_corpus_c6, 20261214-031848-lv-rel_corpus_c16, 20261214-031844-lv-rel_d3d4 (+ Layer 5 jobs 20261214-013051, 20261214-014515)",
            "retrieval.json": "20261214-031849-lv-rel_conc16, 20261214-035956-lv-rel_x2, 20261214-031844-lv-rel_d3d4", "telemetry_summary.json": "1 Hz telemetry of the corpus and decode jobs"}
files = {}
for p in sorted(list(OUT.glob("*.json")) + list((OUT / "raw").glob("*")) + [ROOT / "docs/release/GENERATED_TABLES.md"]):
    if p.is_file() and p.name != "benchmark_manifest.json":
        files[str(p.relative_to(ROOT))] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size, "source_job": SRC_JOBS.get(p.name, "")}
json.dump({"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "benchmark_date": "2026-12-14", "ledger": ledger, "files": files,
           "tools": ["tools/release/rel_bench.py", "tools/release/job_rel.sh", "tools/release/job_corpus.sh", "tools/phoenix/conc_probe.py", "tools/phoenix/jobs/job_conc.sh", "tools/crown/t2_taskdiff.py", "tools/release/build_release.py", "tools/release/omniroute_release_validate.py"]},
          open(OUT / "benchmark_manifest.json", "w"), indent=1)
print(ledger)
