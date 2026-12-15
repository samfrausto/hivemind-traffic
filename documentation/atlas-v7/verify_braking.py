"""Run from the root of the pinned Git checkout after installing requirements-ci.txt.
Use python documentation/atlas-v7/verify_braking.py. The file evidence.json must sit beside this file."""
import json, subprocess, sys, tempfile
from pathlib import Path
src=Path('experiments/shared_brake_test.py').resolve()
data=json.loads(Path(__file__).with_name('evidence.json').read_text(encoding='utf-8'))
def require(valid, where):
    if not valid:
        raise ValueError(where)
require(subprocess.call(['git','diff','--quiet',data['source'],'HEAD','--','experiments/shared_brake_test.py','traffic/driver_traits.py'])==0,'simulator source differs')
require(not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],text=True).strip(),'dirty checkout')
with tempfile.TemporaryDirectory() as d:
    for link in [False,True]:
        cmd=[sys.executable,str(src),'--out',d]
        if link: cmd+=['--link-study']
        subprocess.run(cmd,check=True)
    def read(name):
        return json.loads((Path(d)/name).read_text(encoding='utf-8'))
    grid,radio=read('results.json'),read('link_study.json')
    require(len(grid)==len(data['grid'])==192 and len(radio)==len(data['radio'])==90,'size')
    for j,(a,b) in enumerate(zip(grid,data['grid'])):
        for key,k in [('kind','kind'),('tau_s','tau'),('delay_s','delay'),('speed_m_s','speed'),
                      ('lead_brake_m_s2','lead'),('max_brake_m_s2','cap'),('collisions','collisions'),('hit','hit')]:
            require(a[key]==b[k],(j,key,a[key],b[k]))
        for k in ['min_gap_m','worst_impact_m_s','hardest_follower_brake_m_s2']:
            require(abs(a[k]-b[k])<=0.010001,(j,k,a[k],b[k]))
    for j,(a,b) in enumerate(zip(radio,data['radio'])):
        for key,k in [('delay_s','delay'),('max_brake_m_s2','cap'),('trials','n'),
                      ('runs_with_a_crash','crash'),('speed_m_s','speed'),('lead_brake_m_s2','lead')]:
            require(a[key]==b[k],(j,key,a[key],b[k]))
        require(abs(a['worst_impact_m_s']-b['worst'])<=0.010001,(j,'impact'))
        require(abs(a['mean_cars_hit']-b['hits']/b['n'])<=.005001,(j,'contacts'))
print('Matched 192 single-lane results and 90 radio summaries against the pinned Python source.')
