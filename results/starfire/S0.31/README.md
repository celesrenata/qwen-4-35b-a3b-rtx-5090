# STARFIRE S0.31 • 29 December 2026

Keep the original service. The fixedfour candidate is promising for cold concurrent traffic. It prewarms 30 graph shapes ranked on 381 pilot windows, trims only eligible draft rows in groups above 16, and keeps the prompt lane resident. Prewarming took 287 ms and 152 MiB. Ready-state free VRAM fell from 1241 to 857 MiB across the two full launches, including changes in desktop usage. There were no candidate evictions. The explicit cap of 48 in a separate unbucketed trial caused 161 evictions. The router packing experiment passed the screen but was not included in fixedfour.

Read METHOD.md for reproduction and boundaries, results.txt and matrix.csv for the measured matrix, and captures.csv for graph activity. Stock and candidate each saw 15,903,744 input tokens with identical request hashes and 217/217 exact output sequences. Pooled decode rose from 904.91 to 916.22 tokens/s. Excluding the first wave, pooled decode was 984.19 vs 986.10. Total submission-to-completion time rose from 709.57 to 712.09 s. Process loading took 5.86 vs 6.54 s. Mixed single-stream and eight-stream results argue against promoting globally.

At the fresh 256K x 16 cell, after the last admission, batch captures went from 55 to 1. Decode time dropped from 6.324 to 5.848 seconds, but total wall time was 190.866 vs 190.952 s. In the A-B-B-A 1K x 16 replay the first wave gained 36.6% in decode and 0.259 seconds from launch through completion. The second wave still includes some graph captures. The third-wave rates alone were about 2238 vs 2260 tokens/s. Two starts per arm cannot establish the long-run effect.

The 8192-prefill pressure trial matched all 68 sequences between arms. Changing prefill chunk size changed 44 of 68 outputs between the 4096 and 8192 runs. Both arms completed without allocation errors this time. The fixed prompt allocation removes the lane remap, but this does not prove a general OOM fix. This stress comparison reached 32K x 16, not the full ladder.

One 33m49s service window. See restored.txt and smoke.txt for the production executable hash, loaded service and live completion. No deployment.
