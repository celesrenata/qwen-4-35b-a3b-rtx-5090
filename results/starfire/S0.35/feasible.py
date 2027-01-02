from pathlib import Path
base=Path('/tmp/sf33-celes')
file='src/program/serve/batch_round.cpp'
s=(base/'gdn34'/file).read_text()
old='''                for (int k = 0; k < std::min(sl.n_dr, most - 1); ++k) joint[(size_t) i].push_back(all *= bpolicy->chance_rate(sl.dprob[k]));'''
assert s.count(old)==1
new='''                // Price only the prefix slot_window_begin can use. No changes to
                // forced reads, suffix/grammar proposals or tree windows.
                static const bool feasible = std::getenv("SF35_FEASIBLE") != nullptr;
                int usable = std::min(sl.n_dr, most - 1);
                const int b = slots_in[(size_t) i];
                if (feasible && usable > 0 && sl.pend.empty() && !sl.sfx && sl.dprob[0] <= 1.5f && !sl.guard) {
                    auto& session = slot_session(b);
                    const int own = session.own_window(sl.dprob, sl.n_dr);
                    const int lim = session.window_limit(sl.p);
                    if (own > 0) usable = std::min(usable, own - 1);
                    if (lim > 0) usable = std::min(usable, lim - 1);
                    if (sl.max_new > 0) usable = (int) std::max<int64_t>(0, std::min<int64_t>(usable, sl.max_new - sl.produced - 1));
                    usable = (int) std::max<int64_t>(0, std::min<int64_t>(usable, slot_context(b) - sl.p - 1));
                }
                for (int k = 0; k < usable; ++k) joint[(size_t) i].push_back(all *= bpolicy->chance_rate(sl.dprob[k]));'''
(base/'engine'/file).write_text(s.replace(old,new))
