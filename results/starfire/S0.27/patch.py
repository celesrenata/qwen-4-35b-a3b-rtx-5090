from pathlib import Path
import shutil
root=Path('/tmp/sf27-celes/engine/src/models/qwen4exp')
if Path('spine.hpp').read_text()!=(root/'spine.hpp').read_text() if (root/'spine.hpp').exists() else True:shutil.copyfile('spine.hpp',root/'spine.hpp')
def patch(name,*changes):
 path=Path(name+'.cpp')
 s=(Path('../S0.14/base/src/models/qwen4exp')/path).read_text()
 for a,b in changes:
  assert s.count(a)==1,(name,a,s.count(a))
  s=s.replace(a,b)
 import os
 prefix=os.path.relpath(root/'spine.hpp',(root/path).parent)
 f=root/path
 new='#include "'+prefix+'"\n'+s
 if new!=f.read_text():f.write_text(new)
patch('flags',('o.drafter != "mtp"','o.drafter != "dspine2" && o.drafter != "mtp"'),('--drafter: mtp, dflash2 or dmtp','--drafter: mtp, dflash2, dspine2 or dmtp'))
patch('cli/options',('const bool no_spec = o.serve && o.spec < 2;', '''if(o.drafter=="dspine2"){
        if(!o.serve || !o.greedy || o.batch>1 || o.spec!=8 || o.short_read!=0 || !std::getenv("SF26_PYLIB")){
            std::fprintf(stderr,"DSpine2 requires configured single-slot greedy serve, spec 8, short-read 0\\n");std::exit(2);
        }
        spine::init();
        o.suffix_draft=0;
        o.mtp.clear(); o.dflash2.clear();
        return true; // suppress built-in weight loading, retain eight-row verifier
    }
    const bool no_spec = o.serve && o.spec < 2;'''))
patch('prefill/layer',('float* mixed32 = tap < 0 ? nullptr : m.mixed;', '''const bool tap26 = spine::on() && half==0 && spine::plane(l)>=0 && l!=39;
        float* mixed32 = tap < 0 && !tap26 ? nullptr : m.mixed;'''),
 ('if (tap >= 0) {   // the chunk','''if (tap26) spine::prompt(l,m.mixed,T,p0,m.cs);
        if (tap >= 0) {   // the chunk'''))
patch('prefill/qsa')
patch('decode/verify/record_layer',('stamp(l, 1);','''if(spine::on()) spine::stride=(int)gdn_floats;
    if(l!=39 && !v_.batch_rec_) spine::stage(l,v_.mixed_,n,cs);
    stamp(l, 1);'''))
patch('decode/verify/record_head',('bool taps_last = false;','''if(!v_.batch_rec_) spine::stage(39,v_.head_mixed_,T,cs);
        bool taps_last = false;'''))
patch('decode/verify/record_gdn',('const int64_t gi = gdn_idx[(size_t) l];','''const int64_t gi = gdn_idx[(size_t) l];
    if(spine::on()) spine::stride=(int)gdn_floats;'''))
patch('decode/verify/record_qsa',('stamp(l, 11);\n    // KV streaming:', '''spine::selection(l,n,v_.cap_,s.page_size,v_.sel_,cs);
    stamp(l, 11);
    // KV streaming:'''))
patch('serve/qfn_session',('int QfnSession::max_window() const {','int QfnSession::max_window() const { if(spine::on())return 8;'),
 ('int QfnSession::own_window(const float* chance, int n) const {','int QfnSession::own_window(const float* chance, int n) const { if(spine::on())return std::min(n+1,8);'))
patch('serve/qfn_solo',('solo_kept_ = keep;','''solo_kept_ = keep;
    if(spine::on())spine::before_accept(keep,solo_T_);
    if(spine::on()) spine::accept(solo_pos_,keep,ver.stream());'''),
 ('if (dm_on) return solo_draft_dmtp(anchor, pos);','''if(spine::on()){
        auto* st=solo_bound_ ? solo_bound_ : &ss;
        if(!solo_sp_.greedy || st->gdn_ord0!=0 || solo_b_>0 || pos!=solo_pos_+solo_kept_)
            return {Status::Error,"DSpine requires one greedy session"};
        if(!ver.commit_flush(e))return {Status::Error,e};
        ver.spine_order();
        const cudaStream_t stream=ver.stream();
        spine::timing(0,stream);
        spine::launch(anchor,pos,st,stream);
        if(solo_hook_)(*solo_hook_)();
        int32_t result[15];
        spine::ck(cudaMemcpyAsync(result,(void*)spine::io[5],sizeof(result),cudaMemcpyDeviceToHost,stream));
        spine::ck(cudaStreamSynchronize(stream));
        spine::timing(2,stream);
        if(result[7]!=0)return {Status::Error,"invalid selected target page"};
        std::copy(result,result+7,solo_draft_);
        spine::test_proposal(solo_draft_,anchor);
        solo_n_=7;
        for(int j=0;j<solo_n_;++j) {
            if(solo_draft_[j]<0 || solo_draft_[j]>=n_vocab)return {Status::Error,"DSpine token out of bounds"};
            solo_conf_[j]=1.f;
            if(spine::adaptive && !spine::forced)std::memcpy(solo_conf_+j,result+8+j,4);
        }
        return {};
    }
    if (dm_on) return solo_draft_dmtp(anchor, pos);'''))

patch('../../program/serve/session_engine',('int draft_window() {','''int draft_window() {
        if(spine::forced && spine::expected>=0 && n_draft_==7 && most_rows()>=8)return 8;'''))

f=root.parents[2]/'include/basalt/models/qwen4exp/decode/verify.hpp'
orig=Path('../S0.14/base/include/basalt/models/qwen4exp/decode/verify.hpp').read_text()
new=orig.replace('bool wait_commit(std::string& err);','bool wait_commit(std::string& err);\n    void spine_order(){ order_after_commit(false); }')
assert new!=orig
if f.read_text()!=new:f.write_text(new)
