// Independent interventions indexed by leaf. A segment-tree node keeps precisely
// those edges which are invariant under all closures in its subtree.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

struct Tree {
    std::vector<int> parent;
    std::vector<std::array<int,3>> log;
    explicit Tree(int n):parent(n,-1){}
    int find(int i)const{
        while(parent[i]>=0)i=parent[i];
        return i;
    }
    void join(int i,int j){
        i=find(i);
        j=find(j);
        if(i==j)return;
        if(parent[i]>parent[j])std::swap(i,j);
        log.push_back({i,j,parent[j]});
        parent[i]+=parent[j];parent[j]=i;
    }
    void undo(size_t n){
        while(log.size()>n){
            auto [i,j,prev]=log.back();
            parent[i]-=prev;parent[j]=prev;
            log.pop_back();
        }
    }
};

using Pair=std::array<int,2>;
struct Survey {
    const uint8_t *wet;
    int cells,routes,scenarios;
    const int *hub;
    std::vector<std::vector<int>> cuts;
    std::vector<std::vector<Pair>> edges;
    Tree mixed,homogeneous;

    Survey(int n,int r,int k,const uint8_t *w,const int *h):
        wet(w),cells(n),routes(r),scenarios(k),hub(h),cuts(n),edges(k*4),mixed(n),homogeneous(n){}

    void add(int node,int l,int r,int a,int b,const Pair& pair){
        if(a>=r||b<=l)return;
        if(a<=l&&r<=b){edges[node].push_back(pair);return;}
        int m=(l+r)/2;
        add(2*node,l,m,a,b,pair);add(2*node+1,m,r,a,b,pair);
    }

    void make(int a,int b){
        const Pair pair={a,b};
        if(cuts[a].empty()&&cuts[b].empty()){edges[1].push_back(pair);return;}
        std::vector<int> banned;
        std::set_union(cuts[a].begin(),cuts[a].end(),cuts[b].begin(),cuts[b].end(),
                       std::back_inserter(banned));
        int l=0;
        for(int index:banned){
            if(index>l)add(1,0,scenarios,l,index,pair);
            l=index+1;
        }
        if(l<scenarios)add(1,0,scenarios,l,scenarios,pair);
    }

    void query(int node,int l,int r,const uint8_t *open,uint8_t *out){
        const size_t old=mixed.log.size(),plain=homogeneous.log.size();
        for(auto [a,b]:edges[node])if(open[a]&&open[b]){
            mixed.join(a,b);
            if(wet[a]==wet[b])homogeneous.join(a,b);
        }
        if(r-l>1){
            int m=(l+r)/2;
            query(2*node,l,m,open,out);
            query(2*node+1,m,r,open,out);
        }else{
            for(int t=0;t<routes;t++){
                const int *v=hub+t*6;
                const int a=v[0],b=v[1],u=v[2],x=v[3],y=v[4],w=v[5];
                const bool network=open[a]&&open[b]&&mixed.find(a)==mixed.find(b);
                const bool removed=std::binary_search(cuts[x].begin(),cuts[x].end(),l)
                                ||std::binary_search(cuts[y].begin(),cuts[y].end(),l);
                const bool sea=!removed&&open[x]&&open[y]&&homogeneous.find(x)==homogeneous.find(y);
                const bool same=sea&&open[a]&&open[u]&&open[b]&&open[w]
                     &&homogeneous.find(a)==homogeneous.find(u)&&homogeneous.find(b)==homogeneous.find(w);
                out[l*routes+t]=uint8_t(network+2*same+4*sea+8*removed);
            }
        }
        mixed.undo(old);homogeneous.undo(plain);
    }
};

extern "C" int cut_clock(int n,int nt,int nr,int nk,const int *adj,const uint8_t *wet,
       const uint8_t *open,const int *hub,const int *start,const int *cells,uint8_t *out){
    if(n<1||nt<1||nk<1||nr<1)return 1;
    Survey s(n,nr,nk,wet,hub);
    for(int i=0;i<nk;i++){
        for(int j=start[i];j<start[i+1];j++){
            const int c=cells[j];
            if(c<0||c>=n||!wet[c]||(!s.cuts[c].empty()&&s.cuts[c].back()==i))return 2;
            s.cuts[c].push_back(i);
        }
    }
    for(int j=0;j<nr;j++){
        const int *v=hub+6*j;
        for(int k=0;k<6;k++)if(v[k]<0||v[k]>=n||bool(wet[v[k]])!=(k==3||k==4))return 3;
        for(auto k:{2,5}){
            const int *a=adj+4*v[k];
            if(std::find(a,a+4,v[k==2?3:4])==a+4)return 4;
        }
    }
    for(int i=0;i<n;i++){
        for(int k=0;k<4;k++){
            const int v=adj[4*i+k];
            if(v<0||v>=n||v==i)return 5;
            if(i<v)s.make(i,v);
        }
    }
    for(int k=0;k<nt;k++)s.query(1,0,nk,open+size_t(n)*k,out+size_t(nk)*nr*k);
    return 0;
}
