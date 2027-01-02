from pathlib import Path
def change(path,a,b):
 p=Path("engine/"+path)
 s=p.read_text()
 assert s.count(a)==1
 p.write_text(s.replace(a,b))
change("include/basalt/models/qwen4exp/prefill/prefill.hpp","    std::function<bool(const float* R_rows,", "    bool on_chunk_needs_rows = true; // FOXFIRE 49, conservative default for other readers\n    std::function<bool(const float* R_rows,")
q="src/models/qwen4exp/serve/qfn_read.cpp"
change(q,"    head.on_chunk = on_chunk;", """    head.on_chunk = on_chunk;
    const char* skip = std::getenv("FF49_SKIP_WIDEN");
    head.on_chunk_needs_rows = !(skip && skip[0]=='1' && !skip[1] &&
        !rt_.multi_gpu && !rt_.mtp_on && rt_.df_on && !rt_.dm_on);""")
change(q,"    head.on_chunk = nullptr;","    head.on_chunk_needs_rows = true;\n    head.on_chunk = nullptr;")
h="src/models/qwen4exp/prefill/handoff.cpp"
change(h,'#include <future>','#include <future>\n#include <cstdio>')
change(h,"    if (owner.next_ != nullptr || owner.on_chunk) r_widen(m.Rb, T * D, m.cs);","""    if (owner.next_ != nullptr || (owner.on_chunk && (owner.on_chunk_needs_rows || owner.keep_last_))) {
        r_widen(m.Rb, T * D, m.cs);
    } else if (owner.on_chunk) {
        static thread_local bool noted = false;
        if (!noted) { std::fprintf(stderr, "FF49 skipped unused R widening\\n"); noted = true; }
    }""")
