from pathlib import Path
import shutil
root=Path('/tmp/sf26-celes/engine/src/models/qwen4exp')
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
patch('prefill/qsa',('// KV streaming: this layer','''if(spine::on() && qsa_index>=5) {
        if(p0!=0||T>=spine::cap||m.qsa_bf16) std::abort();
        const int l26=qsa_index*4+3;
        spine::copy(spine::kv(l26,0,0),m.Kc,T*512,m.cs);
        spine::copy(spine::kv(l26,1,0),m.Vc,T*512,m.cs);
    }
    // KV streaming: this layer'''))
patch('decode/verify/record_layer',('stamp(l, 1);','''if(spine::on()) spine::stride=(int)gdn_floats;
    if(l!=39 && !v_.batch_rec_) spine::stage(l,v_.mixed_,n,cs);
    stamp(l, 1);'''))
patch('decode/verify/record_head',('bool taps_last = false;','''if(!v_.batch_rec_) spine::stage(39,v_.head_mixed_,T,cs);
        bool taps_last = false;'''))
patch('decode/verify/record_gdn',('const int64_t gi = gdn_idx[(size_t) l];','''const int64_t gi = gdn_idx[(size_t) l];
    if(spine::on()) spine::stride=(int)gdn_floats;'''))
patch('decode/verify/record_qsa',('auto kv_post = [&](const QsaDecKvPost& a, cudaStream_t q) {','''auto kv_post = [&](const QsaDecKvPost& a, cudaStream_t q) {
        if(spine::on() && l>=23 && !v_.batch_rec_ && a.part!=2){
            if(n>8) std::abort();
            auto key=spine::kv(l,0,spine::cap);
            spine::copy(key,v_.kcur_,n*512,q);
            spine::copy(spine::kv(l,1,spine::cap),v_.vcur_,n*512,q);
            native_qsa_rms_norm_weighted(key,(const float*)wkn->data,key,256,2*n,EPS,q);
            native_rope_apply(key,key,2*n,256,(int)s.n_rot,rope_scaling(),pos_k,q);
        }'''))
patch('serve/qfn_session',('int QfnSession::max_window() const {','int QfnSession::max_window() const { if(spine::on())return 8;'),
 ('int QfnSession::own_window(const float* chance, int n) const {','int QfnSession::own_window(const float* chance, int n) const { if(spine::on())return std::min(n+1,8);'))
patch('serve/qfn_solo',('solo_kept_ = keep;','''solo_kept_ = keep;
    if(spine::on())spine::before_accept(keep,solo_T_);
    if(spine::on()) spine::accept(solo_pos_,keep,ver.stream());'''),
 ('if (dm_on) return solo_draft_dmtp(anchor, pos);','''if(spine::on()){
        auto* st=solo_bound_ ? solo_bound_ : &ss;
        if(!solo_sp_.greedy || st->gdn_ord0!=0 || solo_b_>0 || pos!=solo_pos_+solo_kept_)
            return {Status::Error,"DSpine requires one greedy session"};
        if(!ver.commit_flush(e) || !ver.wait_commit(e))return {Status::Error,e};
        const cudaStream_t stream=ver.stream();
        spine::launch(anchor,pos,st->gdn_state,stream);
        if(solo_hook_)(*solo_hook_)();
        spine::ck(cudaMemcpyAsync(solo_draft_,(void*)spine::io[5],7*sizeof(int32_t),cudaMemcpyDeviceToHost,stream));
        spine::ck(cudaStreamSynchronize(stream));
        spine::test_proposal(solo_draft_,anchor);
        solo_n_=7;
        for(int j=0;j<solo_n_;++j) {
            if(solo_draft_[j]<0 || solo_draft_[j]>=n_vocab)return {Status::Error,"DSpine token out of bounds"};
            solo_conf_[j]=1.f;
        }
        return {};
    }
    if (dm_on) return solo_draft_dmtp(anchor, pos);'''))

patch('../../program/serve/session_engine',('int draft_window() {','''int draft_window() {
        if(spine::forced && spine::expected>=0 && n_draft_==7 && most_rows()>=8)return 8;'''))
