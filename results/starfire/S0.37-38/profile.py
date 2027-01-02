from pathlib import Path
f=Path("engine/src/models/qwen4exp/kernels/kv_stream.cu")
def put(a,b):
 s=f.read_text(); assert s.count(a)==1,a; f.write_text(s.replace(a,b))
put('__device__ void copy_misses(','''// S0.37 diagnostic build only. Sample one page per nonempty resolve.
__device__ __forceinline__ unsigned long long sf37_ns() {
    unsigned long long ns;
    asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(ns) :: "memory");
    return ns;
}
__device__ void copy_misses(''')
put('        const long long b = m.miss_block[k]', '''        const unsigned long long start = k == 0 ? sf37_ns() : 0;
        const long long b = m.miss_block[k]''')
put('dst[i] = src[i];\n        }','''dst[i] = src[i];
        }
        if (k == 0) {
            __syncthreads();
            if (threadIdx.x == 0) {
                const unsigned long long elapsed = sf37_ns() - start;
                // One writer per map, sequenced on the request's stream.
                auto* counter = reinterpret_cast<unsigned long long*>(m.ctl + 10);
                counter[0]++;
                counter[1] += elapsed;
                if (elapsed > counter[2]) counter[2] = elapsed;
            }
        }''')
put('    r.misses = u[0];','''    static_assert(kKvCtlInts >= 16);
    if (u[2]) basalt::log::info("basalt", "sf37: samples=%llu total_ns=%llu max_ns=%llu calls=%llu misses=%llu",
                                u[3], u[4], u[5], u[2], u[0]);
    r.misses = u[0];''')
