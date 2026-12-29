// Exact snapshot reachability among all measured dry cores. Inherit the checked
// union-find only. Each wet component has as many words as the input requires.
#include "../atlas5/links5.cpp"
#include <limits>
#include <cstddef>

extern "C" int axis_reach(int n,int edges,int steps,int nh,const int32_t* left,const int32_t* right,
             const int32_t* hubs,const uint8_t* wet,const uint8_t* active,uint8_t* out){
    if(n<=0||edges<=0||steps<=0||nh<=0||nh>n) return 1;
    const size_t words=(size_t(nh)+63)/64;
    const size_t size=size_t(nh)*nh;
    Partition parts(n);
    std::vector<int> inside,bank,sea,root(nh),seen;
    std::vector<uint8_t> touched(n);
    for(int i=0;i<nh;i++){
        const int a=hubs[i];
        if(a<0||a>=n||wet[a]||touched[a])return 2;
        touched[a]=1;
    }
    for(int k=0;k<edges;k++){
        const int a=left[k],b=right[k];
        if(a<0||a>=n||b<0||b>=n||a==b)return 3;
        if(wet[a]==wet[b])inside.push_back(k);
        else{
            bank.push_back(wet[a]?b:a);
            sea.push_back(wet[a]?a:b);
        }
    }
    std::vector<uint64_t> mask(words*n),direct(words*nh);
    for(int tt=0;tt<steps;tt++,active+=n,out+=size){
        parts.reset();
        for(int k:inside)if(active[left[k]]&&active[right[k]])parts.join(left[k],right[k]);
        std::fill(mask.begin(),mask.end(),0);
        std::fill(direct.begin(),direct.end(),0);
        std::fill(touched.begin(),touched.end(),0);
        seen.clear();
        for(int j=0;j<nh;j++){
            const int a=hubs[j];
            root[j]=active[a]?parts.find(a):-1;
            if(root[j]>=0)mask[words*root[j]+j/64]|=uint64_t(1)<<(j%64);
        }
        for(size_t k=0;k<bank.size();k++){
            if(!active[bank[k]]||!active[sea[k]])continue;
            const int a=parts.find(bank[k]),b=parts.find(sea[k]);
            if(!touched[b]){touched[b]=1;seen.push_back(b);}
            for(size_t w=0;w<words;w++)mask[b*words+w]|=mask[a*words+w];
        }
        for(int b:seen){
            for(int i=0;i<nh;i++){
                if(((mask[b*words+i/64]>>(i%64))&1)==0)continue;
                for(size_t w=0;w<words;w++)direct[i*words+w]|=mask[b*words+w];
            }
        }
        for(size_t k=0;k<bank.size();k++)
            if(active[bank[k]]&&active[sea[k]])parts.join(bank[k],sea[k]);
        for(int i=0;i<nh;i++){
            for(int j=0;j<=i;j++){
                const bool both=root[i]>=0&&root[j]>=0;
                const bool full=both&&parts.find(root[i])==parts.find(root[j]);
                const bool single=(direct[i*words+j/64]>>(j%64))&1;
                const bool ground=both&&root[i]==root[j];
                if((ground||single)&&!full)return 4;
                const auto v=uint8_t((full?1:0)|(single?2:0)|(ground?4:0));
                out[size_t(i)*nh+j]=out[size_t(j)*nh+i]=v;
            }
        }
    }
    return 0;
}
