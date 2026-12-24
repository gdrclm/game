// Simultaneous water access over physical faces of the equal-area macro mesh.
#include <cstdint>
#include <limits>
#include <cmath>
#include <queue>
#include <utility>
#include <functional>
#include <vector>
#include <algorithm>

using Entry=std::pair<double,int>;
using Before=std::greater<Entry>;

extern "C" int distances(int n, int degree, const int32_t* neighbors, const double* km,
        const uint8_t* dry,const uint8_t* stream,const uint8_t* lake,double* result) {
    if (n<=0||degree<=0) return 1;
    const auto infinity=std::numeric_limits<double>::infinity();
    std::fill(result,result+n,infinity);
    std::vector<Entry> initial;
    initial.reserve(n/2);
    for (int i=0;i<n;++i){
        if ((!dry[i]&&stream[i])||(dry[i]&&lake[i])) return 2;
        if (!dry[i]) continue;
        double value=stream[i]?0.:infinity;
        for (int j=i*degree;j<(i+1)*degree;++j) {
            const int v=neighbors[j];
            if (v<0||v>=n||!(km[j]>0.)||!std::isfinite(km[j])) return 3;
            if (lake[v]) value=std::min(value,.5*km[j]);
        }
        if (value!=infinity){
            result[i]=value;
            initial.emplace_back(value,i);
        }
    }
    std::priority_queue<Entry,std::vector<Entry>,Before> queue(Before(),std::move(initial));
    while (!queue.empty()){
        const auto [length,i]=queue.top();
        queue.pop();
        if (length>result[i]) continue;
        for (int j=i*degree;j<(i+1)*degree;++j) {
            const int v=neighbors[j];
            const double trial=length+km[j];
            if (dry[v]&&trial<result[v]){
                result[v]=trial;
                queue.emplace(trial,v);
            }
        }
    }
    return 0;
}
