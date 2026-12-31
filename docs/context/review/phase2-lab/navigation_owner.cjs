'use strict';
// Supply the authenticated direct-lane clock to every interpretation and replay.
// Keep the original coarse thresholds and both coarse projections as diagnostics.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const {changed}=require('./recovery_owner.cjs');
const N=require('./navigation_clock.cjs');
const S=require('./profile_space.cjs');
const L=require('./profile_local.cjs');
const R=require('./reentry_checks.cjs');
function patch(source,space,nav){
    const {x,g}=source.bound;
    const rhythmSeed=x.c.v.w.streams.rhythmSeed;
    const model=x.p.createPhase2InputBundle({macroGeographyPackage:g});
    const expected=C.hash(model);
    const canonical=x.p.bindMacroRouteCarriers(g.macroRoutes,x.p.createPhase2RecordBindingLayer(model));
    const truth=new Map(canonical.map(q=>[q.routeId,C.hash(q)]));
    const {intervals}=structuredClone(nav);
    const used={calls:0,rows:0};
    const api=Object.freeze({
        bind(input,seed){
            assert.equal(seed,rhythmSeed);
            const {phase2InputBundle,inputBundle}=input;
            assert.equal(C.hash(inputBundle??phase2InputBundle),expected,'navigation calendar source');
            if(phase2InputBundle&&inputBundle&&inputBundle!==phase2InputBundle)
                assert.equal(C.hash(phase2InputBundle),expected);
            used.calls++;
            return (route,signal)=>{
                assert.equal(C.hash(route),truth.get(route.routeId),'wrong macro path');
                const q=intervals.get(route.routeId);
                assert(q&&Object.hasOwn(q.scores,signal));
                used.rows++;
                return {clock:q.clock,current:q.scores[signal]};
            };
        }
    });
    function apply(file,text){
        if(file!=='phase2/rhythm/index.js')return text;
        const path='pathWeather: new Map(((input.phase2InputBundle || input.inputBundle)?.rootSupport?.marinePathWeather || [])';
        text=changed(text,path,'directClock: laneTime.bind(input,deterministicSeed),\n                    '+path);
        const old='const pathTiming = pathWeather && { ...pathWeather, value: inferNavigationSignals(macroRoute, context, pathWeather)[signalKey] };';
        text=changed(text,old,[
            'const {clock,current}=context.directClock(macroRoute,signalKey);',
            "if(!pathWeather)throw new Error('missing weather trace');",
            'const pathTiming = {...pathWeather, clock, value:roundValue(current),',
            '    coarse:signals[signalKey], coarsePath:inferNavigationSignals(macroRoute,context,pathWeather)[signalKey]};'
        ].join('\n            '));
        text=changed(text,'buildNavigationScoreEntry(macroRoute, signalKey, signals[signalKey], signals, pathTiming)',
            'buildNavigationScoreEntry(macroRoute, signalKey, current, signals, pathTiming)');
        text=changed(text,"derivationMode: 'coarse_route_timing_from_storm_and_structural_context'",
            "derivationMode: 'observed_direct_window_and_coincident_marine_gale'");
        const descriptions=[
            ['Coarse navigation-window reliability timing from storm cadence and structural route context only.',
                'Share of the observed year with an open direct lane and no gale on its marine trace.'],
            ['Coarse blocked-interval timing from storm cadence and chokepoint route context only.',
                'Share of the observed year with no joint physical access along this direct lane.'],
            ['Coarse safe-route interval timing from storm cadence and structural route context only.',
                'Longest continuous open interval without a gale on this marine trace, as a share of the year.']
        ];
        for(const [a,b] of descriptions)text=changed(text,a,b);
        return text;
    }
    assert.equal(space.routes.size,intervals.size);
    return {name:'laneTime',api,apply,used};
}
function prepare(source,more=[]){
    const space=S.load(source.bound);
    const nav=N.load(source.bound,space);
    const owner=patch(source,space,nav);
    const bound=R.register(source,[owner,...more]);
    return {bound,control:L.configure(bound,space),nav,owner};
}
module.exports={patch,prepare};
