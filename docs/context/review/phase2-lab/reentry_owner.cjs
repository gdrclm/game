'use strict';
// A return to exposed ground needs an address-time on dry ground. The measured
// supply and sheltered fractions already use whole-region denominators.
const assert=require('node:assert/strict');
const {changed}=require('./recovery_owner.cjs');
const C=require('./carriers.cjs');
function fraction(row,steps){
    assert(Number.isSafeInteger(steps)&&steps>0);
    const {dryTicks,landCellCount:n}=row;
    const span=n*steps*4;
    assert(Number.isSafeInteger(n)&&n>=0&&Number.isSafeInteger(span));
    assert(Number.isSafeInteger(dryTicks)&&dryTicks>=0&&dryTicks<=span);
    return n?dryTicks/span:null;
}
function partition(open,window,ordinary,repeated,refuge,proxy,terrain,reentry){
    assert(Number.isFinite(open)&&open>=0&&open<=1);
    // The fallback is a basin proxy. It has no exposed footprint of its own.
    const retained=refuge?.replenishedShelterSupport??(proxy*open);
    const general=0.25*window*open;
    if(!open)assert(!ordinary&&!repeated&&!retained,'impossible terrestrial receipt');
    return {localSupport:general+0.75*ordinary,persistentSupport:general+0.75*retained,
        repeatedSupport:general+0.75*repeated,returnTerm:terrain*reentry*open};
}
function patch({table,proof},p){
    assert.equal(proof.steps,p.steps);
    assert.equal(proof.water,p.support);
    assert.equal(proof.seed,p.seed);
    assert.equal(C.hash(table),proof.exposure);
    const fractions=new Map(Object.entries(table).map(([id,q])=>[id,fraction(q,p.steps)]));
    function support(id,n,localWater,...args){
        assert(fractions.has(id));
        const share=fractions.get(id);
        if(share===null){
            assert.equal(n,0);
            assert(!localWater);
            // No terrestrial measurement. Keep the pre-existing non-land
            // diagnostics. Their land weight is strictly zero.
        }else{
            assert.equal(fraction({landCellCount:n,dryTicks:localWater.sourceAccess.dryTicks},p.steps),share);
        }
        return partition(share??1,...args);
    }
    function apply(file,text){
        if(file!=='phase2/rhythm/index.js')return text;
        const a=text.indexOf('const localSupport = 0.25 * supportWindow');
        const b=text.indexOf('const reliefPocket =',a);
        assert(a>0&&b>a);
        const block=text.slice(a,b).trim().replace(/\s+/g,' ');
        assert.equal(block,[
            'const localSupport = 0.25 * supportWindow + 0.75 * tempoRunoffSupport;',
            'const persistentSupport = 0.25 * supportWindow + 0.75 * (refuge?.replenishedShelterSupport ?? reliableRunoffSupport);',
            'const repeatedSupport = 0.25 * supportWindow + 0.75 * repeatedRunoffSupport;',
            'const recoveryCapacity = accessibleTerrain * localSupport;'
        ].join(' '));
        let body=text.slice(0,a)+text.slice(b);
        const marker='const tempoReentry = replenishment ? mobilityTempo + mobilityReliefBonus : 0;';
        body=changed(body,marker,marker+'\n'+[
            'const {localSupport,persistentSupport,repeatedSupport,returnTerm}=exposedReturn(',
            '    reliefRegionId,spatial.landCellCount,localWater,supportWindow,tempoRunoffSupport,',
            '    repeatedRunoffSupport,refuge,reliableRunoffSupport,accessibleTerrain,tempoReentry);',
            'const recoveryCapacity = accessibleTerrain * localSupport;'
        ].join('\n'));
        body=changed(body,'roundValue(accessibleTerrain * tempoReentry)','roundValue(returnTerm)');
        return changed(body,'* recoveryCapacity + accessibleTerrain * tempoReentry)','* recoveryCapacity + returnTerm)');
    }
    return {name:'exposedReturn',apply,api:support};
}
module.exports={patch,partition,fraction};
