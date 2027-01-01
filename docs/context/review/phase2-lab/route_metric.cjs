'use strict';
// A regional token occupies one unit square and a coarse token occupies 8 x 8.
// The two hemisphere charts share opposite x faces and mirror the top/bottom edges.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const K=require('./cut_records.cjs');
const {parent}=require('./cut_owner.cjs');
const {faces}=require('./axis_price.cjs');
const N=32768, W=2048, H=1024;
const finite=Number.isFinite;
const positive=x=>finite(x)&&x>0;
const unit=x=>finite(x)&&x>=0&&x<=1;
function close(x,y) {
    assert(finite(x)&&finite(y)&&Math.abs(x-y)<=1e-10+1e-12*Math.abs(y),'numerical mismatch '+x+' vs '+y);
}
function box(t,fine) {
    const m=parent(t);
    assert(Number.isSafeInteger(t)&&m>=0&&m<N&&fine[m]===(t>=0),'foreign address or precision');
    const x=(m%256)*8+(t>=0?t%8:0),y=Math.floor(m/256)*8+(t>=0?Math.floor(t%64/8):0);
    const a=t>=0?1:8;
    return {t,m,x,y,r:x+a,b:y+a};
}
function linked(u,v) {
    // Strict overlap excludes corner-only jumps, including chart corners.
    const vertical=u.y<v.b&&v.y<u.b;
    const horizontal=u.x<v.r&&v.x<u.r;
    if(vertical&&(u.r%W===v.x||v.r%W===u.x))return true;
    if(horizontal&&(u.b===v.y||v.b===u.y))return true;
    return ((u.y===0&&v.y===0)||(u.b===H&&v.b===H))&&u.x<W-v.x&&W-v.r<u.r;
}
function point(u) {
    const x=(u.x+u.r)/16,y=(u.y+u.b)/16;
    const side=x<128?1:-1;
    const a=((side===1?x:256-x)-64)/64,b=(64-y)/64;
    const r=Math.max(Math.abs(a),Math.abs(b));
    const i=Math.PI/4/r;
    const s=r*Math.sqrt(2-r*r);
    assert(r>0&&r<1);
    return [side*(1-r*r),s*(Math.abs(a)>=Math.abs(b)?Math.sign(a)*Math.cos(i*b):Math.sin(i*a)),
           s*(Math.abs(b)>=Math.abs(a)?Math.sign(b)*Math.cos(i*a):Math.sin(i*b))];
}
function arc(u,v,radius) {
    assert(linked(u,v),'nonadjacent sites');
    const [x,y,z]=point(u),[a,b,c]=point(v);
    const km=2*radius*Math.asin(Math.hypot(x-a,y-b,z-c)/2);
    assert(positive(km));
    return km;
}

function clock(bits,n) {
    assert(Number.isSafeInteger(n)&&n>0&&n%4===0&&bits.length===Math.ceil(n/8));
    let start=null,steps=0,longest=0;
    const quarters=[0,0,0,0],windows=[];
    for(let i=0;i<=n;++i){
        if(i<n&&(bits[i>>>3]&(1<<(i&7)))){
            if(start===null)start=i;
            ++steps;
            ++quarters[Math.floor(i*4/n)];
        }else if(start!==null){
            longest=Math.max(longest,i-start);
            windows.push([start,i]);
            start=null;
        }
    }
    return {steps,quarters,longest,windows};
}
function readClock(row,n) {
    const bytes=Buffer.alloc(Math.ceil(n/8));
    for(const [a,b] of row.windows){
        assert(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&a>=0&&a<b&&b<=n);
        for(let i=a;i<b;++i)bytes[i>>>3]|=1<<(i&7);
    }
    assert.deepEqual(clock(bytes,n),row);
    return bytes;
}
function contained(smaller,larger,n){
    const l=readClock(smaller,n),r=readClock(larger,n);
    assert(l.every((x,j)=>(x&r[j])===x),'calendar inconsistent');
}
function source(out,i){
    return measured(K.load(out,i),evidence=>require('./evidence/'+evidence+'.json').find(q=>q.i===i));
}
function measured(c,receiptFor){
    const i=c.u.i;
    const {v,u,axes,hashes,proof}=c;
    function open(name,evidence){
        const row=receiptFor(evidence);
        assert(row.i===i&&row.seed===u.seed);
        const bytes=v.w.blob(name);
        assert.equal(C.rawHash(bytes),row.sha);
        const q=JSON.parse(bytes);
        assert(q.seed===u.seed&&q.i===i&&q.origin===u.origin&&q.coordinates===u.coordinates);
        assert.equal(q.version,row.version);
        return [q,row];
    }
    const [lanes,loss]=open('lanes','approach-loss');
    const [cells,receipt]=open('cells','route-cells');
    assert.equal(cells.lanes,loss.sha);
    assert.equal(lanes.clock,u.clock);
    assert.equal(lanes.mesh,cells.mesh);
    assert.equal(lanes.cross,proof.sha);
    assert.equal(lanes.routes,hashes.routes);
    assert.equal(lanes.prices,hashes.prices);
    assert.equal(cells.calendar,u.active);
    assert.equal(cells.chronology,u.clock);
    assert.equal(cells.weather,u.channels);
    assert.equal(cells.bank,u.bank);
    assert.equal(cells.ticks,axes.ticks);
    close(cells.unitsKm*Math.PI,axes.refKm);
    const x={...c,lanes,loss,cells,receipt,mesh:v.w.support.mesh};
    return {...x,...prepare(x)};
}
function prepare(x){
    const {mesh,lanes,v,cells,u,price,coast}=x;
    const {codes,pages,ticks,landings}=cells;
    const {sign,fine,season}=lanes;
    assert.equal(landings.length,u.landfalls);
    assert([codes,sign,fine,season,v.t.storm,price.movement].every(a=>a.length===N));
    const near=sign.map((s,j)=>faces(j).some(k=>sign[k]!==s));
    const map=pages.map(b=>{
        const row=Buffer.from(b,'base64');
        assert.equal(row.toString('base64'),b);
        assert.equal(row.length,Math.ceil(ticks/8));
        if(ticks%8)assert.equal(row.at(-1)>>(ticks%8),0);
        return row;
    });
    assert.equal(new Set(pages).size,pages.length);
    assert.equal(new Set(codes).size,map.length);
    for(let j=0;j<N;++j){
        assert.equal(sign[j],mesh.sea[j]>=0?-1:1);
        assert.equal(fine[j],near[j]||faces(j).some(k=>near[k]));
        assert(Number.isSafeInteger(codes[j])&&map[codes[j]]);
        assert(unit(season[j])&&unit(v.t.storm[j])&&positive(price.movement[j]));
    }
    const ports=new Map();
    const group=new Int32Array(landings.length).fill(-1);
    for(const [j,row] of coast.coastContacts.entries()){
        assert.equal(row.coastalNodeId,price.coast[j].id);
        for(const k of row.rows){
            assert.equal(group[k],-1);
            group[k]=j;
        }
    }
    for(const [j,[a,b,id,h]] of landings.entries()){
        const row=u.contacts[id];
        const e=box(a,fine),f=box(b,fine);
        assert(linked(e,f)&&a>=0&&b>=0&&sign[e.m]===1&&sign[f.m]===-1);
        assert(row.land===e.m&&row.water===f.m&&row.profile===h&&h===group[j]);
        const key=a+'/'+b;
        assert(!ports.has(key));
        ports.set(key,{bank:j,profile:h,contact:id});
    }
    return {ports,map};
}

