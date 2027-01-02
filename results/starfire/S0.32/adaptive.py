from port import patch,B,D,M,V
def extend(p,*edits):
 s=(D/p).read_text()
 for a,b in edits:
  assert s.count(a)==1,(p,a)
  s=s.replace(a,b)
 (D/p).write_text(s)
extend('include/basalt/models/qwen4exp/decode/verify.hpp',
('    bool release_prompt_graph()', '''    bool has_shape(int r) const {
        const auto it=exec_bm_.find(bkey(r));
        const auto cm=commit_bm_.find(r);
        return it!=exec_bm_.end() && it->second && cm!=commit_bm_.end() && cm->second;
    }
    bool release_prompt_graph()'''))
patch('include/basalt/model/adapter.hpp',
('    virtual int window_rows_class(int rows)', '''    virtual bool adaptive_shapes() const { return false; }
    virtual double tail_loss(const float*,int) const { return 1.; }
    virtual int shape_trim(int,int,const double*,int) const { return 0; }
    virtual int window_rows_class(int rows)'''))
patch(M+'serve/qfn_session.hpp',
('    int window_rows_class(int rows)', '''    bool adaptive_shapes() const override;
    double tail_loss(const float*,int) const override;
    int shape_trim(int,int,const double*,int) const override;
    int window_rows_class(int rows)'''))
extend(M+'serve/qfn_session.cpp',
('int QfnSession::window_rows_class(int rows) const {','''bool QfnSession::adaptive_shapes() const {
    static const bool active=std::getenv("SF32_ADAPT")!=nullptr;
    return active && e_.df_on && e_.ver.zero_doorbell() && !e_.o.reproducible;
}
double QfnSession::tail_loss(const float* p,int n) const {
    double joint=1.;
    for (int i=0;i<n;++i) {
        if (!(p[i]>=0.f && p[i]<=1.f)) return 2.;
        joint *= p[i];
    }
    // Confidence in reaching this draft position, discounted by observed slot acceptance.
    return joint*(0.55+0.45*acc_);
}
int QfnSession::shape_trim(int total,int slots,const double* costs,int n) const {
    const bool hit=e_.ver.has_shape(total);
    static const int mode=std::atoi(std::getenv("SF32_ADAPT"));
    static const bool trace=std::getenv("SF32_TRACE")!=nullptr;
    int pick=0;
    // Exact resident shapes win except for very weak tails in mode 2.
    if (!hit || mode==2) {
        const double limit=hit ? 0.09 : (slots>=8 ? 1.55 : slots>=4 ? 0.90 : 0.42);
        double loss=0;
        for (int d=1;d<=n;++d) {
            loss+=costs[d-1];
            if (loss>limit) break;
            if (e_.ver.has_shape(total-d)) { pick=d;break; }
        }
        // When neither shape is ready, consolidate new captures above the dense range.
        const int step=slots>=8 ? 4 : 2;
        const int trim=total%step;
        if (!hit && !pick && total>16 && trim>0 && trim<=n) {
            double sum=0;
            for(int j=0;j<trim;++j) sum+=costs[j];
            if(sum<=limit) pick=trim;
        }
    }
    if(trace) basalt::log::info("sf32","rows %d slots %d hit %d trim %d cached %d", total,slots,int(hit),pick,int(e_.ver.has_shape(total-pick)));
    return pick;
}

int QfnSession::window_rows_class(int rows) const {'''))
patch('src/program/serve/batch_round.cpp',
('        const int target = slot_session(act[0]).window_rows_class(total);','''        auto& planner=slot_session(act[group.front()]);
        if (group.size()>1 && planner.adaptive_shapes()) {
            // Each option removes a tail, never the anchor, prompt, grammar or lookup rows.
            // Keep a prefix of the removal order, then rebuild each changed slot once.
            size_t cut[3]={};
            double cost[3]={};
            int choices=0;
            for (;choices<3;++choices) {
                double best=1.01;
                size_t at=SIZE_MAX;
                for (size_t i:group) {
                    const auto& w=wins[i];
                    if (w.reading || w.from_sfx || w.from_grammar || !bs[(size_t)act[i]].pend.empty()) continue;
                    int dr=rows[i]-1;
                    for(int j=0;j<choices;++j) if(cut[j]==i) --dr;
                    if (dr<1 || dr>bs[(size_t)act[i]].n_dr) continue;
                    const double loss=slot_session(act[i]).tail_loss(w.chance,dr);
                    if(loss<best) { best=loss; at=i; }
                }
                if(at==SIZE_MAX) break;
                cut[choices]=at;cost[choices]=best;
            }
            const int count=planner.shape_trim(total,(int)group.size(),cost,choices);
            for (size_t i:group) {
                int want=rows[i];
                for(int j=0;j<count;++j) if(cut[j]==i) --want;
                if(want<rows[i]) {
                    slot_window_begin(act[i],wins[i],want);
                    rows[i]=wins[i].T;
                }
            }
            continue;
        }
        const int target = slot_session(act[0]).window_rows_class(total);'''))

