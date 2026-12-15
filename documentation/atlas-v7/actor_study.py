"""Test the fixed v04r2 policy under local V2V, radio silence and masked actor input.
Only actor inputs change for masked. Only communication mode changes for silent.
Run with full Git history on a clean branch, using the versioned CPU requirements.
"""
import copy, csv, hashlib, io, json, os, statistics, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RELEASE = '17ea4e41b6aad759786de3617f153ae2446515cb'
TRAIN = 'bd59d2f008c4c59615276c759377562fc339e826'
ROOT = Path(__file__).resolve().parents[2]
FRESH = '--fresh' in sys.argv
OUT = ROOT / 'outputs' / ('atlas-fresh' if FRESH else 'atlas-actor')
SRC = OUT / 'source'
MODEL = 'policies/versions/mappo-v04r2/'
ARMS = ('learned', 'silent', 'masked', 'scripted', 'native')
KNOWN = list(range(3210001, 3210051))
SEEDS = list(range(4210001,4210101)) if FRESH else KNOWN
if FRESH:
    ARMS = ARMS[:-1]
def require(ok, message):
    if not ok:
        raise RuntimeError(str(message))
def git(*cmd):
    return subprocess.check_output(['git', *cmd], cwd=ROOT)
def blob(path):
    return git('show', RELEASE + ':' + path)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def dump(data):
    return json.dumps(data, allow_nan=False, separators=(',', ':'), default=lambda x:x.item())
def save(name, data):
    (OUT / name).write_text(dump(data)+'\n', encoding='utf8')

def init():
    global np, torch, actor, base, backend_class, environment_class, Metrics, tc
    sys.path.insert(0, str(SRC))
    import numpy as np
    import torch
    from traci import constants as tc
    from environments.sumo_mappo_env import SumoMappoEnv
    from traffic.mappo_sumo import MappoSumoBackend
    from experiments.sumo_mappo_rollout import EpisodeMetrics
    class Observed(MappoSumoBackend):
        # Append a single passive field to the existing vehicle subscription.
        def _advance(self):
            v = self.connection.vehicle
            subscribe = v.subscribe
            def with_fuel(vid, fields):
                return subscribe(vid, [*fields, tc.VAR_FUELCONSUMPTION])
            v.subscribe = with_fuel
            try:
                return super()._advance()
            finally:
                v.subscribe = subscribe
    backend_class, environment_class, Metrics = Observed, SumoMappoEnv, EpisodeMetrics
    torch.set_num_threads(1)
    actor = torch.jit.load(str(OUT / 'policy.pt'), map_location='cpu').eval()
    base = json.loads((OUT / 'training-config.json').read_bytes())['environment']

def run(spec):
    seed, arm = spec
    cfg = copy.deepcopy(base)
    if arm == 'silent':
        cfg['communication']['mode'] = 'none'
    backend = backend_class(cfg)
    env = environment_class(cfg, backend_factory=lambda: backend)
    env.control_mode = 'native' if arm == 'native' else 'policy'
    metrics = Metrics(seed)
    from collections import Counter
    audit = Counter(dict(local=0,sumo=0,both=0,speed_only=0,other=0,changed_01=0,changed_05=0))
    absolute = 0.
    trace, m, fuel, cm, cf, hard, steps, slots, collisions, teleport = [], 0., 0., 0., 0., 0, 0, 0, 0, 0
    ids = ['agent_'+str(k) for k in range(4)] + ['background_initial_0_1']
    def snapshot(t):
        if seed == SEEDS[0] and t % 5 == 0:
            states = env._result.states
            trace.append([[round(states[c]['x'],2),states[c]['lane_index']] if c in states else None for c in ids])
    try:
        obs, _ = env.reset(seed=seed)
        demand = sha((backend.episode_directory/'demand.rou.xml').read_bytes())
        initial = sha(json.dumps(env._result.states, sort_keys=True).encode())
        vehicle = backend.connection.vehicle
        model = vehicle.getEmissionClass('agent_0')
        require('1.27.1' in str(backend.version), backend.version)
        snapshot(0)
        for t in range(1, 601):
            agents = list(env.agents)
            if not agents:
                break
            x = np.stack([obs[a] for a in agents])
            require(x.shape[1] == 81, x.shape)
            slots += int((x[:,40:81:8] > .5).sum())
            if arm == 'masked':
                x[:,33:81] = 0.
            if arm == 'scripted':
                act = {a:env.scripted_action(a, cooperative=False) for a in agents}
            elif arm == 'native':
                act = {a:np.asarray([4.5/3.25-1.,0.], dtype=np.float32) for a in agents}
            else:
                with torch.inference_mode():
                    act = dict(zip(agents, actor(torch.from_numpy(x)).numpy()))
            prev = env._result.states
            obs, rewards, _, _, infos = env.step(act)
            metrics.add(dict(rewards=rewards, infos=infos))
            for info in infos.values():
                if info['safety_intervention']:
                    local = bool(info['local_safety_intervention'])
                    sim = bool(info['sumo_safety_intervention'])
                    audit['local'] += int(local)
                    audit['sumo'] += int(sim)
                    audit['both'] += int(local and sim)
                    speed = set(info['safety_reasons']) == {'speed_ceiling'} and not sim
                    audit['speed_only' if speed else 'other'] += 1
                if info['realized_acceleration_m_s2'] is not None and info['requested_acceleration_m_s2'] is not None:
                    gap = abs(float(info['realized_acceleration_m_s2'])-float(info['requested_acceleration_m_s2']))
                    absolute += gap
                    audit['changed_01'] += int(gap > .1)
                    audit['changed_05'] += int(gap > .5)
            snapshot(t)
            current = env._result
            collisions += len(current.collisions)
            teleport += len(current.teleported)
            sub = vehicle.getAllSubscriptionResults()
            for vid, state in current.states.items():
                if vid not in prev:
                    continue   # do not count the insertion step as travel
                distance = state['distance'] - prev[vid]['distance']
                mg = sub[vid][tc.VAR_FUELCONSUMPTION] * .1
                require(distance >= -1.e-6 and mg >= 0, (seed, arm, distance, mg))
                m += distance
                fuel += mg
                steps += 1
                hard += int(state['acceleration'] < -3.)
                if vid.startswith('agent_'):
                    cm += distance
                    cf += mg
        r = metrics.result()
        ch = env.communication.telemetry()
        if seed == SEEDS[0]:
            save(arm+'-trace.json', trace)
        result = dict(seed=seed, arm=arm, demand=demand, start=initial, sumo=backend.version, emission=model,
            end=r['nominal_end'], ticks=r['steps'], decisions=r['agent_transitions'], metres=r['mean_progress_m'],
            passed=r['driving']['pass_completed'], interventions=r['interventions'], contact_cars=r['collision_vehicles'],
            collision_reports=collisions, teleports=teleport, overspeed=r['overspeed_steps'],
            cooperative_steps=r['driving']['applied_cooperative_steps'], jerk=r['driving']['mean_abs_jerk_m_s3'],
            messages=ch['delivered_messages'], observed_slots=slots, fleet_steps=steps, cars=len(current.states),
            hard_1k=1000*hard/steps, fleet_km=m/1000, fuel_g=fuel/1000, g_per_km=fuel/m,
            controlled_km=cm/1000, controlled_g=cf/1000, controlled_g_per_km=cf/cm)
        result.update(reason_counts=r['driving']['shield_reason_counts'],audit=dict(audit),
                      mean_abs_action_error=absolute/result['decisions'])
        require(audit['local']+audit['sumo']-audit['both']==result['interventions'], 'intervention count')
        if arm == 'silent':
            require(ch['delivered_messages']==slots==result['cooperative_steps']==0, result)
        elif arm in ('learned','masked'):
            require(ch['delivered_messages']>0 and slots>0, result)
        save(str(seed)+'-'+arm+'.json',result)
        return result
    finally:
        env.close()