function trace(c,r,src,dst,blocked=null,allowDry=false) {
    const {lanes,cells,mesh,price,v,ports,map}=c;
    const {tokens}=r;
    assert(tokens.length>=2&&new Set(tokens).size===tokens.length,'loop or trivial path');
    assert(tokens[0]===src.token&&tokens.at(-1)===dst.token,'moved core');
    const boxes=tokens.map(t=>box(t,lanes.fine));
    const m=boxes.map(x=>x.m);
    assert(!m.includes(blocked),'closed approach');
    const water=m.map(j=>mesh.sea[j]>=0);
    assert(!water[0]&&!water.at(-1));
    const l=Buffer.alloc(Math.ceil(cells.ticks/8),255);
    const layers=new Set(m.map(x=>cells.codes[x]));
    for(const k of layers){
        const live=map[k];
        for(let b=0;b<l.length;++b)l[b]&=live[b];
    }
    const window=clock(l,cells.ticks);
    assert.equal(window.steps,r.steps);
    assert(window.steps>0);
    const edges=[],tolls=[],exits=[],landfall=[],profile=[];
    const mass=new Float64Array(m.length);
    let flips=0,fold=0;
    for(let j=1;j<m.length;++j){
        const a=boxes[j-1],b=boxes[j];
        const km=arc(a,b,cells.unitsKm);
        edges.push(km);
        mass[j-1]+=km/2;
        mass[j]+=km/2;
        if((a.t>=0)!==(b.t>=0))++flips;
        if((a.x<H)!==(b.x<H))++fold;
        if(water[j-1]===water[j])continue;
        const id=ports.get(water[j]?a.t+'/'+b.t:b.t+'/'+a.t);
        assert(id&&positive(price.transfer[id.contact]),'unmeasured transfer');
        landfall.push(id.bank);
        profile.push(id.profile);
        exits.push(j-1);
        tolls.push(price.transfer[id.contact]);
    }
    assert(landfall.length%2===0&&(landfall.length>0||(allowDry&&!water.some(Boolean))));
    assert.deepEqual(landfall,r.landfall);
    assert.deepEqual(profile,r.profile);
    const amounts=mass.map((k,j)=>k*price.movement[m[j]]/price.referenceKm);
    const sum=a=>a.reduce((x,y)=>x+y,0);
    const dry=mass.map((k,j)=>water[j]?0:k);
    const km=sum(edges),wet=km-sum(dry);
    close(r.km,km);
    close(r.wetKm,wet);
    close(r.priceDistance,sum(amounts));
    close(r.priceTransition,sum(tolls));
    close(r.total,sum(amounts)+sum(tolls));
    const legs=[],movement=[];
    let at=0;
    for(let j=0;j<exits.length;j+=2){
        const begin=exits[j]+1,end=exits[j+1]+1;
        const group=m.slice(begin,end);
        const sea=mesh.sea[group[0]];
        assert(group.length>0&&group.every(k=>mesh.sea[k]===sea));
        const weights=mass.slice(begin,end),len=sum(weights);
        function avg(vector){return sum(weights.map((w,k)=>w*vector[group[k]]))/len;}
        const leg={begin,end,sea,km:len,cells:new Set(group).size,storm:avg(v.t.storm),
            peak:Math.max(...group.map(k=>v.t.storm[k])),season:avg(lanes.season),lengthPrice:sum(amounts.slice(begin,end))};
        legs.push(leg);
        movement.push(sum(amounts.slice(at,begin)),leg.lengthPrice);
        at=end;
    }
    movement.push(sum(amounts.slice(at)));
    return {m,window,edges,tolls,mass,exits,legs,movement,flips,fold};
}
module.exports={source,measured,prepare,trace,contained,readClock,clock,arc,box,point,linked,close,positive,unit,N};
