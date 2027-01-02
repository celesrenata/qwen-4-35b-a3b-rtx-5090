from pathlib import Path
from difflib import unified_diff
patch=[]
def edit(name,*edits):
 p=Path('base64')/name
 src=p.read_text() if p.exists() else ''
 out=src
 for old,new in edits:
  assert out.count(old)==1,(name,old)
  out=out.replace(old,new)
 patch.extend(unified_diff(src.splitlines(True),out.splitlines(True),'a/'+name if src else '/dev/null','b/'+name))
edit('include/basalt/core/ff66.hpp',('',Path('ff66.hpp').read_text()))
a='    virtual bool full_draft_windows() const { return false; }'
edit('include/basalt/model/adapter.hpp',(a,a+'\n    virtual bool resident_df16() const { return false; }'))
q='src/models/qwen4exp/serve/qfn_session.'
a='    bool full_draft_windows() const override { return true; }'
edit(q+'hpp',(a,a+'''
    bool resident_df16() const override {
        return e_.df_on && !e_.dm_on && e_.o.batch == 16 && e_.S == 8 &&
               !solo_now() && e_.ver.zero_doorbell();
    }'''))
inc='#include "basalt/core/ff66.hpp"\n'
a='    const float threshold = e_.dm_on ? 0.65f * cum.th() : cum.th();'
edit(q+'cpp',('#include "qfn_session.hpp"',inc+'#include "qfn_session.hpp"'),(a,'''    // The DFlash2 block has already been computed. Use upstream's block
    // discount only for greedy resident C16 sessions.
    if (resident_df16() && last_sp_.greedy)
        return basalt::core::df16_window(chance, n, cap, cum.th());
'''+a))
a='        for (int over = total - target; over > 0; --over) {'
edit('src/program/serve/batch_round.cpp',('#include "basalt/core/diag.hpp"',inc+'#include "basalt/core/diag.hpp"'),(a,'''        // Keep the same captured graph. Prefer trimming the lowest joint
        // acceptance tail for pure DFlash2 groups, preserving every anchor.
        bool ranked = group.size() == 16 && slot_session(act[0]).resident_df16();
        if (ranked) {
            basalt::core::Df16Budget budget;
            int j = 0;
            for (const size_t i : group) {
                const auto& w = wins[i];
                const auto& sl = bs[(size_t) act[i]];
                if (w.reading || w.from_sfx || w.from_grammar || !sl.pend.empty() ||
                    (sl.guard && sl.guard->on()) || !slot_sampling[(size_t) act[i]].greedy ||
                    w.n_neural + 1 != rows[i] || !budget.add(j++, rows[i], w.chance)) {
                    ranked = false;
                    break;
                }
            }
            if (ranked && budget.trim(total - target)) {
                j = 0;
                for (const size_t i : group) want[i] = budget.width[j++];
            } else ranked = false;
        }
        for (int over = ranked ? 0 : total - target; over > 0; --over) {'''))
Path('performance.patch').write_text(''.join(patch))
