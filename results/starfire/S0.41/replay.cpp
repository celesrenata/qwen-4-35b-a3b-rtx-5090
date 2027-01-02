#include <bits/stdc++.h>
using namespace std;
int main(){
 cout<<"k,seed,insert,hit,fills,rounds,measured\n";
 for(int k:{16,64,128,256}){
 vector<vector<vector<int>>> traces;
 long observed=0;
 for(int l=0;l<10;l++)for(int s=0;s<(k==256?1:4);s++){
  ifstream f("../S0.39-40/trace"+to_string(k)+"/s"+to_string(s)+"-l"+to_string(l)+".pages",ios::binary);
  uint32_t hdr[16]; assert(f.read((char*)hdr,64)&&!hdr[3]); observed+=hdr[4];assert(!hdr[5]);
  auto &tr=traces.emplace_back();
  for(unsigned e=0;e<hdr[0];e++){
   uint64_t buf[3084];assert(f.read((char*)buf,sizeof buf)); auto &req=tr.emplace_back();
   for(int i=0;i<1028;i++)for(auto b=buf[i];b;b&=b-1)req.push_back(i*64+__builtin_ctzll(b));
   assert(req.size()<=10240);
  }
  assert(f.peek()==EOF);
 }
 for(int seed=0;seed<4;seed++)for(int ins=0;ins<=1;ins++)for(int hit=1;hit<=4;hit++){
  long fills=0,rounds=0; mt19937 gen(seed);
  for(auto &tr:traces){
   constexpr int N=10240;
   vector<int> loc(65792,-1),page(N,-1),stamp(N,-1),ref(N);
   int hand=0,e=0;
   for(auto req:tr){
    if(seed)shuffle(req.begin(),req.end(),gen);
    vector<int> misses; ++e;
    for(int p:req){
     int j=loc[p];
     if(j<0)misses.push_back(p);
     else {stamp[j]=e;ref[j]=hit;}
    }
    fills+=misses.size();int scans=0;
    for(int p:misses){
     for(;;){
      int j=hand;hand=(hand+1)%N; ++scans;assert(scans<=(hit+1)*N);
      if(stamp[j]==e)continue;
      if(ref[j]){--ref[j];continue;}
      if(page[j]>=0)loc[page[j]]=-1;
      loc[p]=j;page[j]=p;stamp[j]=e;ref[j]=ins;break;
     }
    }
    rounds+=(scans+1023)/1024;
    for(int p:req)assert(loc[p]>=0&&page[loc[p]]==p);
   }
  }
  cout<<k<<','<<seed<<','<<ins<<','<<hit<<','<<fills<<','<<rounds<<','<<observed<<endl;
 }
 }
}
