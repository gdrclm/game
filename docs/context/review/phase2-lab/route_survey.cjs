'use strict';
// Version 3 is local to a lab session. Rebuild the expectation from independently
// sealed physical observations. No checksum supplied by a package is trusted.
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const core=require('../atlas4/core.cjs');
const C=require('./carriers.cjs');
const L=require('./route_output.cjs');
const M=require('./route_metric.cjs');
const format=3;
const version='lab-spherical-route-packet-1';
const landWaterSource='signed-refined-sphere-8';
const projection={macroRoutes:'routeId',chokepoints:'chokepointId',riverBasins:'riverBasinId',
    reliefRegions:'reliefRegionId',seaRegions:'seaRegionId',coastalOpportunityMap:'coastalNodeId',continents:'continentId'};

function model(c,b) {
    // All sea references are recomputed by equal macro area, including every marine cell.
    const areas=new Map();
    for(const [j,id] of c.mesh.sea.entries()){
        if(id<0)continue;
        const entry=areas.get(id)||{n:0,sum:0};
        ++entry.n;
        entry.sum+=c.v.t.storm[j];
        areas.set(id,entry);
    }
    const weatherByRoute=[],geometry=[];
    const basis=C.index(c.data.water,'id');
    for(const [j,route] of c.axes.routes.entries()){
        const {id:routeId,tokens,landfall,profile}=route;
        const d=b.details[j];
        const leg=d.legs[0];
        const {begin,end,sea}=leg;
        const k=areas.get(sea);
        assert(k&&k.n>0);
        const reference=k.sum/k.n;
        M.close(reference,basis.get('sea_'+sea).mean);
        const parts=[{fromLandToken:tokens[begin-1],toLandToken:tokens[end],from:begin,end,
            seaRegionId:'sea_'+sea,km:leg.km,landfall,profile}];
        geometry.push({routeId,tokens,legs:parts,window:d.window,km:d.km,price:d.price});
        weatherByRoute.push({routeId,cellVisits:end-begin,stormMean:leg.storm,
            referenceStormMean:reference,seasonalityMean:leg.season});
    }
    const origin={planet:c.receipt.mesh,cells:c.receipt.sha,clock:c.u.clock,weather:c.u.channels,
        support:c.u.bank,routes:c.hashes.routes,cuts:c.proof.sha,alternatives:c.loss.sha};
    const packet={...c.g,version,macroRoutes:b.macroRoutes,marineGeometryVersion:format,marineRouteGeometry:geometry,
        marineRouteSurvey:{version:format,landWaterSource,weatherByRoute,origin}};
    return packet;
}

// This registry exists for one independently verified physical world only.
// A reader without its source cannot authorize the spherical format.
function instance(c,b){
    const packet=model(c,b);
    const systems=core.load();
    const {worldgenMacro:m,worldgenPhase2:p}=systems;
    const historical=m.validateMarineRouteGeometry;
    assert(historical(packet).length>0,'unregistered reader must reject version 3');
    const fixed=['version','macroSeed','worldBounds','marineGeometryVersion','marineRouteGeometry',
        'marineRouteSurvey',...Object.keys(projection)];
    const signed=structuredClone(Object.fromEntries(fixed.map(key=>[key,packet[key]])));
    const ref=Object.fromEntries(Object.entries(projection).map(([field,key])=>[field,C.index(signed[field],key)]));
    for(const route of signed.macroRoutes){
        assert(route.riverBasinIds.length&&route.riverBasinIds.every(k=>ref.riverBasins.has(k)));
        assert.equal(new Set(route.riverBasinIds).size,route.riverBasinIds.length);
    }
    // Private dispatch only. The unmodified validators of both historical formats
    // are still applied for their own packages. This session fails closed on downgrade.
    function validate(candidate){
        if(candidate?.marineGeometryVersion!==format){
            return ['Spherical source lost its geometry version.',...historical(candidate)];
        }
        const issues=[];
        for(const key of fixed){
            if(!same(candidate[key],signed[key]))issues.push('Spherical source mismatch in '+key+'.');
        }
        return issues;
    }
    Object.defineProperty(m,'validateMarineRouteGeometry',{value:validate,writable:false,configurable:false});
    assert.deepEqual(validate(packet),[]);
    assert(C.m.validateMarineRouteGeometry(packet).length);
    return {systems,m,p,g:packet,validate};
}

function project(out,i){
    return measured(M.source(out,i));
}
function measured(c){
    const b=L.build(c);
    return {c,b,...instance(c,b)};
}

function gate(x){
    const {c,m,p,g}=x;
    const streams=c.v.w.streams;
    const intake=p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:g});
    const macro=m.validateMacroGeographyPackage(g,{requireSemanticCompleteness:true});
    const missing=p.getPhase2RequiredMacroRootRecordKeys().filter(k=>!Object.hasOwn(g,k));
    const issues={};
    for(const q of intake.issues)issues[q.code]=(issues[q.code]||0)+1;
    assert.deepEqual(m.validateMacroRecordCollections(g),[]);
    assert(!issues.invalid_marine_route_geometry);
    assert.deepEqual(issues,{missing_required_root_support:1,missing_required_root_record_collection:missing.length});
    assert(!macro.isValid&&!intake.isValid);
    assert.throws(()=>p.createPhase2Engine().run({macroGeographyPackage:g,
           pressureSeed:streams.pressureSeed,rhythmSeed:streams.rhythmSeed}),/missing_required_root/);
    return {missing,issues,macro:macro.errors.slice(0,8),strict:false};
}
module.exports={format,version,project,measured,gate};
