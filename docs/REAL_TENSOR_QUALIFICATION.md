# Real tensor qualification (IGNITION-01)

Script: `tools/quantize/real_tensor_qual.py`. Results: `results/ignition01/real_tensor_qualification.json`.
Source BF16 tensors: `Qwen/Qwen4-35B-A3B` @ `c06f0c19d9411aba77f8d5948f69ae825c7161cb`, fetched by bounded HTTP range requests
(77 MB total transferred, cached in git-ignored `work/range_cache`). NVFP4 tensors: local RadixArk checkpoint (rev 7d83fac3).
Sample: layers 0, 19, 39; experts 0, 1, 100, 255; gate, up and down (36 tensors; 24 distinct global scales).

| Result | Value |
|---|---|
| Plain RTN (ours) relative L2 vs BF16 | 0.0946 mean |
| RadixArk relative L2 vs BF16 | 0.0863 mean |
| Cosine, RTN / RadixArk | 0.99552 / 0.99626 |
| `weight_scale_2` equal to ours | 36/36 with the `recip` rule (amax * float32(1/2688)); 17/24 with the v0.48.0 source rule (amax / 2688) |
| Block-scale agreement RTN vs RadixArk | 29% mean; RadixArk median scale is 1.00 to 1.09 x RTN scale |
| RadixArk codes: decode then re-encode on its own grid | exact (decoded values equal) 36/36 |

Findings:
1. **RadixArk's routed experts are not plain max-calibrated RTN.** Their block scales are larger and their error is about 9% lower.
   Any policy that re-quantizes them from BF16 with RTN loses quality relative to R0. This supports the standing rule to preserve
   RadixArk codes and scales wherever a policy does not intentionally change them.
2. The producer's global-scale arithmetic differs by one ulp from the v0.48.0 tag source, consistent with RadixArk's ModelOpt commit
   (`56e8d564...`) not being a descendant of the tag (463 commits ahead, 11 behind, per the GitHub compare API).
3. The two Qwen revisions compared (`c06f0c1`, `849378c`) have identical safetensors index size and identical expert-0 bytes in
   shard 11; the full audit of config, tokenizer and all tensors is still pending.

Not done: attention, GDN, PLE and MTP-expert tensors; calibrated-quantizer reproduction (what produced RadixArk's scales is unknown);
the sample is 12 of the 10,240 experts.
