"""Compile the actual graph trim block against synthetic server state."""
from pathlib import Path
import subprocess as sp, tempfile
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    name='src/program/serve/batch_round.cpp'
    path=tmp/name
    path.parent.mkdir(parents=True)
    path.write_bytes((Path('base64')/name).read_bytes())
    patch=Path('performance.patch').read_text().split('--- a/'+name)[1]
    sp.run(['patch','-p1','--batch'],cwd=tmp,input='--- a/'+name+patch,text=True,check=True)
    text=path.read_text().split('        std::vector<int> want(rows);')[1].split('        for (const size_t i : group)\n            if (want[i] < rows[i])')[0]
    src='''
#include "ff66.hpp"
#include <vector>
#include <cassert>
#include <numeric>
#include <algorithm>
#include <cstdint>
struct Guard { bool on()const{return true;} };
struct B {std::vector<int> pend; Guard *guard=nullptr;};
struct W {bool reading=false,from_sfx=false,from_grammar=false; int n_neural=3; float chance[7]={1,1,1,1,1,1,1};};
struct S {bool greedy=true;};
struct Session {bool enabled;bool resident_df16()const{return enabled;}};
int main(){
 for(int k=0;k<13;++k) {
  auto slot_session=[&](int){return Session{k!=1};};
  std::vector<size_t> group(16);
  std::iota(group.begin(),group.end(),0);
  std::rotate(group.begin(),group.begin()+7,group.end());
  std::vector<int> act(16),rows(16,4);
  std::iota(act.rbegin(),act.rend(),0);
  rows[0]=8; rows[1]=1;
  W wins[16]; wins[0].n_neural=7; wins[1].n_neural=0; wins[2].chance[2]=.55f;
  B bs[16]; S slot_sampling[16]; Guard g;
  switch(k){
   case 2:wins[3].reading=true;break;
   case 3:wins[3].from_sfx=true;break;
   case 4:wins[3].from_grammar=true;break;
   case 5:bs[act[3]].pend.push_back(1);break;
   case 6:bs[act[3]].guard=&g;break;
   case 7:slot_sampling[act[3]].greedy=false;break;
   case 8:wins[3].n_neural=1;break;
   case 9:wins[3].chance[0]=2.f;break;
   case 10:group.pop_back();break;
   case 11:wins[3].chance[0]=NAN;break;
   case 12:bs[act[0]].pend.push_back(1);break;
  }
  int total=0;
  for(auto i:group)total+=rows[i];
  int target=total-1;
  std::vector<int> want(rows);
'''+text+'''
  int sum=0;
  for(auto i:group)sum+=want[i];
  assert(sum==target && want[1]==1);
  assert(ranked==(k==0));
  if(k==0)assert(want[0]==8 && want[2]==3);
  else assert(want[0]==(k==12?8:7));
 }
}
'''
    sp.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-I.','-Ibase64/include','-x','c++','-','-o',str(tmp/'test')],text=True,input=src,check=True)
    sp.run([str(tmp/'test')],check=True)
    print("PASS ranked trim and 12 fallback cases with synthetic slot state")
