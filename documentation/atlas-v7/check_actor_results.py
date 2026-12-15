"""Recompute all four planned contrasts and check the preserved actor rows, offline.
Run python documentation/atlas-v7/check_actor_results.py from a downloaded branch or clone.
Optional CLI argument: folder containing complete.json from actor_study.py --fresh.
"""
import json, math, statistics, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_text(encoding="utf8"))
def require(ok, context):
    if not ok:
        raise ValueError(str(context))
def close(a,b):
    return math.isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-8)
def calc(rows, name):
    n = 100 if name=="fresh" else 50
    begin = 4210001 if n==100 else 3210001
    arms = ["learned","silent","masked","scripted"] + (["native"] if n==50 else [])
    table = {(r["seed"],r["arm"]):r for r in rows}
    require(len(table)==len(rows)==len(arms)*n, "missing or duplicate keys")
    cases = []
    for seed in range(begin, begin+n):
        case={arm:table[seed,arm] for arm in arms}
        key=lambda r:(r["start"],r["demand"],r["emission"],tuple(r["sumo"]))
        require(len(set(map(key,case.values())))==1,seed)
        for arm,r in case.items():
            require(r["ticks"]==600 and r["end"] and r["decisions"]==2400,(seed,arm))
            require(close(r["fuel_g"]/r["fleet_km"],r["g_per_km"]), "fuel")
            require(close(r["controlled_km"]*250,r["metres"]), "progress")
            require(close(r["controlled_g"]/r["controlled_km"],r["controlled_g_per_km"]),"actor fuel")
            require((arm=="silent")==(r["messages"]==0), "channel")
            if n==100:
                a=r["audit"]
                require(a["local"]+a["sumo"]-a["both"]==r["interventions"]==a["speed_only"]+a["other"],"override union")
        cases.append(case)
    return cases
def check(name):
    p=read(HERE/("actor-"+name+".json"))
    cases=calc(p["rows"],name)
    n=len(cases)
    key,crit=("t99",2.626405) if n==100 else ("t95",2.00957524)
    print(name,n,"matched seeds")
    for other,summary in p["comparisons"].items():
        for k in ["interventions","g_per_km","metres","fleet_km"]:
            vals=[c["learned"][k]-c[other][k] for c in cases]
            m=statistics.mean(vals)
            margin=crit*statistics.stdev(vals)/math.sqrt(n)
            t=summary[k]
            require(close(m,t["delta"]) and close(m-margin,t[key][0]) and close(m+margin,t[key][1]),(k,other))
            if other=="silent":
                print(k,"radio minus silent",round(m,6),key,round(m-margin,6),round(m+margin,6))
    return cases
check("benchmark")
fresh=check("fresh")
if len(sys.argv)>1:
    rerun=calc(read(Path(sys.argv[1])/"complete.json")["records"],"fresh")
    for a,b in zip(fresh,rerun):
        for arm in a:
            for k in ["metres","interventions","fleet_km","g_per_km","contact_cars","teleports","passed"]:
                require(close(a[arm][k],b[arm][k]),(a[arm]["seed"],arm,k))
    print("Matched re-execution")
print("ACTOR_TABLES_OK")
