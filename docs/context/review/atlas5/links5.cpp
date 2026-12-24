// Same-step components with two travel grammars. No slope, weather or game cost.
#include <cstdint>
#include <vector>
#include <algorithm>
#include <numeric>

struct Partition {
    std::vector<int> parent;
    explicit Partition(int n):parent(n){}
    void reset(){std::fill(parent.begin(),parent.end(),-1);}
    int find(int x){
        int root=x;
        while (parent[root]>=0) root=parent[root];
        while (root!=x){
            int next=parent[x];
            parent[x]=root;
            x=next;
        }
        return root;
    }
    void join(int x,int y){
        int a=find(x),b=find(y);
        if (a==b) return;
        if (parent[b]<parent[a]) std::swap(a,b);
        parent[a]+=parent[b];
        parent[b]=a;
    }
};

extern "C" int links(int n,int faces,int times,int nh,const int32_t* left,const int32_t* right,
              const int32_t* hubs,const uint8_t* land,const uint8_t* active,uint8_t* out){
    if(n<=0||times<=0||faces<=0||nh<=0||nh>32) return 1;
    Partition parts(n);
    std::vector<int> bank,sea,inside;
    for(int k=0;k<faces;k++){
        int i=left[k],j=right[k];
        if(i<0||i>=n||j<0||j>=n||i==j) return 2;
        if(land[i]==land[j]) inside.push_back(k);
        else {
            bank.push_back(land[i]?i:j);
            sea.push_back(land[i]?j:i);
        }
    }
    for(int h=0;h<nh;h++) if(hubs[h]<0||hubs[h]>=n||!land[hubs[h]]) return 3;
    std::vector<uint32_t> mask(n),direct(nh);
    for(int t=0;t<times;t++,active+=n,out+=nh*nh){
        parts.reset();
        for(int k:inside){
            int a=left[k],b=right[k];
            if(active[a]&&active[b]) parts.join(a,b);
        }
        std::fill(mask.begin(),mask.end(),0);
        std::fill(direct.begin(),direct.end(),0);
        for(int h=0;h<nh;h++){
            if(active[hubs[h]]) mask[parts.find(hubs[h])]|=uint32_t(1)<<h;
        }
        for(unsigned k=0;k<bank.size();k++){
            const int a=bank[k],b=sea[k];
            if(active[a]&&active[b]) mask[parts.find(b)]|=mask[parts.find(a)];
        }
        for(int i=0;i<n;++i){
            if (land[i]||!mask[i]) continue;
            for(int j=0;j<nh;j++) if ((mask[i]>>j)&1) direct[j]|=mask[i];
        }
        for(unsigned k=0;k<bank.size();k++){
            const int a=bank[k],b=sea[k];
            if(active[a]&&active[b]) parts.join(a,b);
        }
        for(int i=0;i<nh;i++){
            for(int j=0;j<nh;j++){
                const bool reachable=active[hubs[i]]&&active[hubs[j]]&&
                    parts.find(hubs[i])==parts.find(hubs[j]);
                const bool single=(direct[i]>>j)&1;
                if(single&&!reachable) return 4;
                out[i*nh+j]=(reachable?1:0)+(single?2:0);
            }
        }
    }
    return 0;
}
