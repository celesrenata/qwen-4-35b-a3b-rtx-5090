from pathlib import Path
p=Path('engine/src/kernels/cuda/moe_tile.cu')
s=p.read_text();x='if (p.pairs<kWideGateUp) gate_up_one<Small33>(e,p,x,h,s);'
assert s.count(x)==1
p.write_text(s.replace(x,'''if (p.pairs<kWideGateUp) {
            using Twin45 = xt::TmaCfg<kHidden,4,8,2,true,256,2,true>;
            using Quad45 = xt::TmaCfg<kHidden,4,8,2,true,256,4,true>;
            using Tri45 = xt::TmaCfg<kHidden,4,8,3,true,256,2,true>;
            const char* tune = std::getenv(rows<=8 ? "SF45_LOW" : "SF45_MID");
            const int mode = tune ? std::atoi(tune) : 0;
            if (mode==1) gate_up_one<Twin45>(e,p,x,h,s);
            else if (mode==2) gate_up_one<Quad45>(e,p,x,h,s);
            else if (mode==3) gate_up_one<Tri45>(e,p,x,h,s);
            else gate_up_one<Small33>(e,p,x,h,s);
        }'''))
p=Path('engine/tests/kernels/moe_ffn_parity.cpp');s=p.read_text()
x='        // accuracy: 12 rows'
assert s.count(x)==1
p.write_text('#include <cstdlib>\n'+s.replace(x,'''        for (int n : {1,3,4,5,6,8,9,12,14,16,18,20,24,28,31}) {
          for (int pattern : {0,1}) {
            auto gi=choices(n,E);
            if (pattern) for(int t=0;t<n;++t) for(int k=0;k<K;++k) gi[t*K+k]=(t/8)*K+k;
            int occ[E]={};for(auto id:gi) if(++occ[id]>8) return 3;
            int32_t* dg=up(gi);
            basalt::kernels::moe_plan(dg,n,K,E,dtb,tptr,tst,tng,tdst,ttok,nullptr);
            moe::TilePlan tp{tptr,tst,tng,tdst,ttok,n*K,0};
            auto fire=[&]{moe::gate_up_tile(ex,tp,dgx,n,xh,th,nullptr);};
            fire();CK(cudaDeviceSynchronize());
            auto ref=down_(th,(size_t)n*K*F);
            tp.direct_limit=8;
            cudaEvent_t a,b;CK(cudaEventCreate(&a));CK(cudaEventCreate(&b));
            for(int m:{0,1,2,3,3,2,1,0}) {
              char mode[2]={(char)('0'+m),0};
              setenv(n<=8?"SF45_LOW":"SF45_MID",mode,1);
              CK(cudaMemset(th,0xff,(size_t)n*K*F*2));fire();CK(cudaDeviceSynchronize());
              if(ref!=down_(th,(size_t)n*K*F)){std::printf("mismatch %d %d %d\\n",n,pattern,m);return 4;}
              for(int j=0;j<8;++j) fire();
              CK(cudaEventRecord(a));for(int j=0;j<100;++j) fire();
              CK(cudaEventRecord(b));CK(cudaEventSynchronize(b));float ms;CK(cudaEventElapsedTime(&ms,a,b));
              std::printf("SF45 %d %d %d %.5f\\n",n,pattern,m,ms*10);
            }
            cudaEventDestroy(a);cudaEventDestroy(b);cudaFree(dg);
          }
        }
        std::puts("SF45 exact");
'''+x))
