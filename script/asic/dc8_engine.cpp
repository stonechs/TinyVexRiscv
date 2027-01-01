// Evaluate each fixed-environment AIG witness using a private ROBDD arena.
#include <vector>
#include <cstdint>
#include <algorithm>
struct Node {int i,l,h;};
struct Slot {int x,y,r;};
static const unsigned N = 1u<<20;
static Slot memo[N];
static int keys[N];
static std::vector<Node> nodes;
static int node(int i,int l,int h) {
    if(l==h)return l;
    auto k=(i*24679031u+l*333049u+h*31795u)&(N-1);
    while(int a=keys[k]){
        auto v=nodes[a];
        if(v.i==i&&v.l==l&&v.h==h)return a;
        k=(k+1)&(N-1);
    }
    if(nodes.size()>N*3/4)throw 1;
    keys[k]=int(nodes.size());
    nodes.push_back({i,l,h});
    return int(nodes.size()-1);
}
static int op(int x,int y) {
    // y=-1: NOT. Otherwise AND.
    if(y<0 && x<2)return 1-x;
    if(y>=0){
        if(!x||!y)return 0;
        if(x==y||x==1)return y;
        if(y==1)return x;
        if(x>y)std::swap(x,y);
    }
    auto &s=memo[(x*1273787u+y*661493u)&(N-1)];
    if(s.x==x && s.y==y)return s.r;
    auto a=nodes[x],b=y<0?Node{99,-1,-1}:nodes[y];
    int i=std::min(a.i,b.i);
    int l=op(i==a.i?a.l:x,i==b.i?b.l:y);
    int h=op(i==a.i?a.h:x,i==b.i?b.h:y);
    int r=node(i,l,h);
    s={x,y,r};
    return r;
}
extern "C" __declspec(dllexport) int calculate(int n,Node* orig,int cnt,Node* gates,int target,int size,int* signals,Node** out){
    try {
        std::fill(keys,keys+N,0);
        std::fill(memo,memo+N,Slot{0,0,0});
        nodes.assign(orig,orig+2);
        std::vector<int> ids{0,1};
        for(int i=2;i<n;i++)ids.push_back(node(orig[i].i,ids[orig[i].l],ids[orig[i].h]));
        for(int i=0;i<size;i++)signals[i]=ids[signals[i]];
        for(int k=0;k<cnt;k++){
            auto a=gates[k];
            signals[a.i]=op(signals[a.l],a.h<0?-1:signals[a.h]);
        }
        *out=nodes.data();
        return signals[target];
    }catch(...){return -1;}
}
