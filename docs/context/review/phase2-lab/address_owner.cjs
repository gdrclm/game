'use strict';
// A single measured intersection table drives the domain owners and record profiles.
// All averages are conditional on the relevant support. No cross-unit weights.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {changed}=require('./recovery_owner.cjs');
const {scope,remove}=require('./fact_owner.cjs');
const {sum}=require('./site_binding.cjs');
const terrain=['terrainHarshness','slopeBurden','fragmentationBurden','mobilityTerrainPenalty'];
const water=['waterReliabilityInverse','waterStress','floodInstability'];
const navigation=['navigationWindowReliability','blockedIntervalFrequency','safeRouteIntervalStrength'];
const zone=['isolationPressure','supportDelayBurden','accessFragility'];
const travel=['routeReliabilityInverse','movementUncertaintyPressure','detourBurden'];
function support(items,unit){
    const records=items.map(v=>{
        assert(v.unit===unit&&M.positive(v.weight)&&v.id,'invalid measured contact');
        return [v.id,v.weight];
    });
    const ids=records.map(t=>t[0]);
    assert.equal(new Set(ids).size,ids.length);
    const total=sum(records.map(v=>v[1]));
    assert(Number.isFinite(total)&&total>=0);
    const proof=Object.freeze({unit,total,count:records.length,signature:C.hash(records)});
    return Object.freeze({ids:Object.freeze(ids),proof,mean(scores){
        if(!total)return null;
        let s=0;
        for(const [id,w] of records){
            assert(Object.hasOwn(scores,id)&&M.unit(scores[id]),'missing contribution '+id);
            s+=w*scores[id];
        }
        // A weighted mean of unit scores is itself a unit score.
        return Math.min(1,s/total);
    }});
}
const sameIds=(actual,wanted)=>assert.deepEqual(actual.slice().sort(),wanted.slice().sort(),'foreign physical intersection');
function tables(space,referenceKm){
    assert(M.positive(referenceKm));
    const bands=new Map(),roads=new Map(),areas=new Map();
    for(const [id,rows] of space.rows.climateBands){
        const terrain=support(rows.filter(v=>v.t==='reliefRegions'),'cells');
        const lanes=support(rows.filter(v=>v.t==='macroRoutes'),'km');
        assert.equal(terrain.proof.total,space.cells.climateBands.get(id).length);
        bands.set(id,{terrain,lanes});
    }
    for(const [id,rows] of space.rows.macroRoutes){
        const {row}=space.routes.get(id);
        const ground=support(rows.filter(v=>v.t==='reliefRegions'&&v.land>0),'km');
        const basins=support(rows.filter(v=>v.t==='riverBasins'),'km');
        assert(ground.proof.total&&basins.proof.total);
        M.close(ground.proof.total,row.km-row.wetKm);
        M.close(ground.proof.total,basins.proof.total);
        const cuts=rows.filter(v=>v.t==='chokepoints').map(v=>v.id);
        roads.set(id,{ground,basins,cuts,distance:Object.freeze({km:row.km,wetKm:row.wetKm,
            referenceKm,fraction:Math.min(1,row.km/referenceKm)})});
    }
    for(const [id,rows] of space.rows.reliefRegions){
        const isolation=support(rows.filter(v=>v.t==='isolatedZones'),'cells');
        const lanes=support(rows.filter(v=>v.t==='macroRoutes'),'km');
        const self=rows.find(v=>v.t==='reliefRegions');
        assert(self.id===id&&isolation.proof.total<=self.land);
        areas.set(id,{isolation,lanes,land:self.land});
    }
    const get=(map,id)=>{
        assert(map.has(id),'unbound address '+id);
        return map.get(id);
    };
    return Object.freeze({
        timing:id=>get(bands,id).lanes,
        terrain:(id,ids,scores)=>{
            const q=get(bands,id).terrain;
            sameIds(q.ids,ids);
            return q.mean(scores);
        },
        travel(id,rocks,water,cuts){
            const q=get(roads,id);
            sameIds(q.ground.ids,rocks);
            sameIds(q.basins.ids,water);
            sameIds(q.cuts,cuts);
            return q;
        },
        regional(id,ids,scores){
            const {isolation,land}=get(areas,id);
            sameIds(isolation.ids,ids);
            if(!isolation.ids.length)return 0; // verified absence of a local zone
            return isolation.mean(scores)*(isolation.proof.total/land);
        },
        reentry(id,ids,scores){
            const {lanes,land}=get(areas,id);
            if(!land){
                assert(!ids.length,'marine bed used as land');
                return 0;
            }
            sameIds(lanes.ids,ids);
            return lanes.mean(scores)??0; // no route selects the local-mobility branch
        }
    });
}
function replaceMeans(text,domain,keys,from,to){
    for(const k of keys)text=changed(text,'meanByRecordIds('+from(k)+')',to(k));
    return text;
}
function regional(text){
    return replaceMeans(text,'isolation',zone,k=>'context.isolationScores.'+k+', isolatedZoneIds',
        k=>'addressFields.regional(reliefRegionId,isolatedZoneIds,context.isolationScores.'+k+')');
}
function pressure(text){
    text=replaceMeans(text,'food',terrain,k=>'terrainScores.'+k+', reliefRegionIds',
        k=>'addressFields.terrain(climateBandId,reliefRegionIds,terrainScores.'+k+')');
    text=scope(text,'function inferTravelSignals(','function buildTravelScoreEntry(',part=>{
        part=changed(part,'const baseCost = clamp01(macroRoute.baseCost);',
            'const route=addressFields.travel(macroRoute.routeId,reliefRegionIds,riverBasinIds,chokepointIds);\n        const baseCost = clamp01(macroRoute.baseCost);');
        part=replaceMeans(part,'terrain',terrain,k=>'context.terrainScores.'+k+', reliefRegionIds',
            k=>'route.ground.mean(context.terrainScores.'+k+')');
        part=replaceMeans(part,'hydrology',water,k=>'context.hydrologyScores.'+k+', riverBasinIds',
            k=>'route.basins.mean(context.hydrologyScores.'+k+')');
        part=remove(part,'const routeLengthFactor =','const travelExposureBase =','throughIds.length / 8',
            'const routeLengthFactor=route.distance.fraction;\n        ');
        part=changed(part,'routeLengthFactor: roundValue(routeLengthFactor),',
            'routeLengthFactor: roundValue(routeLengthFactor), pathSupport:{distance:route.distance,relief:route.ground.proof,water:route.basins.proof},');
        return part;
    });
    text=changed(text,'safeRouteConfidence: signals.safeRouteConfidence || 0,',
        'pathSupport: signals.pathSupport, safeRouteConfidence: signals.safeRouteConfidence || 0,');
    return regional(text);
}
function predict(text){
    text=scope(text,'function inferPredictabilitySignals(','function buildPredictabilityScoreEntry(',part=>{
        part=remove(part,'const reliefRegionIds =','const seasonalityStrength =','context.routeIdsByReliefRegion',
            'const paths=addressFields.timing(climateBandId);\n        ');
        part=replaceMeans(part,'navigation',navigation,k=>'context.navigationScores.'+k+', routeIds',
            k=>'paths.mean(context.navigationScores.'+k+')');
        // Use the same mix when a path exists. Otherwise remove the unavailable
        // terms *before* evaluating them, dividing by the surviving weight.
        const mixes=['cadenceStability','cadenceDisruption','cadenceIrregularityBase','temporalTrustBase','ruptureFrequencyBase'];
        for(const name of mixes){
            const start='const '+name+' = clamp01(';
            part=scope(part,start,'\n        );',block=>{
                const terms=block.slice(start.length).trim().split(/\n\s*\+ /);
                const present=terms.filter(t=>navigation.every(k=>!t.includes(k)));
                const weights=items=>sum(items.map(t=>{
                    const m=t.match(/\* (0\.\d+)\)?$/);
                    assert(m,'unrecognised term '+t);
                    return Number(m[1]);
                }));
                M.close(weights(terms),1);
                const retained=weights(present);
                assert(retained>0&&retained<1);
                return start+'paths.ids.length ? (\n            '+terms.join('\n            + ')+
                    ') : (\n            '+present.join('\n            + ')+')/'+retained;
            });
        }
        for(const k of navigation)part=changed(part,k+': roundValue('+k+')',k+': '+k+'===null ? null : roundValue('+k+')');
        return changed(part,'cadenceStability: roundValue(cadenceStability),',
            'navigationSupport: paths.proof, cadenceStability: roundValue(cadenceStability),');
    });
    text=scope(text,'function buildPredictabilityScoreEntry(','function buildPredictabilityRhythmField(',part=>{
        for(const k of navigation)part=changed(part,k+': signals.'+k+' || 0',k+': signals.'+k);
        return changed(part,'cadenceStability: signals.cadenceStability || 0,',
            'navigationSupport: signals.navigationSupport, cadenceStability: signals.cadenceStability || 0,');
    });
    return text;
}
function rhythm(text){
    text=replaceMeans(text,'travel',travel,k=>'context.travelScores.'+k+', routeIds',
        k=>'addressFields.reentry(reliefRegionId,routeIds,context.travelScores.'+k+')');
    return predict(regional(text));
}
function patch(bound,space){
    assert.equal(C.hash(bound.g),space.receipt.packet);
    return {name:'addressFields',api:tables(space,bound.x.c.price.referenceKm),apply(file,text){
        if(file==='phase2/pressure/index.js')return pressure(text);
        if(file==='phase2/rhythm/index.js')return rhythm(text);
        return text;
    }};
}
module.exports={patch,pressure,rhythm,support,tables,navigation};
