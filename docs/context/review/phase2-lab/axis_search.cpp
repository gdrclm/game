// A* on exact priced edges. Reverse undisturbed distances are lower bounds after any cut.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <tuple>
#include <vector>

extern "C" int priced_path(int n,const int32_t* start,const int32_t* neighbor,const double* cost,
        const int32_t* base,const uint8_t* active,const double* potential,int from,int to,
        double* value,int32_t* previous,int32_t* answer,double* total,int32_t* visited){
    if(n<=0||from<0||from>=n||to<0||to>=n||from==to||potential[to]!=0.)return -1;
    if(!active[base[from]]||!active[base[to]]||!std::isfinite(potential[from]))return 0;
    std::fill(value,value+n,std::numeric_limits<double>::infinity());
    using Entry=std::tuple<double,double,int32_t>;
    std::priority_queue<Entry,std::vector<Entry>,std::greater<Entry>> q;
    value[from]=0.;
    q.emplace(potential[from],0.,from);
    // No irreversible visited flag. Roundoff may make two equivalent paths differ by a few ulps.
    while(!q.empty()){
        const auto [bound,x,i]=q.top();q.pop();
        if(x!=value[i])continue;
        if(bound>value[to]*(1.+1.e-12))break;
        ++*visited;
        if(i==to)continue;
        for(int e=start[i];e<start[i+1];++e){
            const int j=neighbor[e];
            if(!active[base[j]])continue;
            const double next=x+cost[e];
            if(next>=value[j])continue;
            value[j]=next;
            previous[j]=i;
            q.emplace(next+potential[j],next,j);
        }
    }
    if(!std::isfinite(value[to]))return 0;
    *total=value[to];
    int used=0;
    for(int j=to;j!=from;j=previous[j]){
        if(used>=n-1||value[j]<=value[previous[j]])return -2;
        answer[used++]=j;
    }
    answer[used++]=from;
    return used;
}
