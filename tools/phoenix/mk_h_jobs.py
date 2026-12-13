#!/usr/bin/env python3
"""Write the PHOENIX profile H job wrappers (docs/phoenix/CAPACITY_PROFILE.md) into tools/phoenix/jobs/."""
import pathlib

R = ("ENG=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2 "
     "ESHA=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec")
PROF = "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof"
HX = ("--max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 20480 --kv-ram-pool-mib 49152 "
      "--vram-reserve-mib 128 --prefill 8192 --expert-profile " + PROF)
AF = ("BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 "
      "BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0")
J = pathlib.Path(__file__).resolve().parent / "jobs"
RUNNER = ". /var/lib/foxfire/phoenix/jobs/job_phx_run.sh\n"


def w(name, text):
    (J / ("job_h_" + name + ".sh")).write_text(text)


for name, kind, run in (("corpus_r1", "corpus", "r1"), ("corpus_r2", "corpus", "r2"), ("corpus_r3", "corpus", "r3"),
                        ("stream", "stream", "r1"), ("mt", "mt", "r1")):
    w(name, "# PHOENIX profile H " + name + "\nexport " + R + " " + AF + " ENGSEL=H KIND=" + kind + " TAGN=h SPEC=8 EXTRA=\"" + HX
      + "\" RUN=" + run + " PREFILL=\"\" LONG=\"\"\n" + RUNNER)
w("cap", "# PHOENIX profile H1 capacity at prefill 8192\nNAME=phx-h1-16x256k-pf8192\nSPEC=dflash8\nRES=20480\nPOOL=49152\n"
         "SLOTS=262144x16\nEXTRA_ARGS=\"--prefill 8192\"\n. /var/lib/foxfire/crown/cr15/jobs/job_cr15_cap.sh\n")
w("eq", "# PHOENIX profile H D3\nexport " + AF + "\nCR13_STEPS=eq TAG=eq-H NEW=rc2 NEW_EXTRA=\"--kv nvfp4 " + HX
        + "\" . /var/lib/foxfire/phoenix/jobs/job_phx_d.sh\n")
w("e4", "# PHOENIX profile H4 retrieval\nexport ARM=H KV=nvfp4 EXTRA=\"" + HX + "\" " + AF
        + "\n. /var/lib/foxfire/phoenix/jobs/job_e4_noise.sh\n")
print("written")
