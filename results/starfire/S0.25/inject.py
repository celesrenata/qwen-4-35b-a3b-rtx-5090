from pathlib import Path
import shutil
p=Path('/tmp/sf25-celes/engine/src/models/qwen4exp/prefill')
shutil.copyfile('capture.hpp',p/'capture.hpp')
for name in ['layer','gdn','qsa']:
 f=p/(name+'.cpp')
 s=(Path('../S0.14/base/src/models/qwen4exp/prefill')/f.name).read_text()
 def change(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if name=='layer':
  change('float* mixed32 = tap < 0 ? nullptr : m.mixed;', '''const bool take = half==0 && sf25_capture(p0,T) &&
            (l==20 || l==24 || l==28 || l==32 || l==36 || l==34 || l==38);
        float* mixed32 = tap < 0 && !take ? nullptr : m.mixed;''')
  change('if (tap >= 0) {   // the chunk', '''if (take) sf25_write("mix",l,m.mixed+(T-3)*N,3*N,m.cs);
        if (tap >= 0) {   // the chunk''')
  change('if (l + 1 == LE && owner.df_taps_ != nullptr)\n        for (size_t k = 0; k < owner.df_layers_.size(); ++k)\n            if (owner.df_layers_[k] + 1 == LE) {\n                const int64_t nt = owner.dflash2_tap_rows(T);','''const bool cap=sf25_capture(p0,T) && l==39;
    if (l + 1 == LE && (cap || owner.df_taps_ != nullptr))
        for (size_t k = 0; k < (cap ? 1 : owner.df_layers_.size()); ++k)
            if (cap || owner.df_layers_[k] + 1 == LE) {
                const int64_t nt = cap ? T : owner.dflash2_tap_rows(T);''')
  change('cudaMemcpy2DAsync(owner.df_taps_ + (size_t) k * N,','''if (cap) sf25_write("head",l,mx+(nt-1)*N,N,m.cs);
                        else cudaMemcpy2DAsync(owner.df_taps_ + (size_t) k * N,''')
 elif name=='gdn':
  change('++gdn_index;', '''const int l=gdn_index+gdn_index/3; if (sf25_capture(p0,T) && (l==34 || l==38))
        sf25_write("state",l,state,32*128*128,m.cs);
    ++gdn_index;''')
 else:
  change('// KV streaming: this layer', '''const int l=qsa_index*4+3; if(sf25_capture(p0,T) && l>=23){
        if (m.qsa_bf16) std::abort();
        sf25_write("key",l,m.Kc,T*512,m.cs);
        sf25_write("value",l,m.Vc,T*512,m.cs);
    }
    // KV streaming: this layer''')
 f.write_text('#include "capture.hpp"\n'+s)
