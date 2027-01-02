# STARFIRE S0.27 | esnixi | 2026-12-29 Pacific

Keep DFlash2. Production restored and smoke-tested after a single 14m04s window. No persistent changes. Both drafters reproduced all 5278 greedy tokens over 42 measured sequences apiece. All seven log IDs were recovered. DSpine2 gains 7.7% against its fixed full-head control but trails DFlash2 by 13.9% overall.

| Input | DFlash2 tok/s | Tuned DSpine2 tok/s | Relative |
|---:|---:|---:|---:|
|1024|566.79|455.25|-19.7%|
|4096|501.31|413.35|-17.5%|
|16384|500.65|434.14|-13.3%|
|32768|532.36|478.43|-10.1%|
|65536|524.59|433.16|-17.4%|
|131072|467.15|421.75|-9.7%|
|262144|487.23|445.15|-8.6%|
|Pooled|509.80|438.96|-13.9%|

Full head fixed 407.50, full adaptive 433.55, reduced adaptive 438.96. Acceptance 48.4%, 62.7%, 61.9% respectively. The last difference in throughput is smaller than the spread between tuned passes (430.37 and 447.90). No isolated win claimed for vocabulary reduction. Short GPU traces show roughly 24 us preparation and 1552 to 1308 us graph time. Profile the graph next. The tuned run logged 31 prefill cache loans vs zero for DFlash2. Mean 256K request time rose from 8.503 to 8.818 seconds. At 256K retrieval decode won 507.85 vs 482.59, Python lost 483.93 vs 584.47, review lost 379.26 vs 420.36.
 
## Scope and method

RTX 5090 on esnixi. One greedy GEN stream with the production NVFP4 pack and KV, FP8 indexer, all 10,240 expert slots configured, prompt and suffix lookup off. Two warmups excluded per process. Basalt reports generation and prefill time separately in rounded milliseconds. Rates divide total tokens by summed time. Request seconds in results.txt are arithmetic means from local request submission to DONE, excluding startup. These are synthetic completions. No claim of multi-slot readiness, sampled parity or broad accuracy.

The 21 prompts are three per length (log ID and recent events, Python retry client, incident review). One stock greedy pass and two passes each for stock DFlash2 and tuned DSpine2, ascending then reversed, with up to 128 generated tokens per prompt. The two full-head controls ran once each. All used 8192-token prefill and a 263168-token test slot. The original 262144 cap rejected 262016 input plus 128 output due to the admission reserve. That incomplete run is archived as boundary.* and excluded. Production context remains 262144. retrieval.txt checks whether the initial ID occurs in each reference response. It does not grade the rest of the JSON.

## Implementation

The private executable retains the S0.26 startup graph capture and native C++ replay. An ordered CUDA stream dependency connects target commit and draft. read.cu unpacks committed paged NVFP4 K/V and reverses the Hadamard transform for five layers. Beyond 2048 positions it takes 1536 samples from older target index selections and preserves the recent 512. This bounds draft history, not target context. The drafter also consumes committed hidden rows and two recurrent states. The graph still copies results to the host per window.

The tuned FP8 proposal head uses 43008 first-pass rows built from DSpine core IDs and DFlash vocabulary with padding. It maps the 256 shortlisted IDs back into the full vocabulary. The maximum softmax over shortlisted scores drives Basalt window sizing. This is a confidence proxy. The target verifies proposals normally. Full controls keep 248320 rows and 1024 candidates. The reduced head and candidate count change together in the long tests.

On 28 short cases, traced full head reached 564.23 tok/s. Reduced fixed-confidence variants with 128, 256, 512, 1024 candidates reached 566.73, 570.94, 568.05, 562.46. Adaptive 256 reached 602.15. The tiled adaptive variant reached 589.60. Two untraced tuned passes gave 613.63 vs one stock DFlash2 run at 721.22. S0.26 FP8 measured 563.05 on this set. Treat traced timings as diagnostics. The 30 forced first windows include both warmups and cover every kept prefix from 0 through 7. Short reference files are from S0.26.

## Reproduction on esnixi

Use a private scratch directory /tmp/sf27-celes with engine/ copied from ../S0.14/base. Apply basalt-dspine2.patch with patch -p1 from engine/. Copy compile.sh to scratch and run there inside the same pure Nix derivation shell as S0.26. From the results copy run the CUDA build below.

    nice -n 10 nix-shell "$(nix-store -qd /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2)" --pure --run 'nvcc -O3 -arch=sm_120 --shared -Xcompiler -fPIC -I/tmp/sf27-celes/engine/include read.cu -o /tmp/sf27-celes/read.so' > /tmp/sf27-celes/read.log 2>&1; tail -6 /tmp/sf27-celes/read.log

Use S0.26's ref/ (Tencent/DSpine da98bf5396d4305a3b2c456ae23630db2edabd47), config.json and model.safetensors (tencent/Qwen4-35B-A3B-DSpine2-b8 a548885901d0483d8ccf015593de2b10b2169a0d), and a writable triton/ in scratch. binaries.txt identifies the built executables and weights. The patch alone requires graph26.py, its local imports, the compiled reader and the pinned environment. The test scripts expect a read-only inherited descriptor 8 for the S0.25 target pack, the host Nix paths, and the saved ladder.gz and short inputs. From a new writable results copy in an exclusive GPU window, as the test user, run bash run.sh with screen, tiles and ladder successively, then bash finals.sh main and bash controls.sh. Existing logs will be overwritten. The scripts do not manage production services. Optional IDs and prompt regeneration require host-specific model access.

Offline review uses python3 -B audit.py, python3 -B summary.py and python3 -B longreport.py target df tuned original conf. See audit.txt, results.txt, controls.txt, screen.txt and short.txt. Logs include warmups. See restored.txt and smoke.txt for production verification.