def main():
    require(Path.cwd().resolve() == ROOT and not OUT.exists(), 'run once from a clean root')
    OUT.mkdir(parents=True)
    # Extract an unmodified, pinned environment without changing the active branch.
    git('worktree','add','--detach', str(SRC), TRAIN)
    manifest = json.loads(blob(MODEL+'manifest.json'))
    require(manifest['source_commit']==TRAIN, 'source')
    require(sha(git('show',TRAIN+':environments/sumo_mappo_env.py').replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')) == manifest['source_environment_sha256'], 'environment')
    for name, spec in manifest['files'].items():
        require(name in ['policy.pt','training-config.json','contract.json','evaluation.json'], name)
        data = blob(MODEL+name)
        require(sha(data)==spec['sha256'] and len(data)==spec['bytes'], name)
        (OUT/name).write_bytes(data)
    require(json.loads((OUT/'training-config.json').read_bytes())['evaluation']['test_seeds']==KNOWN,'seed list')
    require(json.loads((OUT/'contract.json').read_bytes())['message_slice']==[33,81], 'input contract')
    original = {(int(v['seed']), v['controller']):v for v in csv.DictReader(io.StringIO(blob(
        'documentation/evidence/sumo-mappo-v4-stability/held-out-metrics.csv').decode('utf-8-sig')))}
    rows = []
    with ProcessPoolExecutor(max_workers=3, initializer=init) as pool:
        for r in pool.map(run, [(s,a) for s in SEEDS for a in ARMS]):
            rows.append(r)
            print('ROW',dump(r),flush=True)
            if len(rows) == len(ARMS):
                for a in ARMS:
                    print('TRACE',a,(OUT/(a+'-trace.json')).read_text().strip(),flush=True)
    require(len(rows)==len(ARMS)*len(SEEDS), 'missing arms')
    for seed in SEEDS:
        group=[r for r in rows if r['seed']==seed]
        require(len({(r['demand'],r['start'],str(r['sumo']),r['emission']) for r in group})==1, seed)
    agreement = {}
    for a in ([] if FRESH else ['learned','native','scripted']):
        def matches(r):
            old=original[r['seed'],a]
            return (abs(r['metres']-float(old['mean_progress_m']))<1.e-5 and r['passed']==int(old['driving_pass_completed'])
                    and r['interventions']==int(old['interventions']) and r['contact_cars']==int(old['collision_vehicles']))
        agreement[a] = sum(matches(r) for r in rows if r['arm']==a)
    print('MATCHES', dump(agreement),flush=True)
    require(all(r['end'] and r['ticks']==600 and r['decisions']==2400 for r in rows),'incomplete episode retained')
    for a in ARMS:
        arm = [r for r in rows if r['arm']==a]
        print('MEANS',a,dump({k:statistics.mean(r[k] for r in arm) for k in
            ['metres','passed','interventions','contact_cars','g_per_km','fleet_km','controlled_g_per_km','hard_1k','jerk']}))
    if FRESH:
        intervals={}
        for k in ['interventions','g_per_km','metres','fleet_km']:
            diffs=[rows[i][k]-rows[i+1][k] for i in range(0,len(rows),len(ARMS))]
            m=statistics.mean(diffs)
            error=2.626405*statistics.stdev(diffs)/10.
            intervals[k]=[m,m-error,m+error]
        print('FRESH99',dump(intervals))
        save('paired99.json',intervals)
    save('complete.json', dict(arm_order=ARMS, archived_agreement=agreement, records=rows))
if __name__=='__main__':
    main()
