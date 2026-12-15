"""Paired LA scene capture and side-by-side exports. Run from a clean repository root."""
import csv, gzip, hashlib, json, math, os, shutil, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'outputs'/'atlas-replay'
MAP=ROOT/'highway_usd'/'la_10_110'
ARMS=('av-off','av-v7')
TIMES=range(3000,3201)
def require(condition,msg):
    if not condition:
        raise ValueError(msg)
def read(p):
    return json.loads(p.read_text(encoding='utf8'))
def capture(arm):
    sys.path.insert(0,str(ROOT))
    from experiments import sumo_sweep as sim
    from traffic.la_sandbox import Sandbox
    from traffic.la_live import on_model_road
    out=OUT/arm
    out.mkdir(parents=True)
    original=Sandbox.step
    frames=[]
    def observe(self):
        result=original(self)
        env=self.env
        t=round((env.time-env.start_time)*10)
        if t in TIMES:
            api=env.conn.vehicle
            slots={r['vehicle_id']:r['slot'] for r in env.sandbox_rows}
            rows=[]
            for car in api.getIDList():
                x,y,z=api.getPosition3D(car)
                rows.append([slots[car],round(x,3),round(y,3),round(z,3),round(api.getAngle(car),3),
                             round(api.getSpeed(car),3),int(car in env.hive_treated)])
            on_model_road(rows)
            frames.append([t,sorted(rows)])
        return result
    Sandbox.step=observe
    try:
        summary=sim.run_cell(1,80,arm,out,total=1400,minutes=6,measure_from_s=60.)
    finally:
        Sandbox.step=original
    require([t for t,_ in frames]==list(TIMES),'missing simulation time')
    with gzip.open(out/'poses.json.gz','wt',encoding='utf8') as f:
        json.dump(frames,f,separators=(',',':'))
    print('CAPTURE',arm,summary['placed'],len(frames),summary['sumo_version'],flush=True)
def pair():
    summary=[]
    traces=[]
    for arm in ARMS:
        d=OUT/arm
        with gzip.open(d/'poses.json.gz','rt',encoding='utf8') as f:
            frames=json.load(f)
        with (d/'car_ledger.csv').open(newline='',encoding='utf8') as f:
            cars=list(csv.DictReader(f))
        r=read(d/'run.json')
        b=read(d/'burden.json')
        tot=lambda k:sum(float(c[k]) for c in cars)
        km=tot('distance_m')/1000
        fuel=tot('fuel_mg')/1e6
        require(r['arm']==arm and r['share']==80 and r['seed']==1 and r['measure_from_s']==60 and r['minutes']==6,'wrong design')
        require(r['junction_hold']['on'] and b['comparison_valid'] and not r['code']['dirty'],'invalid comparison')
        require(len(cars)==r['placed'] and len(frames)==len(TIMES),'unexpected cohort')
        cohort=sorted([(v['slot'],int(v['treated'])) for v in cars])
        require(all(t==i and [(c[0],c[6]) for c in rows]==cohort for i,(t,rows) in zip(TIMES,frames)),'slot membership changed')
        identity=(b['inputs_sha'],b['cohort_sha'],cohort,r['code'],r['emission_class'],r['sumo_version'],read(d/'treated.json'))
        if traces:
            require(identity==key,'arms are not matched')
        else:
            key=identity
        info=dict(arm=arm,seed=1,requested=1400,placed=r['placed'],treated=r['treated'],source=r['code'],
                  sumo=r['sumo_version'],emission=r['emission_class'],inputs=b['inputs_sha'],km=km,kg=fuel,
                  litres_per_100km=100*fuel/(.742*km),standing_pct=100*tot('standing_steps')/tot('steps'),
                  hard_per_1000=1000*tot('hard_brakes_3')/tot('steps'),
                  high_jerk_per_1000=1000*tot('jerk_over_10')/tot('steps'),
                  collisions=max(r['sumo_collisions_total'],r['safety']['collisions']),teleports=r['sumo_teleports'],
                  reroute_failures=r.get('reroute_failures',0),goal_rule=r['goal_rule'])
        summary.append(info)
        traces.append(frames)
    return summary,traces
