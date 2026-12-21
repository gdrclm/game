// Local exact movement/removal probes for a measured graph. No route roles.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <tuple>
#include <vector>

using I=int32_t;
using Flag=uint8_t;
extern "C" {

// A connected body of vertices has separated surviving neighbors iff the
// graph it belonged to is cut. Iterating every water address handles isolated
// components and polar double faces without relying on candidate geometry.
int severed(I n,const I *adj,const Flag *wet,I tests,const I *start,const I *vertices,I *result) {
    std::vector<I> closed(n,-1),seen(n,-1),bank(n,-1),q(n);
    for(I run=0;run<tests;run++) {
        const I l=start[run],h=start[run+1];
        if(l>=h) return 1;
        for(I k=l;k<h;k++){
            I v=vertices[k];
            if(v<0 || v>=n || !wet[v] || closed[v]==run) return 2;
            if(k!=l && std::find(adj+4*v,adj+4*v+4,vertices[k-1])==adj+4*v+4) return 3;
            closed[v]=run;
        }
        // Collect the unique surviving neighbors of this connected path.
        I first=-1,left=0;
        for(I k=l;k<h;k++) for(I j=0;j<4;j++) {
            I v=adj[vertices[k]*4+j];
            if(wet[v] && closed[v]!=run && bank[v]!=run) {
                bank[v]=run;
                left++;
                first=v;
            }
        }
        if(left<2) { result[run]=0;continue; }
        I begin=0,end=0;
        q[end++]=first;seen[first]=run;left--;
        while(begin<end && left>0) {
            I cur=q[begin++];
            for(I j=0;j<4;j++) {
                I v=adj[cur*4+j];
                if(wet[v] && closed[v]!=run && seen[v]!=run) {
                    seen[v]=run;
                    q[end++]=v;
                    left-=bank[v]==run;
                }
            }
        }
        result[run]=left>0;
    }
    return 0;
}

// A* lower bound is the physical chord, using the same sphere as the arc
// costs on all edges. Compare against independent SciPy Dijkstra searches.
int traverse(I n,const I *start,const I *neighbor,const double *cost,const double *point,
             double radius,const I *parent,const Flag *closed,I src,I dst,I *answer,
             double *km,I *visited) {
    if(src<0 || dst<0 || src>=n || dst>=n || closed[parent[src]] || closed[parent[dst]])return -1;
    auto estimate=[&](I v) {
        const double x=point[3*v]-point[3*dst],y=point[3*v+1]-point[3*dst+1],
                     z=point[3*v+2]-point[3*dst+2];
        return radius*std::sqrt(x*x+y*y+z*z);
    };
    using Entry=std::tuple<double,double,I>;
    std::priority_queue<Entry,std::vector<Entry>,std::greater<Entry>> todo;
    std::vector<double> distance(n,std::numeric_limits<double>::infinity());
    std::vector<I> prior(n,-1);
    distance[src]=0.;
    todo.emplace(estimate(src),0.,src);
    *visited=0;
    while(!todo.empty()){
        auto [bound,length,u]=todo.top();
        todo.pop();
        if(length!=distance[u])continue;
        (*visited)++;
        if(u==dst) {
            *km=length;
            I size=0;
            while(u!=-1) {
                if(size>=n)return -2;
                answer[size++]=u;
                u=prior[u];
            }
            return size;
        }
        for(I j=start[u];j<start[u+1];j++) {
            I v=neighbor[j];
            if(closed[parent[v]])continue;
            double alt=length+cost[j];
            if(alt<distance[v]) {
                distance[v]=alt;
                prior[v]=u;
                todo.emplace(alt+estimate(v),alt,v);
            }
        }
    }
    return 0;
}
}
