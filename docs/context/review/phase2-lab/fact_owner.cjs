'use strict';
// A display label may travel with a record, never act as a second observation.
// These transformations apply only to the isolated spherical registry.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const {changed}=require('./recovery_owner.cjs');
function scope(text,begin,end,edit){
    const first=text.indexOf(begin),last=text.indexOf(end,first);
    assert(first>0&&last>first&&first===text.lastIndexOf(begin),begin);
    const body=text.slice(first,last),next=edit(body);
    assert(next!==body,begin);
    return text.slice(0,first)+next+text.slice(last);
}
function remove(text,start,end,expected,replacement=''){
    return scope(text,start,end,block=>{
        assert(block.includes(expected),expected);
        return replacement;
    });
}
function language(text){
    text=remove(text,'const humidBandBonus =','const maritimeExposure =',"bandType.includes('dry')");
    text=changed(text,' + humidBandBonus - (dryBandBonus * 0.35)','');
    text=changed(text,' + dryBandBonus)',')');
    text=remove(text,'const mountainTypeBonus =','const terrainHarshnessBase =',"systemType.includes('ridge')",
        'const ridgePresent=localFacts.ridge(reliefRegion.reliefRegionId,linkedMountainSystems);\n        ');
    text=changed(text,'+ reliefTypeHarshnessBonus\n            + mountainTypeBonus','+ (ridgePresent ? 0.08 : 0)');
    for(const k of ['reliefTypeSlopeBonus','reliefTypeFragmentationBonus']){
        text=changed(text,'\n            + '+k,'');
    }
    text=changed(text," || reliefType.includes('mountain')",'');
    text=changed(text,"reliefType.includes('coast') || ",'');
    text=remove(text,'const routeTypeBonus =','const travelExposureBase =',"routeType.includes('land')");
    text=changed(text,'\n            + routeTypeBonus','');
    text=remove(text,'const narrowTypeBonus =','const adjacencyConcentration =',"chokepointType.includes('lock')",
        'const narrowTypeBonus=localFacts.section(chokepoint.chokepointId) ? 0.08 : 0;\n        ');
    text=remove(text,'const fragmentedZoneBonus =','const isolationPressureBase =',"zoneType.includes('remote')");
    text=changed(text,'\n            + (fragmentedZoneBonus * 0.06)','');
    assert.equal(text.split(' + fragmentedZoneBonus').length,5);
    return text.replaceAll('\n            + fragmentedZoneBonus','');
}
function cycle(text){
    text=remove(text,'const drySeasonBonus =','const maritimeSoftening =',"bandType.includes('seasonal')");
    for(const [field,n] of [['drySeasonBonus',3],['monsoonCycleBonus',2]]){
        const part='\n            + '+field;
        assert.equal(text.split(part).length,n+1);
        text=text.replaceAll(part,'');
    }
    // A second name for the same marine exposure cannot change continentality.
    return changed(text,'Math.max(0, 0.3 - (seaRegionIds.length * 0.08))','(0.3 - 0.08)');
}
function observations(space){
    const byRegion=new Map();
    for(const [id,sites] of space.cells.reliefRegions){
        assert(sites.length);
        byRegion.set(id,new Set());
    }
    for(const [id,cells] of space.cells.mountainSystems){
        assert(cells.length);
        const row=space.catalog.mountainSystems.get(id);
        const hits=new Set();
        for(const edge of space.rows.mountainSystems.get(id)){
            if(edge.t!=='reliefRegions')continue;
            assert(edge.weight>0&&edge.unit==='cells');
            byRegion.get(edge.id).add(id);
            hits.add(edge.id);
        }
        assert.deepEqual([...hits].sort(),row.reliefRegionIds.slice().sort(),id);
    }
    const sections=new Set();
    for(const [id,row] of space.cuts){
        assert(row.address.length&&row.choke===id,'unsupported section '+id);
        sections.add(id);
    }
    return Object.freeze({
        ridge(id,rows){
            const links=byRegion.get(id);
            assert(links&&links.size===rows.length);
            const ids=new Set(rows.map(t=>t.mountainSystemId));
            assert(ids.size===rows.length&&rows.every(t=>links.has(t.mountainSystemId)),'misplaced range');
            return ids.size>0;
        },
        section(id){
            assert(sections.has(id),'unsupported section '+id);
            return true;
        }
    });
}
function patch(bound,space){
    assert.equal(C.hash(bound.g),space.receipt.packet);
    return {name:'localFacts',api:observations(space),apply(file,text){
        if(file==='phase2/pressure/index.js')return language(text);
        if(file==='phase2/rhythm/index.js')return cycle(text);
        return text;
    }};
}
module.exports={patch,observations,language,cycle,scope,remove};
