"""Development runs on the upstream commit. From its clean checkout:
python -m pip install -r requirements-ci.txt
python documentation/atlas-v7/atlas_sweep.py plan
python documentation/atlas-v7/atlas_sweep.py pilot --jobs 2
python documentation/atlas-v7/atlas_sweep.py extend --jobs 2
A new tag is required if a cell was interrupted. Use --tag to keep previous evidence.
The wrapper is supplied for validation on a SUMO host. Never label these as held-out seeds.
"""
import argparse, csv, gzip, hashlib, json, math, os, statistics, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

UPSTREAM = '49bac2b259b7ab024aa1ce4d98c9f8b0363e921c'
ROOT = Path(__file__).resolve().parents[2]
PIN = subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=ROOT).strip()
SW = 'experiments/sumo_sweep.py'
SELF = Path(__file__).resolve()
PY = sys.executable
ENV = dict(os.environ, HIVEMIND_JUNCTION_HOLD='1', PYTHONHASHSEED='0', OMP_NUM_THREADS='1',
           MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
ARMS = ['av-off','av-tight-app','av-v6','av-v7']
OUT = ROOT/'outputs'/'sumo-sweep'
def need(ok, what):
    if not ok:
        raise ValueError(str(what))
def read(p):
    return json.loads(p.read_text(encoding='utf-8'))
def rows(p):
    with p.open(newline='',encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def save(p, data):
    p.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def cli(*args):
    return subprocess.run([PY,SW,*map(str,args)],env=ENV).returncode
def observe():
    # Observe missed events without changing behavior. This logs the road at detection.
    sys.path.insert(0,str(ROOT))
    from traffic.goal_legs import GoalLegs
    from experiments import sumo_sweep as sw
    target = Path(sys.argv[sys.argv.index('--out')+1])
    normal = GoalLegs._missed
    events = []
    def missed(self,leg,car):
        normal(self,leg,car)
        lane = self._last_state.get(car,{}).get('lane_id') or ''
        events.append([float(self.t),car,int(leg.leg),lane.rsplit('_',1)[0]])
    GoalLegs._missed = missed
    sw.main()
    save(target/'miss-events.json',events)
    (target/'wrapper.sha256').write_text(digest(SELF))
def one(d, spec):
    t,s,p,a = spec
    if d.exists():
        need((d/'wrapper.sha256').is_file() and (d/'wrapper.sha256').read_text()==digest(SELF),
             ('Unverified prior run. Preserve and use a new tag.',d))
        return 0
    d.mkdir(parents=True)
    cmd=[PY,str(SELF),'cell','--seed',str(s),'--share',str(p),'--total',str(t),'--arm',a,
         '--minutes','40','--measure-from','1200','--out',str(d)]
    with (d/'cell.log').open('x',encoding='utf-8') as log:
        return subprocess.run(cmd,env=ENV,stdout=log,stderr=subprocess.STDOUT).returncode
def score(d, spec, context, fleet):
    t,s,p,a=spec
    r,b,assigned,slots,events=[read(d/f'{k}.json') for k in ['run','burden','assignment','treated','miss-events']]
    need((r['total'],r['seed'],r['share'],r['arm'])==spec,d)
    need(r['code']=={'commit':PIN,'dirty':False} and r['junction_hold']['on'],d)
    need(r['minutes']==40 and r['measure_from_s']==1200 and b['H_s']==2400 and b['comparison_valid'],d)
    need('1.27.1' in str(r['sumo_version']) and r['emission_class'] and b['inputs_sha'],d)
    need(not (d/'failed.json').exists(),d)
    with gzip.open(d/'samples.csv.gz','rt') as f:
        need(sum(1 for _ in f)>1,d)
    car,legs=rows(d/'car_ledger.csv'),rows(d/'leg_ledger.csv')
    need(len(car)==r['placed'] and len(legs)==r['legs_driven'],d)
    need(assigned['N']==t and assigned['k']==int(t*p/100+.5),d)
    need(set(slots)==set(assigned['ranking'][:assigned['k']]) and len(slots)==assigned['k'],d)
    shared=[b['inputs_sha'],b['cohort_sha'],r['placed'],assigned['ranking'],sorted(c['slot'] for c in car)]
    need(context.setdefault((t,s),shared)==shared,('different inputs',d))
    need(context.setdefault((t,s,p),slots)==slots,('different treatment',d))
    fleet.add(json.dumps([r['sumo_version'],r['emission_class'],r['drivers']],sort_keys=True))
    def total(k,group=car):
        return sum(float(c[k]) for c in group)
    steps,km,mg=total('steps'),total('distance_m')/1000,total('fuel_mg')
    need(km>0 and steps>0 and mg>0,d)
    humans={c['car'] for c in car if not int(c['treated'])}
    h=[g for g in legs if g['car'] in humans]
    starts=[g for g in h if 1200<=float(g['start_t'])<2400]
    exposure=[g for g in h if float(g['start_t'])<2400 and (not g['end_t'] or float(g['end_t'])>1200)]
    ev=[edge for u,c,_,edge in events if c in humans and 1200<float(u)<=2400]
    need(total('missed_splits',legs)==len(events) and starts and exposure,d)
    rate=lambda g:100*total('missed_splits',g)/len(g)
    result=dict(vkm_per_h=km*3,km=km,fuel_kg=mg/1e6,litres_per_100_km=100*mg/(742000*km),
        standing_pct=100*total('standing_steps')/steps,hard_1k=1000*total('hard_brakes_3')/steps,
        harsh_1k=1000*total('hard_brakes_4_5')/steps,jerk_1k=1000*total('jerk_over_10')/steps,
        missed_100_window=100*len(ev)/len(exposure),missed_100_starts=rate(starts),missed_100_all=rate(h),
        window_events=len(ev),exposed_human_legs=len(exposure),start_human_legs=len(starts),
        detected_w969805084=ev.count('w969805084'),detected_w519326495=ev.count('w519326495'),
        collisions=max(r['sumo_collisions_total'],r['safety']['collisions']),teleports=r['sumo_teleports'])
    need(all(map(math.isfinite,result.values())),d)
    return dict(total=t,seed=s,share=p,arm=a,inputs_sha=b['inputs_sha'],placed=r['placed'],
                treated=r['treated'],metrics=result)
def analyze(records):
    groups={}
    for r in records:
        groups.setdefault((r['total'],r['seed']),{})[r['arm']]=r['metrics']
    out=[]
    for t in sorted({t for t,_ in groups}):
        group=[g for (n,s),g in sorted(groups.items()) if n==t]
        n=len(group)
        for test,ref in [('av-v7',a) for a in ARMS[:-1]]+[('av-off','none')]:
            for k in group[0][test]:
                diffs=[g[test][k]-g[ref][k] for g in group]
                m=statistics.mean(diffs)
                margin={3:4.302653,10:2.262157}[n]*statistics.stdev(diffs)/math.sqrt(n)
                out.append(dict(total=t,test=test,control=ref,metric=k,n=n,seed_order_deltas=diffs,
                                mean_difference=m,exploratory_t95=[m-margin,m+margin]))
    return out
def main():
    import re
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['plan','pilot','extend'])
    parser.add_argument('--tag',default='atlas-v7-20261215')
    parser.add_argument('--jobs',type=int,default=2)
    a=parser.parse_args()
    need(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',a.tag) and a.jobs>0,'tag or job count')
    git=lambda *cmd:subprocess.check_output(['git',*cmd],text=True).strip()
    need(Path.cwd().resolve()==ROOT, 'Run in checkout root')
    need(not git('diff','--name-only',UPSTREAM,'HEAD','--','traffic','experiments','environments',
                 'highway_usd','configs','requirements-ci.txt','requirements.txt'),'pinned simulator sources differ')
    need(git('rev-parse','HEAD')==PIN and not git('status','--porcelain','--untracked-files=no'),'clean pinned checkout required')
    full=a.mode=='extend'
    totals=[1400,2000,250,500] if full else [1400]
    n=10 if full else 3
    if a.mode=='plan':
        for ts,num in [([1400],3),([1400,2000,250,500],10)]:
            need(cli('plan','--totals',*ts,'--shares',0,80,'--arms',*ARMS,'--seeds',num,'--minutes',40,'--measure-from',1200,'--jobs',a.jobs)==0,'plan')
        return
    root=OUT/a.tag
    smoke=a.tag+'-smoke'
    if not (OUT/smoke/'atlas-smoke-ok').exists():
        need(not (OUT/smoke).exists(),'Preserve failed smoke and choose a new tag')
        need(cli('smoke','--jobs',min(a.jobs,2),'--tag',smoke)==0,'inspect smoke flags')
        need(len(rows(OUT/smoke/'checks.csv'))==27 and len(rows(OUT/smoke/'cells.csv'))==27,'unexpected smoke size')
        (OUT/smoke/'atlas-smoke-ok').write_text(PIN)
    need((OUT/smoke/'atlas-smoke-ok').read_text()==PIN,'wrong smoke version')
    specs=[(t,s,p,arm) for t in totals for s in range(1,n+1) for p in [0,80] for arm in (ARMS if p else ['none'])]
    want={root/f'n{t:04d}'/f'seed-{s:02d}'/f'p{p:03d}'/arm:(t,s,p,arm) for t,s,p,arm in specs}
    root.mkdir(parents=True,exist_ok=True)
    need(set(root.glob('n*/seed-*/p*/*'))<=set(want),'extra cell')
    save(root/f'expected-{n}.json',specs)
    with ThreadPoolExecutor(a.jobs) as jobs:
        codes=list(jobs.map(one,want.keys(),want.values()))
    need(not any(codes) and set(root.glob('n*/seed-*/p*/*'))==set(want),'missing or failed cells')
    need(cli('collect','--tag',a.tag)==0,'collect')
    strict=cli('check','--tag',a.tag,'--strict')
    need(len(rows(root/'cells.csv'))==len(want)==len(rows(root/'checks.csv')),'missing rows')
    context,fleet={},set()
    records=[score(d,v,context,fleet) for d,v in want.items()]
    need(len(fleet)==1,'mixed versions, emissions or drivers')
    checksums={str(f.relative_to(root)):digest(f) for d in want for f in sorted(d.glob('*')) if f.is_file()}
    save(root/f'atlas-{n}.json',dict(source=PIN,simulator=UPSTREAM,wrapper_sha256=digest(SELF),strict_exit=strict,
         environment=json.loads(next(iter(fleet))),cells=records,paired=analyze(records),sha256=checksums))
    need(strict==0,'review checks.csv before inference, adverse cases retained')
    print('Development analysis saved in',root)
if __name__=='__main__':
    if sys.argv[1:2]==['cell']:
        observe()
    else:
        main()
