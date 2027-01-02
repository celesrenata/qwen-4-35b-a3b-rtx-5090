#include "confidence.hpp"
#include <cassert>
#include <limits>
using namespace starfire_confidence;
int main(){
    float data[]={.9f,.8f,.6f,.5f,1,1,1};
    assert(rows(Rule::joint,data,8)==3);
    assert(rows(Rule::point,data,8)==4);
    assert(rows(Rule::original,data,8)==8);
    assert(rows(Rule::joint,data,16)==16);
    assert(rows(Rule::joint,nullptr,1)==1);
    data[0]=.45f; assert(rows(Rule::joint,data,2)==2);
    data[0]=.44f; assert(rows(Rule::joint,data,2)==1);
    data[0]=0;data[1]=0;data[2]=.59f;assert(rows(Rule::point,data,8)==3);
    data[0]=std::numeric_limits<float>::quiet_NaN();
    assert(rows(Rule::joint,data,8)==8);
}
