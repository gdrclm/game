// Integrate positive stratification over the common opening, from crest to deeper donors.
#include <algorithm>
#include <cmath>

extern "C" int accessible(int count, int levels, const double* z, const double* dry,
                           const double* wet, const double* energy, const double* sat,
                           double* out, double* reentry) {
    for(int k=0;k<count;++k,z+=levels+1,dry+=levels,wet+=levels){
        const double e=energy[k], l=sat[k], total=z[levels];
        if(!(e>0 && l>=0 && total>0)) return 1;
        double x=0, value=0, first=total;
        int i=0, j=-1;
        bool blocked=false;
        reentry[k]=0.;
        // For height h the parcel is saturated over the last max(h-l,0) metres.
        // Twice its work is D(h) + (M-D)(max(h-l,0)), D'(u)=2*u*Nd²(u).
        while(x<total){
            while(i<levels && z[i+1]<=x) ++i;
            while(j+1<=levels && z[j+1]+l<=x) ++j;
            if(i==levels || j==levels) return 2;
            const double next=std::min(z[i+1],z[j+1]+l);
            const double span=next-x;
            if(!(span>0)) return 3;
            const double delta=j<0?0:wet[j]-dry[j];
            const double a=dry[i]+delta;
            const double b=2*(x*dry[i]+(x-l)*delta);
            auto at=[&](double u){return value+u*(b+a*u);};
            // D and M can have different vertical gradients. Test interior extrema too.
            double split=span;
            if(a!=0) split=std::clamp(-b/(2*a),0.,span);
            const double end=at(span), interior=at(split);
            if(!blocked && std::max(end,interior)>e){
                const double need=std::max(0.,e-value);
                const double root=std::sqrt(std::max(0.,b*b+4*a*need));
                const double step=b<0 ? (root-b)/(2*a) : (need>0?2*need/(root+b):0.);
                first=x+std::clamp(step,0.,span);
                blocked=true;
            }
            if(blocked && ((x+split>first && interior<e) || (next>first && end<e))){
                reentry[k]=1.;
            }
            value=end;
            x=next;
        }
        if(!(first>=0 && first<=total && std::isfinite(value))) return 4;
        out[k]=first;
    }
    return 0;
}
