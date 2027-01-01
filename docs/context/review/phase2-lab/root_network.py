"""All-pairs reach, physical terminals and actual lane decisions, owned by a single world."""
import json
from pathlib import Path
import subprocess
import sys
from root_weather import Steps,read,emit,Planet
from route_state import load,seal
import axis_reach
import route_origins
import axis_routes
import cut_clock
import cut_routes
import cut_verify
import approach_loss
import route_cells
import supply_search
import site_resource
import strategy_land
import profile_footprints
import recovery_surface
import island_lines

HOME=Path(__file__).parent


def node(script,*args,data=None):
    flags=['--max-old-space-size=5632'] if script=='root_engine' else []
    command=['node',*flags,HOME/(script+'.cjs'),*args]
    b=b'' if data is None else json.dumps(data,allow_nan=False,separators=(',',':')).encode()
    return json.loads(subprocess.check_output(command,input=b))


def context(out,p,air,records):
    r,c,q=air['atmosphere'],air['environment'],air['weather']
    item=((r,c['environment'],c['shores'],c['physics']),c['bearing'],r['weather'])
    assert records['i']==q['i']==q['seed']
    state=load(out,p,q['seed'],measured=(item,q,records['proof']))
    state.generated={}
    return state


class Transport:
    def __init__(self,out,state,steps):
        self.out=out
        self.s=state
        self.steps=steps

    def stage(self,key,fn,*args):
        data=self.s.generated
        if key in data:
            raise ValueError('duplicate evidence '+key)
        result=self.steps.call(key,fn,*args)
        self.record(key,result)
        return data[key]

    def project(self,key):
        return self.stage(key,node_with_data,key,self.out,self.s.generated)

    def record(self,key,result):
        if key in self.s.generated:
            raise ValueError('duplicate evidence '+key)
        self.s.generated[key]=json.loads(json.dumps(result,allow_nan=False))
        seal(self.s,key)
        emit(self.out/(key+'.json'),result)

    def geometry(self):
        self.stage('axis-reach',axis_reach.survey,self.s,False)
        self.stage('route-origins',route_origins.describe,self.s)
        self.project('axis-price')
        self.st=self.steps.call('axis-graph',axis_routes.setup,self.s)
        self.stage('axis-routes',axis_routes.scan,self.st,False)

    def delivery(self):
        self.project('cut-records')
        self.stage('approach-loss',approach_loss.scan,self.s)
        self.stage('route-cells',route_cells.dense,self.s)
        block=self.steps.call('anchors',node_with_data,'supply-keys',self.out,self.s.generated)
        self.record('route-guard',block['source'])
        self.record('supply-keys',block['keys'])
        self.stage('supply-search',supply_search.calculate,self.s)

    def areas(self):
        s=self.s
        self.stage('strategy-land',strategy_land.analyze,s)
        a=self.stage('site-resource',site_resource.make,s,self.out)
        self.stage('island-lines',island_lines.analyze,s)
        self.stage('profile-footprints',profile_footprints.measured,self.out,s.p,s.s,s.source[0])
        self.stage('recovery-surface',recovery_surface.measured,self.out,s.p,s.s,s.source[0][0][0],a)

    def cuts(self):
        self.stage('cut-clock',cut_clock.scan,self.st)
        self.stage('cut-routes',cut_routes.scan,self.st,False)
        self.stage('cut-verify',cut_verify.replay,self.st)


def node_with_data(key,out,data):
    return node('root_transport',key,out,data=data)


if __name__=='__main__':
    out=Path(sys.argv[1])
    steps=Steps()
    s=context(out,Planet(),read(out/'climate.json'),read(out/'records.json'))
    t=Transport(out,s,steps)
    t.geometry()
    t.cuts()
    t.delivery()
    print(json.dumps(steps.elapsed,allow_nan=False,indent=1))
