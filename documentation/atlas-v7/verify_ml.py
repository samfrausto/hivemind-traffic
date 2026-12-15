"""From the root of the pinned Git checkout, using Python 3.11 and Git."""
import csv, io, json, math, statistics, subprocess
from statistics import mean
release='17ea4e41b6aad759786de3617f153ae2446515cb'
def blob(path):
    return subprocess.check_output(['git','show',release+':'+path]).decode('utf-8-sig')
def evidence(path):
    return list(csv.DictReader(io.StringIO(blob('documentation/evidence/'+path))))
rows=evidence('sumo-mappo-v4-stability/held-out-metrics.csv')
groups={c:{int(x['seed']):x for x in rows if x['controller']==c} for c in ('learned','native','scripted')}
seeds=list(range(3210001,3210051))
assert len(rows)==150 and all(sorted(g)==seeds for g in groups.values())
assert all(int(r['steps'])==600 and int(r['agent_transitions'])==2400 and r['nominal_end']=='True' for r in rows)
episodes=json.loads(blob('policies/versions/mappo-v04r2/evaluation.json'))['episodes']
assert len(episodes)==50 and all(float(groups['learned'][e['seed']]['mean_progress_m'])==e['mean_progress_m'] for e in episodes)
for name,g in groups.items():
    print(name,'metres',mean(float(x['mean_progress_m']) for x in g.values()),
          'passes',sum(int(x['driving_pass_completed']) for x in g.values()),
          'overrides',sum(int(x['interventions']) for x in g.values()),
          'collision vehicles',sum(int(x['collision_vehicles']) for x in g.values()))
for ref in ['native','scripted']:
    v=lambda c,s:float(groups[c][s]['mean_progress_m'])
    d=[v('learned',s)-v(ref,s) for s in seeds]
    m=mean(d)
    half=2.009575*statistics.stdev(d)/math.sqrt(len(d))
    print(ref,'paired metres',m,'95% t',m-half,m+half,'wins',sum(x>0 for x in d),
          '% of reference',100*m/mean(v(ref,s) for s in seeds))
v5=evidence('highway-environment-v05/results/paired-validation.csv')
assert len(v5)==24 and len({r['seed'] for r in v5})==24
for side in ['initial','final']:
    tot=lambda k:sum(int(r[side+'_'+k]) for r in v5)
    print(side,'stable',tot('stable_merges'),'/',tot('merge_target_count'),
        'pooled override %',100*tot('overrides')/tot('agent_steps'),
        'case mean %',100*mean(float(r[side+'_intervention_fraction']) for r in v5))
