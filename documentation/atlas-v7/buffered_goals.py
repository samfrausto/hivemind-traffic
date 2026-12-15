"""Post-audit sensitivity. Conservative destination draw, original notice threshold."""
from pathlib import Path
import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor
import atlas_sweep as A
from atlas_sweep import ROOT, read, save, need, rows, digest

sys.path.insert(0,str(ROOT))
OUT = ROOT/'outputs'/'atlas-notice-buffer'
ARMS = ('masked-acceleration','v7','av-off','av-tight-app')
def stack(arm):
    return 'av-v7' if arm in ARMS[:2] else arm
def reserve_distance(sw):
    original=sw.strict_goals()
    class Buffered(original):
        def _draw(self,k,origin):
            prior=self.notice
            if prior is not None:
                self.notice=(prior[0]+5.,prior[1])
            try:
                return super()._draw(k,origin)
            finally:
                self.notice=prior
    sw.strict_goals=lambda:Buffered
def cell(seed, arm, d):
    from traffic.sumo_link import LinkBrake
    from traffic.la_sandbox import Sandbox
    from experiments import sumo_sweep as sw
    reserve_distance(sw)
    # LinkBrake only uses the previous speed dictionary to qualify and difference its leader.
    # Preserve the previous eligibility keys and substitute current speed to zero that term.
    original=LinkBrake.tick
    step=Sandbox.step
    trace=[]
    seen=[0]
    def omit(self):
        self.speed = {car:self.env.states[car]['speed'] if car in self.env.states else v
                      for car,v in self.speed.items()}
        seen[0]+=1
        return original(self)
    def snapshot(self):
        val=step(self)
        env=self.env
        tick=round((env.time-env.start_time)*10)
        if 12000<=tick<=12200 and tick%5==0:
            api=env.conn.vehicle
            data=[]
            for car in sorted(api.getIDList()):
                x,y=api.getPosition(car)
                if -457<=x<=-167 and -118<=y<=70:
                    data.append([car,round(x,1),round(y,1),round(api.getAngle(car)),int(car in env.hive_treated)])
            trace.append([tick,data])
        return val
    if seed==1:
        Sandbox.step=snapshot
    if arm==ARMS[0]:
        LinkBrake.tick=omit
    save(d/'condition.json',dict(seed=seed,condition=arm,training=False,draw_buffer_m=5.,
         simulator=A.UPSTREAM,commit=A.PIN,observer_sha256=digest(Path(__file__))))
    sys.argv=[str(A.SELF),'cell','--seed',str(seed),'--share','80','--total','1400','--arm',stack(arm),
              '--minutes','40','--measure-from','1200','--out',str(d)]
    A.observe()
    if seed==1:
        save(d/'trace.json',trace)
    save(d/'mask.json',dict(condition=arm,ticks=seen[0]))
    need((arm==ARMS[0])==(seen[0]>0),'mask')
def start(args):
    seed,arm=args
    d=OUT/str(seed)/arm
    d.mkdir(parents=True)
    with (d/'cell.log').open('x',encoding='utf8') as log:
        code=subprocess.run([sys.executable,__file__,str(seed),arm],env=A.ENV,stdout=log,stderr=subprocess.STDOUT).returncode
    if code:
        print(arm,(d/'cell.log').read_text(encoding='utf8',errors='replace')[-1600:])
    return code
def pair(seed):
    from experiments import sumo_sweep as sw
    need(Path.cwd().resolve()==ROOT and seed in (1,2,3),'root or seed')
    need(not subprocess.check_output(['git','diff','--name-only',A.UPSTREAM,'HEAD','--','experiments',
           'traffic','environments','highway_usd','configs','requirements-ci.txt','requirements.txt']),'upstream differs')
    with ThreadPoolExecutor(len(ARMS)) as pool:
        codes=list(pool.map(start,[(seed,a) for a in ARMS]))
    need(codes==[0]*len(ARMS),codes)
    context,fleet={},set()
    report=[]
    for arm in ARMS:
        d=OUT/str(seed)/arm
        check,problems,flags=sw.cell_checks(d,OUT)
        print('CHECK',arm,json.dumps([check,problems,flags]),flush=True)
        legs=rows(d/'leg_ledger.csv')
        car=rows(d/'car_ledger.csv')
        arrived=[r for r in legs if r['status']=='arrived' and 1200<float(r['end_t'])<=2400]
        human=[r for r in car if r['treated']=='0']
        totals=dict(legs_arriving=len(arrived),human_arriving=sum(r['treated']=='0' for r in arrived),
            human_km=sum(float(r['distance_m']) for r in human)/1000,
            human_fuel_kg=sum(float(r['fuel_mg']) for r in human)/1.e6,
            human_standing_pct=100*sum(float(r['standing_steps']) for r in human)/sum(float(r['steps']) for r in human),
            measured_kg_per_arrival=sum(float(r['fuel_mg']) for r in car)/1.e6/max(1,len(arrived)))
        need(len(arrived)>0,arm)
        print('DESTINATIONS',arm,json.dumps(totals),flush=True)
        record=A.score(d,(1400,seed,80,stack(arm)),context,fleet)
        need(read(d/'run.json')['goal_rule']['notice_m']==[1000.,500.],'scoring rule changed')
        record.update(condition=arm,problems=problems,flags=flags,mask=read(d/'mask.json'),goal_rule=read(d/'run.json')['goal_rule'])
        record['metrics'].update(totals)
        print('CONDITION',json.dumps(record),flush=True)
        report.append(record)
        save(d/'hashes.json',{p.name:digest(p) for p in sorted(d.glob('*')) if p.is_file()})
        if seed==1:
            trace=read(d/'trace.json')
            need([t for t,_ in trace]==list(range(12000,12201,5)),'times')
            for t,sample in trace:
                print('CROP',arm,t,json.dumps(sample,separators=(',',':')))
    need(len(report)==4 and len(fleet)==1,'versions')
    save(OUT/str(seed)/'report.json',report)
    need(all(not r['problems'] and not r['flags'] for r in report),'review flags')
if __name__=='__main__':
    seed=int(sys.argv[1])
    if len(sys.argv)==3:
        arm=sys.argv[2]
        need(arm in ARMS and seed in (1,2,3),'arm or seed')
        cell(seed,arm,OUT/str(seed)/arm)
    else:
        pair(seed)