def run():
    require(not OUT.exists(),'preserve previous capture before running again')
    for arm in ARMS:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),arm],check=True,
            env=dict(os.environ,HIVEMIND_JUNCTION_HOLD='1',PYTHONHASHSEED='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
    stats,traces=pair()
    (OUT/'summary.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    print('PAIRED_DEMO',json.dumps(stats),flush=True)
    for arm,frames in zip(ARMS,traces):
        print('OBSERVATIONS',arm,len(frames)*len(frames[0][1]),flush=True)
    (OUT/'README.txt').write_text(
        'I-10 / I-110 scripted control comparison. Map data (c) OpenStreetMap contributors, ODbL.\n'
        'Seed 1, 1400 requested vehicles, 80% assignment, 6 minutes simulated. Metrics use minutes 1-6.\n'
        'Poses show seconds 300-320. One seed during buildup, no confirmatory claim. AV-off vs AV-v7.\n'
        'Pose format [decisecond, [[slot, front x, front y, road z, SUMO angle, speed m/s, treated], ...]].\n'
        'The live viewer height correction affects only the displayed Z coordinate.\n'
        'Open world.usda and select /World/Cameras/Comparison, Plain or Cooperative. The scene is kinematic.\n'
        'Clip is a top-down trajectory rendering. No ML policy is used in this network comparison.\n',encoding='utf8')
def movie():
    from PIL import Image,ImageDraw,ImageFont
    from imageio_ffmpeg import get_ffmpeg_exe
    stats,traces=pair()
    def font(n,bold=False):
        path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/('segoeuib.ttf' if bold else 'segoeui.ttf')
        if not path.is_file():
            path=Path('/usr/share/fonts/truetype/dejavu')/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
        return ImageFont.truetype(str(path),n) if path.is_file() else ImageFont.load_default(size=n)
    t0,t1,t2,t3=font(21),font(30,True),font(46,True),font(17)
    bg='#071822'
    ink='#effbf8'
    faded='#b2c7cc'
    colors=['#ffac59','#64ebcd']
    base=Image.new('RGB',(1920,1080),bg)
    draw=ImageDraw.Draw(base)
    draw.text((52,32),'HIVEMIND    /    LOS ANGELES     +     I-10 WEST APPROACH',fill=colors[1],font=t0)
    draw.text((50,68),'The same interchange, two driving strategies',fill=ink,font=t2)
    draw.text((52,145),'1,400 requested vehicles     /     80% automation     /     seed 1     /     scripted control     /     exploratory capture',font=t0,fill=faded)
    scale=3.3
    def xy(x,y):
        return (round(448+(x+312)*scale),round(293-(y+24)*scale))
    lanes=read(MAP/'lanegraph.json')['lanes']
    lanes=sorted(lanes,key=lambda l:sum(p[2] for p in l['pts'])/len(l['pts']))
    road=Image.new('RGB',(896,586),'#0c2230')
    pen=ImageDraw.Draw(road)
    for x in range(0,896,66):
        pen.line((x,0,x,586),'#122b39')
    for y in range(0,586,66):
        pen.line((0,y,896,y),'#122b39')
    for width,col in [(14,'#476073'),(11,'#253e51')]:
        for lane in lanes:
            points=[xy(*p[:2]) for p in lane['pts']]
            if len(points)>1:
                pen.line(points,fill=col,width=width,joint='curve')
    for j,name in enumerate(['Plain AVs','Cooperative v7']):
        left=52+j*920
        draw.text((left,204),name,font=t1,fill=colors[j])
        d=stats[j]
        draw.text((left,890),'FLEET DISTANCE',font=t3,fill=faded)
        draw.text((left+300,890),'MODELED FUEL',font=t3,fill=faded)
        draw.text((left+630,890),'STANDING SHARE',font=t3,fill=faded)
        for dx,value in [(0,f"{d['km']:,.1f} km"),(300,f"{d['litres_per_100km']:.2f} L/100 km"),(630,f"{d['standing_pct']:.1f}%")]:
            draw.text((left+dx,920),value,font=t1,fill=ink)
    draw.text((52,986),'Fleet totals cover seconds 60-360. The view shows seconds 300-320 during traffic buildup. White cars are human-driven.',font=t0,fill=faded)
    draw.text((52,1030),'SUMO trajectory replay     /     Map data © OpenStreetMap contributors, ODbL     /     One illustrative pair',font=t3,fill=faded)
    cmd=[get_ffmpeg_exe(),'-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','10','-i','-',
         '-an','-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(OUT/'LA-comparison.mp4')]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
        for i,t in enumerate(TIMES):
            im=base.copy()
            d=ImageDraw.Draw(im)
            d.text((1700,70),f'{t//600:02d}:{(t/10)%60:04.1f}',font=t2,fill=ink)
            for j in range(2):
                view=road.copy()
                g=ImageDraw.Draw(view)
                for _,x,y,z,angle,v,av in sorted(traces[j][i][1],key=lambda c:c[3]):
                    u,w=xy(x,y)
                    if not (-20<u<916 and -20<w<606):
                        continue
                    a=math.radians(angle)
                    fx,fy=math.sin(a),-math.cos(a)
                    def pt(dx,dy):
                        return (round(u+fx*dx-fy*dy),round(w+fy*dx+fx*dy))
                    tint=colors[j] if av else ink
                    g.polygon([pt(0,-3),pt(0,3),pt(-15,3),pt(-15,-3)],fill=tint,outline='#06141f')
                    g.line((pt(-5,-2),pt(-5,2)),fill='#1b3649',width=2)
                    if v<.1:
                        g.line((pt(-14,-2),pt(-14,2)),fill='#fe4350',width=2)
                im.paste(view,(52+j*920,263))
            d.rectangle((52,865,1868,869),fill='#244352')
            d.rectangle((52,865,52+round(1816*i/(len(TIMES)-1)),869),fill=colors[1])
            enc.stdin.write(im.tobytes())
            if i==100: im.save(OUT/'preview.png')
        enc.stdin.close()
        require(enc.wait()==0,'encoder failed')
    subprocess.run([get_ffmpeg_exe(),'-loglevel','error','-xerror','-i',str(OUT/'LA-comparison.mp4'),'-f','null','-'],check=True)
    print('MOVIE_OK',len(TIMES),(OUT/'LA-comparison.mp4').stat().st_size)
def scene():
    from pxr import Gf, Usd, UsdGeom, UsdLux, Vt
    stats,traces=pair()
    shutil.copytree(MAP,OUT/'map',ignore=shutil.ignore_patterns('*.usdc','isaac','__pycache__'))
    def stage(name):
        s=Usd.Stage.CreateNew(str(OUT/name))
        UsdGeom.SetStageMetersPerUnit(s,1.0)
        UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.z)
        s.SetTimeCodesPerSecond(10)
        s.SetFramesPerSecond(10)
        s.SetStartTimeCode(0)
        s.SetEndTimeCode(len(TIMES)-1)
        return s
    def root(s):
        p=UsdGeom.Xform.Define(s,'/World').GetPrim()
        p.SetMetadata('kind','assembly')
        s.SetDefaultPrim(p)
        return p
    car=stage('model.usda')
    p=UsdGeom.Xform.Define(car,'/Vehicle').GetPrim()
    p.SetMetadata('kind','component')
    car.SetDefaultPrim(p)
    def block(name,location,size,color=None):
        obj=UsdGeom.Cube.Define(car,'/Vehicle/'+name)
        obj.CreateSizeAttr(1.)
        obj.AddTranslateOp().Set(Gf.Vec3d(*location))
        obj.AddScaleOp().Set(Gf.Vec3f(*size))
        if color: obj.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    block('Chassis',(0,0,.57),(4.6,1.83,.81))
    block('Glass',(-.12,0,1.14),(2.7,1.63,.48),(.035,.078,.12))
    block('Roof',(-.24,0,1.405),(1.76,1.58,.07))
    for x,where in [(1.38,'Front'),(-1.38,'Rear')]:
        for y,side in [(.86,'Left'),(-.86,'Right')]:
            tire=UsdGeom.Cylinder.Define(car,'/Vehicle/'+where+side+'Wheel')
            tire.CreateAxisAttr('Y')
            tire.CreateHeightAttr(.22)
            tire.CreateRadiusAttr(.32)
            tire.AddTranslateOp().Set(Gf.Vec3d(x,y,.32))
            tire.CreateDisplayColorAttr([Gf.Vec3f(.018,.023,.027)])
    car.GetRootLayer().Save()
    layout=stage('layout.usda')
    root(layout)
    env=UsdGeom.Xform.Define(layout,'/World/Environment').GetPrim()
    env.SetMetadata('kind','group')
    UsdGeom.Scope.Define(layout,'/World/Lighting')
    light=UsdLux.DomeLight.Define(layout,'/World/Lighting/Sky')
    light.CreateIntensityAttr(650.)
    UsdGeom.Scope.Define(layout,'/World/Cameras')
    def camera(name,xyz):
        cam=UsdGeom.Camera.Define(layout,'/World/Cameras/'+name)
        cam.CreateHorizontalApertureAttr(36.)
        cam.CreateVerticalApertureAttr(20.25)
        cam.CreateFocalLengthAttr(35.)
        cam.CreateClippingRangeAttr(Gf.Vec2f(.1,20000.))
        cam.AddTranslateOp().Set(Gf.Vec3d(*xyz))
    camera('Comparison',(0,0,6700))
    motion=stage('motion.usdc')
    root(motion)
    group=UsdGeom.Xform.Define(motion,'/World/Vehicles').GetPrim()
    group.SetMetadata('kind','group')
    for j,(label,offset) in enumerate([('Plain',-2300.),('Cooperative',2300.)]):
        side=UsdGeom.Xform.Define(layout,'/World/Environment/'+label)
        side.AddTranslateOp().Set(Gf.Vec3d(offset,0,0))
        side.GetPrim().GetReferences().AddReference('./map/la_10_110.usda')
        camera(label,(offset-312.,-24.,284.))
        camera(label+'Overview',(offset,0.,2840.))
        prefix='/World/Vehicles/'+label
        inst=UsdGeom.PointInstancer.Define(motion,prefix)
        protos=[]
        for ident,tint in [('Human',(.85,.86,.89)),('Automated',(.98,.45,.08) if j==0 else (.02,.82,.58))]:
            prim=UsdGeom.Xform.Define(motion,prefix+'/'+ident)
            prim.GetPrim().GetReferences().AddReference('./model.usda')
            UsdGeom.Cube.Get(motion,prefix+'/'+ident+'/Chassis').CreateDisplayColorAttr([Gf.Vec3f(*tint)])
            UsdGeom.Cube.Get(motion,prefix+'/'+ident+'/Roof').CreateDisplayColorAttr([Gf.Vec3f(*tint)])
            protos.append(prim.GetPath())
        inst.CreatePrototypesRel().SetTargets(protos)
        initial=traces[j][0][1]
        inst.CreateIdsAttr(Vt.Int64Array(list(range(len(initial)))))
        inst.CreateProtoIndicesAttr(Vt.IntArray([v[-1] for v in initial]))
        if j==0:
            (OUT/'slot-ids.json').write_text(json.dumps([s[0] for s in initial]),encoding='utf8')
        pos,rot=inst.CreatePositionsAttr(),inst.CreateOrientationsAttr()
        for tick,rows in traces[j]:
            xyz,angles=[],[]
            for _,x,y,z,angle,_,_ in rows:
                yaw=math.radians(90-angle)
                xyz.append(Gf.Vec3f(offset+x-2.3*math.cos(yaw),y-2.3*math.sin(yaw),z+.03))
                angles.append(Gf.Quath(math.cos(yaw/2),Gf.Vec3h(0.,0.,math.sin(yaw/2))))
            pos.Set(Vt.Vec3fArray(xyz),tick-TIMES[0])
            rot.Set(Vt.QuathArray(angles),tick-TIMES[0])
    layout.GetRootLayer().Save()
    motion.GetRootLayer().Save()
    world=stage('world.usda')
    root(world)
    world.GetRootLayer().subLayerPaths=['./motion.usdc','./layout.usda']
    world.GetRootLayer().Save()
def validate():
    from pxr import Usd,UsdGeom
    stats,frames=pair()
    s=Usd.Stage.Open(str(OUT/'world.usda'))
    require(s and str(s.GetDefaultPrim().GetPath())=='/World','default prim')
    require(UsdGeom.GetStageUpAxis(s)=='Z' and UsdGeom.GetStageMetersPerUnit(s)==1.,'units')
    require(len(s.GetRootLayer().subLayerPaths)==2 and not s.GetCompositionErrors(),'stage composition')
    for j,label in enumerate(['Plain','Cooperative']):
        name='/World/Vehicles/'+label
        pi=UsdGeom.PointInstancer.Get(s,name)
        require(s.GetPrimAtPath('/World/Environment/'+label+'/Freeway').IsValid(),'missing roads')
        require(s.GetPrimAtPath('/World/Cameras/'+label).IsValid(),'missing camera')
        require(len(pi.GetPrototypesRel().GetTargets())==2 and s.GetPrimAtPath(name+'/Human/Chassis').IsValid(),'car reference')
        require(pi.GetPositionsAttr().GetNumTimeSamples()==len(TIMES),'missing animation samples')
        for k in [0,100,200]:
            poses=pi.GetPositionsAttr().Get(k)
            require(len(poses)==stats[j]['placed'] and len(pi.GetOrientationsAttr().Get(k))==len(poses),'cohort')
            for car,p in zip(frames[j][k][1],poses):
                yaw=math.radians(90-car[4])
                require(abs(p[0]-(-2300+4600*j+car[1]-2.3*math.cos(yaw)))<.002 and abs(p[1]-(car[2]-2.3*math.sin(yaw)))<.002,'trajectory mismatch')
    print('USD_OK',s.GetEndTimeCode(),len(s.GetUsedLayers()),flush=True)
    small=Usd.Stage.Open(str(HERE/'comparison.usda'))
    require(small and not small.GetCompositionErrors() and small.GetPrimAtPath('/World/Cameras/Comparison').IsValid(),'braking scene')
    for name in ('Sensing','Sharing'):
        for i in range(8):
            vehicle=small.GetPrimAtPath(f'/World/Vehicles/{name}/Vehicle_0{i}')
            require(vehicle.GetAttribute('xformOp:translate').GetNumTimeSamples()>1 and vehicle.GetChild('Body').IsValid(),'braking clip')
    print('BRAKE_SCENE_OK',flush=True)
def manifest():
    paths={}
    for p in sorted(OUT.rglob('*')):
        if p.is_file() and p.name!='checksums.json':
            with p.open('rb') as f: paths[p.relative_to(OUT).as_posix()]=hashlib.file_digest(f,'sha256').hexdigest()
    (OUT/'checksums.json').write_text(json.dumps(paths,indent=1),encoding='utf8')
if __name__=='__main__':
    arg=sys.argv[1]
    if arg in ARMS:
        capture(arg)
    else:
        {'run':run,'movie':movie,'scene':scene,'validate':validate,'manifest':manifest}[arg]()
