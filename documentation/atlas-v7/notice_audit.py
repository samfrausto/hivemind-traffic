"""Reconcile raw post-run LA ledgers. Does not edit or rerun a simulation.
Pass an extraction directory containing either three leader-study ZIPs or the pilot.
"""
import csv, json, sys, math
from pathlib import Path
def read(p):
    return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))
def check(ok, why):
    if not ok:
        raise ValueError(why)
def inspect(d):
    cfg=read(d/'run.json')
    seed=cfg['seed']
    if cfg['minutes']!=40 or cfg['total']!=1400:
        return None
    arm=read(d/'condition.json')['condition'] if (d/'condition.json').exists() else cfg['arm']
    a=rows(d/'car_ledger.csv')
    legs=rows(d/'leg_ledger.csv')
    raw=rows(d/'legs.csv')
    ev=read(d/'miss-events.json')
    check(len(a)==cfg['placed'] and len(legs)==len(raw)==cfg['legs_driven'],(seed,arm,'lengths'))
    check(cfg['measure_from_s']==1200 and cfg['junction_hold']['on'] and cfg['burden']['comparison_valid'], 'protocol')
    check(len(ev)==sum(int(v['missed_splits']) for v in legs),'all missed events')
    h={r['car'] for r in a if not int(r['treated'])}
    cases={(v['car'],int(v['leg'])):v for v in raw}
    check(len(cases)==len(raw),'car-leg keys')
    warnings=[]
    arrived=[v for v in legs if v['status']=='arrived' and 1200<float(v['end_t'])<=2400]
    exposures=[v for v in legs if float(v['start_t'])<2400 and float(v['end_t'])>1200]
    events=[(t,c,k,e) for t,c,k,e in ev if 1200<t<=2400 and c in h]
    for v in legs:
        k=int(v['leg'])
        if k<1 or not v['first_split_notice_m'] or int(v['first_split_lanes'])<1:
            continue
        base,per=cfg['goal_rule']['notice_m']
        threshold=base+per*int(v['first_split_lanes'])
        rem=float(v['first_split_notice_m'])
        if rem+1>=threshold:
            continue
        c=v['car']
        prev=cases[c,k-1]
        now=cases[c,k]
        same=prev['goal_edge']==now['start_edge']
        over=round(float(now['start_pos'])-float(prev['goal_pos']),2) if same else None
        warnings.append(dict(car=c,leg=k,human=c in h,t=float(v['start_t']),end=float(v['end_t']),
               counted=int(v['counted']),edge=now['start_edge'],start_m=float(now['start_pos']),
               planned_m=float(prev['goal_pos']),same_edge=same,overshoot_m=over,
               required=threshold,actual=rem,deficit_m=round(threshold-rem,2),
               exposed=v in exposures,misses=int(v['missed_splits']),finished=v in arrived))
    check(len(warnings)==cfg['goal_rule']['driven_legs_short_of_notice'],'flags')
    total=lambda c,key:sum(float(v[key]) for v in c)
    humans=[v for v in a if v['car'] in h]
    km=total(a,'distance_m')/1000
    kg=total(a,'fuel_mg')/1e6
    denom=sum(v['car'] in h for v in exposures)
    check(km>0 and kg>0 and denom>0 and len(arrived)>0,'metric denominators')
    result=dict(arm=arm,seed=seed,source=cfg['code'],sumo=cfg['sumo_version'],emissions=cfg['emission_class'],
        inputs=cfg['burden']['inputs_sha'],placed=len(a),humans=len(h),legs=len(legs),goals=cfg['goal_rule'],
        events=len(events),human_exposed=denom,detected_969805084=sum(e=='w969805084' for t,c,k,e in events),
        detected_519326495=sum(e=='w519326495' for t,c,k,e in events),raw_flags=warnings,
        other_flags=dict(collisions=max(cfg['sumo_collisions_total'],cfg['safety']['collisions']),
           teleports=cfg['sumo_teleports'],routing_failures=cfg.get('reroute_failures',0),
           human_settings=cfg['driver_settings_changed']['regular']),
        metrics=dict(legs_arriving=len(arrived),human_arriving=sum(v['car'] in h for v in arrived),
           human_km=total(humans,'distance_m')/1000,human_fuel_kg=total(humans,'fuel_mg')/1e6,
           human_standing_pct=100*total(humans,'standing_steps')/total(humans,'steps'),
           measured_kg_per_arrival=kg/len(arrived),km=km,fuel_kg=kg,litres_per_100_km=100*kg/(.742*km),
           hard_1k=1000*total(a,'hard_brakes_3')/total(a,'steps'),
           harsh_1k=1000*total(a,'hard_brakes_4_5')/total(a,'steps'),
           jerk_1k=1000*total(a,'jerk_over_10')/total(a,'steps'),
           standing_pct=100*total(a,'standing_steps')/total(a,'steps'),
           missed_100_window=100*len(events)/denom))
    print('LEDGER',json.dumps(result,separators=(',',':')),flush=True)
    return result
if __name__=='__main__':
    reports=[]
    for p in sorted(Path(sys.argv[1]).rglob('leg_ledger.csv')):
        if (p.parent/'run.json').is_file():
            r=inspect(p.parent)
            if r is not None:
                reports.append(r)
    check(len(reports)==int(sys.argv[2]),'incomplete extraction')
    check(len(set((r['arm'],r['seed']) for r in reports))==len(reports),'duplicate cells')
    for s in (1,2,3):
        check(len({r['inputs'] for r in reports if r['seed']==s})==1,'inputs')
    print('RECONCILED',len(reports),'rows. Flags retained:',sum(len(r['raw_flags']) for r in reports))
