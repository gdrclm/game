// Binary availability at an instant. Each flag needs witnesses within one active sea.
#include <cstdint>
#include <algorithm>
#include <vector>
#include <unordered_map>

namespace {
struct DSU {
    std::vector<int> rep;
    explicit DSU(int n):rep(n) {}
    void clear(){std::fill(rep.begin(),rep.end(),-1);}
    int find(int a){
        int root=a;
        while(rep[root]>=0)root=rep[root];
        while(a!=root){int b=rep[a]; rep[a]=root; a=b;}
        return root;
    }
    void join(int a,int b){
        a=find(a);
        b=find(b);
        if(a==b)return;
        if(rep[b]<rep[a])std::swap(a,b);
        rep[a]+=rep[b];
        rep[b]=a;
    }
};
// One different body is sufficient. Distinct shores of one body never qualify.
struct Sources {
    int first=-1;
    bool different=false;
    void put(int id){
        if(first==-1)first=id;
        else if(id!=first)different=true;
    }
    bool hasOther(int id)const{return first>=0&&(first!=id||different);}
};
struct Peers { Sources open,mainland,rooted,rootedMainland; };
using Table=std::unordered_map<uint64_t,Sources>;
uint64_t tag(int sea,int group){return (uint64_t(sea)<<32)|uint32_t(group);}
}

extern "C" int approach(int n,int sides,int count,int contacts,const int32_t* a,const int32_t* b,
        const uint8_t* sea,const int32_t* port,const uint8_t* active,uint8_t* result){
    if(n<=0||sides<=0||count<=0||contacts<=0)return 1;
    std::vector<int> same;
    for(int k=0;k<sides;k++){
        if(a[k]<0||b[k]<0||a[k]>=n||b[k]>=n||a[k]==b[k])return 2;
        if(sea[a[k]]==sea[b[k]])same.push_back(k);
    }
    for(int k=0;k<contacts;k++){
        const int* p=port+k*7;
        for(int j=0;j<3;j++)if(p[j]<0||p[j]>=n)return 3;
        if(sea[p[0]]||!sea[p[1]]||sea[p[2]]||p[3]<0||p[4]<0||p[4]>1||p[5]<-1||p[6]<-1)return 4;
    }
    DSU parts(n);
    std::vector<Peers> pool(n);
    std::vector<int> owner(contacts);
    Table rank,local;
    for(int tick=0;tick<count;tick++,active+=n,result+=contacts){
        parts.clear();
        for(int k:same)
            if(active[a[k]]&&active[b[k]])parts.join(a[k],b[k]);
        rank.clear();local.clear();
        for(int k=0;k<contacts;k++){
            const int* p=port+k*7;
            result[k]=0;
            if(!active[p[0]]||!active[p[1]])continue;
            int w=parts.find(p[1]);
            owner[k]=w;
            Peers& v=pool[w];
            result[k]=1;
            v.open.put(p[3]);
            if(p[4])v.mainland.put(p[3]);
            if(p[5]>=0)rank[tag(w,p[5])].put(p[3]);
            if(p[6]>=0)local[tag(w,p[6])].put(p[3]);
            if(active[p[2]]&&parts.find(p[0])==parts.find(p[2])){
                result[k]|=32;
                v.rooted.put(p[3]);
                if(p[4])v.rootedMainland.put(p[3]);
            }
        }
        for(int k=0;k<contacts;k++)if(result[k]){
            const int* p=port+k*7;
            int w=owner[k],id=p[3];
            const Peers& v=pool[w];
            if(v.open.hasOther(id))result[k]|=2;
            if(v.mainland.hasOther(id))result[k]|=4;
            if(p[5]>=0&&rank.at(tag(w,p[5])).hasOther(id))result[k]|=8;
            if(p[6]>=0&&local.at(tag(w,p[6])).hasOther(id))result[k]|=16;
            if(result[k]&32){
                if(v.rooted.hasOther(id))result[k]|=64;
                if(v.rootedMainland.hasOther(id))result[k]|=128;
            }
        }
        for(int k=0;k<contacts;k++)if(result[k])pool[owner[k]]=Peers{};
    }
    return 0;
}
