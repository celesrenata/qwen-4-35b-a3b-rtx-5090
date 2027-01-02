
#include <cstdio>
#include <cstring>
#include <cassert>
#include <string>
#include <vector>
#include <cstdarg>
#include "basalt/models/qwen4exp/kernels/qsa_watch.hpp"
std::vector<std::string> lines;
namespace basalt::log {
void raw(const char* fmt,...) {
 char b[512]; va_list a; va_start(a,fmt); int n=vsnprintf(b,sizeof b,fmt,a); va_end(a);
 assert(n>0 && n<int(sizeof b)); lines.emplace_back(b);
}
}
namespace basalt::kernels {
struct QsaWatchOut {
    float watch_score;   ///< the watched block's score of this row, as the scorer wrote it
    float cut_score;     ///< the lowest full-block score among the selected cells' blocks
    int32_t rank;        ///< completed blocks ranked ahead of the watched block
    int32_t tied_below;  ///< equal-score blocks at a lower index (the tie rule ranks them ahead)
    int32_t sel_blocks;  ///< distinct full blocks among the selected cells
    int32_t watch_sel;   ///< 1 when the watched block's cells are among the selection
    int32_t n_bid;       ///< the row's completed blocks
    int32_t n_kv;        ///< the row's cached cells
    int32_t width;       ///< the row's selection width in cells
    int32_t pos;         ///< the row's position
    int32_t layer;       ///< the QSA layer's index in the model
    int32_t row;         ///< the row's index within the call
};

inline constexpr int64_t kQsaWatchPrefillSlot = 256;
constexpr int WATCH_ROWS = kQsaWatchPrefillSlot + 1, WATCH_LAYERS = 64, WATCH_SLOTS = WATCH_ROWS * WATCH_LAYERS;

struct WatchState {
    QsaWatchOut* host = nullptr;   // mapped pinned: the device writes, the host reads after the window's sync
    QsaWatchOut* dev = nullptr;
    int64_t block = -1;
    bool verbose = false;          // BASALT_QSA_WATCH_SCORES=1: every row, not the last one per layer
};

WatchState& watch_state() {
    static WatchState w;
    return w;
}

void qsa_watch_flush_prompt() {
    WatchState& w = watch_state();
    if (!w.host) return;
    for (int l = 0; l < WATCH_LAYERS; ++l) {
        QsaWatchOut& o = w.host[l * WATCH_ROWS + kQsaWatchPrefillSlot];
        if (o.n_kv > 0)
            basalt::log::raw("basalt qsa watch: prefill l%d pos %d/%d rank %d tie %d of %d blocks, "
                             "width %d cells, score %.6g cut %.6g, sel %d (%d blocks)\n",
                             l, o.pos, o.n_kv, o.rank, o.tied_below, o.n_bid, o.width,
                             (double) o.watch_score, (double) o.cut_score, o.watch_sel, o.sel_blocks);
        o = {};
    }
}

void qsa_watch_flush(int rows, const char* tag, const int* slots) {
    static unsigned long long windows = 0;
    WatchState& w = watch_state();
    if (!w.host || rows <= 0 || rows > kQsaWatchPrefillSlot) return;
    ++windows;
    for (int l = 0; l < WATCH_LAYERS; ++l) {
        QsaWatchOut* base = w.host + l * WATCH_ROWS;
        for (int r = 0; r < rows; ++r) {
            const QsaWatchOut& o = base[r];
            if (o.n_kv <= 0 || !qsa_watch_emit(r, rows, slots, w.verbose)) continue;
            basalt::log::raw("basalt qsa watch: %s w%llu l%d r%d pos %d/%d rank %d tie %d of %d blocks, "
                             "width %d cells, score %.6g cut %.6g, sel %d (%d blocks) slot %d\n",
                             tag, windows, l, r, o.pos, o.n_kv, o.rank, o.tied_below, o.n_bid,
                             o.width, (double) o.watch_score, (double) o.cut_score, o.watch_sel, o.sel_blocks,
                             slots ? slots[r] : -1);
        }
        // Include graph padding, but never touch the prompt writer's row.
        std::memset(base, 0, kQsaWatchPrefillSlot * sizeof(*base));
    }
}
}  // namespace basalt::kernels

using namespace basalt::kernels;
int main(){
 auto& w=watch_state();
 qsa_watch_flush_prompt();qsa_watch_flush(1,"off",nullptr);assert(lines.empty());
 std::vector<QsaWatchOut> fake(WATCH_SLOTS);w.host=fake.data();
 int slots[]={9,9,0,7,7,7};
 for(int l=0;l<64;++l){
  auto* a=w.host+l*WATCH_ROWS;
  for(int i=0;i<WATCH_ROWS;++i)a[i].n_kv=1;
  a[0].n_kv=0;
 }
 qsa_watch_flush(6,"batch",slots);
 assert(lines.size()==192);
 for(int i=0;i<192;i++)assert(lines[i].find((i%3==0?"slot 9\n":i%3==1?"slot 0\n":"slot 7\n"))!=std::string::npos);
 for(int i=0;i<WATCH_SLOTS;++i)assert(fake[i].n_kv==(i%WATCH_ROWS==256));
 qsa_watch_flush_prompt();assert(lines.size()==256);
 qsa_watch_flush_prompt();qsa_watch_flush(6,"batch",slots);assert(lines.size()==256);
 for(auto& o:fake)o.n_kv=2;
 qsa_watch_flush_prompt();assert(lines.size()==320);
 for(int i=0;i<WATCH_SLOTS;++i)assert(fake[i].n_kv==(i%WATCH_ROWS==256?0:2));
 qsa_watch_flush(256,"verify",nullptr);assert(lines.size()==384);
 for(auto& o:fake)assert(!o.n_kv);
 lines.clear();w.verbose=true;
 for(int i=0;i<256;i++)fake[i].n_kv=3;
 qsa_watch_flush(0,"bad",nullptr);qsa_watch_flush(257,"bad",nullptr);assert(lines.empty());
 qsa_watch_flush(256,"verify",nullptr);assert(lines.size()==256);
 puts("PASS 64 layers, 3 slots, gaps, masked padding, prompt and decode isolation, double flush, disabled, verbose and bounds");
}
