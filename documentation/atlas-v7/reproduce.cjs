// Source target: experiments/shared_brake_test.py at 49bac2b. Positive 32-bit seeds.
// Python-compatible integer-seeded MT19937. Keep this routine local to the study.
function rngFor(seed){
 const m=new Uint32Array(624); m[0]=19650218;
 for(let i=1;i<624;i++)m[i]=Math.imul(1812433253,m[i-1]^(m[i-1]>>>30))+i;
 let i=1;
 for(let pass=0;pass<2;pass++)for(let j=0;j<624-pass;j++){
   m[i]=(m[i]^Math.imul(m[i-1]^(m[i-1]>>>30),pass?1566083941:1664525))+(pass?-i:seed);
   if(++i===624){m[0]=m[623];i=1}
 }
 m[0]=0x80000000;i=624;
 function next(){
   if(i===624){for(let j=0;j<624;j++){
     let y=(m[j]&0x80000000)|(m[(j+1)%624]&0x7fffffff);
     m[j]=m[(j+397)%624]^(y>>>1)^((y&1)?0x9908b0df:0)
   }i=0}
   let y=m[i++];y^=y>>>11;y^=(y<<7)&0x9d2c5680;y^=(y<<15)&0xefc60000;y^=y>>>18;return y>>>0;
 }
 return ()=>((next()>>>5)*67108864+(next()>>>6))/9007199254740992
}
function braking({kind='shared',tau=.8,delay=1,speed=29,lead=9,cap=9,link=.1,loss=0,outage=0,seed=0,sampled=false,trace=false}={}){
 const h=.01,n=8,v0=speed*1.0001+1e-9,lag=Math.round(delay/h),lat=Math.round(link/h),size=Math.max(lag,lat)+2;
 const linked=kind==='shared',radio=linked&&(loss>0||outage>0||sampled),rand=radio?rngFor(seed):null;
 const x=Array.from({length:n},(_,i)=>-(2.5+tau*speed)*i),v=Array(n).fill(speed),a=Array(n).fill(0),next=Array(n).fill(0),hit=Array(n).fill(false);
 const recent=Array.from({length:size},()=>new Float64Array(3*n)),log=[],frames=[],inbox=new Map(),age=Array(n).fill(-999),value=Array(n).fill(0);
 let min=Infinity,hard=0,t=0,step=0;
 for(;t<120;step++){
  let now=recent[step%size];now.set(x);now.set(v,n);now.set(a,2*n);
  if(trace&&step%5===0)frames.push({t:step*.01,x:x.slice(),v:v.slice(),a:a.slice(),hit:hit.slice()});
  let seen=recent[Math.max(0,step-lag)%size],said=recent[Math.max(0,step-lat)%size];
  if(radio){
    if(step%10===0&&t>=outage){
      let sent=[];for(let i=1;i<n;i++)if(rand()>=loss)sent.push([i,a[i-1]]);
      inbox.set(step+lat,sent);
    }
    if(inbox.has(step)){for(let [i,u] of inbox.get(step)){age[i]=step;value[i]=u}inbox.delete(step)}
  }
  next[0]=v[0]>0?-lead:0;
  for(let i=1;i<n;i++){
    if(hit[i])continue;
    const gap=Math.max(.01,seen[i-1]-seen[i]),w=seen[n+i],target=2.5+Math.max(0,w*tau+w*(w-seen[n+i-1])/(2*Math.sqrt(3)));
    let u=1.5*(1-(w/v0)**4-(target/gap)**2);
    if(linked&&!radio)u=Math.min(u,said[2*n+i-1]);
    else if(radio&&(step-age[i])*h<=.5)u=Math.min(u,value[i]);
    next[i]=Math.max(-cap,Math.min(1.5,u));
  }
  for(let i=0;i<n;i++){
    if(hit[i]){v[i]=0;continue}
    a[i]=v[i]>0||next[i]>0?next[i]:0;
    const w=Math.max(0,v[i]+a[i]*h);x[i]+=(v[i]+w)/2*h;v[i]=w;
  }
  for(let i=1;i<n;i++)if(!hit[i]){
    let gap=x[i-1]-x[i];min=Math.min(min,gap);hard=Math.max(hard,-a[i]);
    if(gap<0){log.push([i,+(v[i]-v[i-1]).toFixed(2)]);hit[i]=true;x[i]=x[i-1];v[i]=0}
  }
  t+=h;if(v.every(z=>z<1e-3))break;
 }
 if(trace)frames.push({t,x:x.slice(),v:v.slice(),a:a.slice(),hit:hit.slice()});
 return {collisions:log.length,worst_impact_m_s:log.length?Math.max(...log.map(z=>z[1])):0,min_gap_m:+Math.max(min,0).toFixed(2),hardest_follower_brake_m_s2:+hard.toFixed(2),hit:log.map(z=>z[0]),...(trace?{frames}:{})};
}
function grid(taus=[.8,1.5],sampled=false){
 const out=[];
 for(let tau of taus)for(let speed of [20,29])for(let cap of [9,6])for(let lead of [3,6,9])for(let delay of [.1,.3,.5,1])for(let kind of ['sense','shared']){
   let c={kind,tau,delay,speed,lead,cap,sampled};out.push({...c,...braking(c)})
 }
 return out
}
function radioGrid(trials=200){
 let out=[];
 for(let delay of [.3,.5,1])for(let cap of [9,6]){
   for(let [kind,tau,link,loss,outage] of [['sense',.8,.1,0,0],['shared',.8,.1,0,0],['sense',1.5,.1,0,0],...[.2,.3].map(l=>['shared',.8,l,0,0]),...[.1,.3,.5,.7,.9].map(p=>['shared',.8,.1,p,0]),...[.3,.5].map(p=>['shared',.8,.3,p,0]),...[.5,1,2].map(o=>['shared',.8,.1,0,o])]){
     let params={kind,tau,link,loss,outage,delay,cap,speed:29,lead:9},n=loss?trials:1,crash=0,hits=0,worst=0;
     for(let seed=0;seed<n;seed++){let r=braking({...params,seed});crash+=Number(!!r.collisions);hits+=r.collisions;worst=Math.max(worst,r.worst_impact_m_s)}
     out.push({...params,n,crash,hits,worst})
   }
 }
 return out;
}
function releaseProbe(speed,brake,driver,eased,dt=0.1){
 // Exact constant-jerk integration. Split any interval at the end of the release.
 const startGap=0.58*speed, ramp=eased?brake/4:0;
 let x=0,v=speed,peak=0,exceed=0,aprev=-brake,trace=[];
 for(let i=0;i<=Math.round(4/dt);i++){
   let t=+(i*dt).toFixed(9),s=t-2;
   let a=t<1?0:t<=2?-brake:s<ramp-1e-9?-brake+4*s:driver;
   if(s>0){let j=(a-aprev)/dt;peak=Math.max(peak,j); if(j>10+1e-8)exceed++}
   aprev=a;
   const lead=speed*t-brake*(t<=1?0:t<=2?(t-1)**2/2:t-1.5);
   trace.push({t,x,v,a,lead:lead+4.8+startGap,gap:lead+startGap-x});
   if(i===Math.round(4/dt))break;
   let advance=(h,a0,j)=>{x+=v*h+.5*a0*h*h+j*h*h*h/6;v+=a0*h+.5*j*h*h};
   if(t<2)advance(dt,t<1?0:-brake,0);
   else{let h=Math.max(0,Math.min(dt,ramp-s));if(h>0)advance(h,-brake+4*s,4);advance(dt-h,driver,0)}
 }
 let end=trace[trace.length-1];
 return {peak,exceed,distance:end.x,speed:end.v,minGap:Math.min(...trace.map(r=>r.gap)),trace};
}
function study(){
 const rows=[];
 for(let speed of [8,12,16])for(let b of [1,2,3,4])for(let d of [0,1,2]){
   let [u,v]=[false,true].map(e=>releaseProbe(speed,b,d,e));
   for (let p of [u,v])if(p.minGap<0||p.trace.some(r=>!Number.isFinite(r.x)||r.v<0))throw Error("Invalid trajectory");
   rows.push({initial_m_s:speed,brake_m_s2:b,return_m_s2:d,peak_abrupt:u.peak,peak_eased:v.peak,steps_abrupt:u.exceed,steps_eased:v.exceed,delta_x_m:+(v.distance-u.distance).toFixed(6),delta_v_m_s:+(v.speed-u.speed).toFixed(6)});
 }
 return rows;
}
function makeStage(pair,settings){
 const last=Math.max(...pair.map(r=>r.frames.at(-1).t));
 let pos=(f,i)=>f.x[i]-4.8*i,low=pos(pair[0].frames[0],7)-14,high=pos(pair[0].frames.at(-1),0)+14;
 let size=high-low,mid=(high+low)/2;
 function cube(name,x,y,z,l,w,h,color){
  return 'def Cube "'+name+'" {\n double size = 1\n double3 xformOp:translate = ('+[x,y,z].join(', ')+')\n double3 xformOp:scale = ('+[l,w,h].join(', ')+')\n uniform token[] xformOpOrder = ["xformOp:translate","xformOp:scale"]\n color3f[] primvars:displayColor = [('+color+')]\n}\n';
 }
 let s='#usda 1.0\n(\n defaultPrim = "World"\n metersPerUnit = 1\n upAxis = "Z"\n timeCodesPerSecond = 100\n framesPerSecond = 20\n startTimeCode = 0\n endTimeCode = '+Math.round(last*100)+'\n)\n';
 let names=['Sensing','Sharing'],colors=['0.96,0.39,0.12','0.02,0.65,0.61','0.89,0.9,0.94'];
 for(let k=0;k<3;k++){
   s+='class Xform "Car'+k+'" {\n'+cube('Body',0,0,.63,4.8,1.85,.78,colors[k])+cube('Glass',-.15,0,1.22,2.55,1.72,.51,'0.045,0.09,0.16')+cube('Roof',-.22,0,1.495,1.69,1.6,.06,colors[k]);
   for(let i=0;i<4;i++)s+='def Cylinder "Wheel_'+i+'" {\n uniform token axis = "Y"\n double radius = 0.34\n double height = 0.23\n double3 xformOp:translate = ('+(i%2?1.46:-1.46)+', '+(i<2?-.86:.86)+', 0.34)\n uniform token[] xformOpOrder = ["xformOp:translate"]\n color3f[] primvars:displayColor = [(0.025,0.025,0.035)]\n}\n';
   s+='}\n'
 }
 s+='def Xform "World" {\n custom string experiment = "Eight-car IDM | top sensors | bottom shared | independent simulation | no physics"\n custom double headway = '+settings.tau+'\n custom double lag = '+settings.delay+'\n custom double initialSpeed = '+settings.speed+'\n custom double leaderBrake = '+settings.lead+'\n custom double followerLimit = '+settings.cap+'\n def Xform "Environment" {\n';
 for(let k=0;k<2;k++){let y=k?-7:7;s+=cube('Road_'+k,mid,y,-.14,size,6,.25,'0.08,0.1,0.14')+cube('Stripe_'+k,mid,y+2.4,-.01,size,.18,.015,colors[k])+cube('Edge_'+k,mid,y-2.4,-.01,size,.12,.015,'0.88,0.88,0.88');for(let j=0;j<size-4;j+=10)s+=cube('Mark_'+k+'_'+j,low+j+2,y+1.8,-.01,3,.10,.01,'0.75,0.8,0.8')}
 s+='}\n def Xform "Vehicles" {\n';
 pair.forEach((run,k)=>{
  s+='def Xform "'+names[k]+'" {\n';
  for(let i=0;i<8;i++){
    s+='def Xform "Vehicle_0'+i+'" ( prepend inherits = </Car'+(i?k:2)+'> ) {\n double3 xformOp:translate.timeSamples = {\n';
    s+=run.frames.map(f=>Math.round(f.t*100)+': ('+pos(f,i).toFixed(5)+', '+(k?-7:7)+', 0)').join(',\n');
    s+='\n}\n uniform token[] xformOpOrder = ["xformOp:translate"]\n}\n'
  }s+='}\n'
 });
 return s+'}\n def Xform "Lighting" {\n def DomeLight "Sky" {\n float inputs:intensity = 750\n }\n }\n def Xform "Cameras" {\n def Camera "Comparison" {\n float focalLength = 35\n float horizontalAperture = 36\n float verticalAperture = 20.25\n double3 xformOp:translate = ('+mid+',0,'+(size*1.05)+')\n uniform token[] xformOpOrder = ["xformOp:translate"]\n }\n }\n}\n';
}
const fs=require('node:fs'),path=require('node:path'),check=require('node:assert/strict');
const evidence=JSON.parse(fs.readFileSync(path.join(__dirname,'evidence.json'),'utf8'));
for(let [n,x] of [[0,.8444218515250481],[1,.13436424411240122],[42,.6394267984578837]])check.equal(rngFor(n)(),x);
for(let [name,rows] of [['grid',grid()],['sensitivity',grid([.4,.8,1.5],true)],['release',study()],['radio',radioGrid()]]){
 check.deepEqual(JSON.parse(JSON.stringify(rows)),evidence[name]);
 console.log(name,rows.length,'rows verified');
}
const pair=['sense','shared'].map(kind=>braking({...evidence.settings,trace:true,kind}));
check.deepEqual(JSON.parse(JSON.stringify(pair)),evidence.pair);
check.equal(makeStage(pair,evidence.settings),fs.readFileSync(path.join(__dirname,'comparison.usda'),'utf8').replace(/\r\n/g,'\n'));
console.log('Matched selected trajectory and scene');

function checkInitialization(){
 const result=[];
 for(const dt of [.01,.005]){
  for(const mode of ['original','fixedGap','fixedTarget']){
   const fn=braking.toString().replace('const h=.01,','const h='+dt+',')
    .replace('step%10===0','step%'+Math.round(.1/dt)+'===0')
    .replace('v0=speed*1.0001+1e-9',mode==='original'?'v0=speed*1.0001+1e-9':'v0=1.25*speed')
    .replace('const x=Array.from({length:n},(_,i)=>-(2.5+tau*speed)*i)',
     'const nominal=2.5+tau*speed,r=Math.sqrt(1-(speed/v0)**4);'+
     (mode==='fixedGap'?'tau=(nominal*r-2.5)/speed;':'')+
     'const x=Array.from({length:n},(_,i)=>-nominal*i'+(mode==='fixedTarget'?'/r':'')+')');
   if(!fn.includes('const nominal=')||!fn.includes('const h='+dt+','))throw Error('Need the unmodified reproduction file');
   const run=new Function('rngFor',fn+';'+grid.toString()+';return grid;')(rngFor);
   let rows=run([.8,1.5],true);
   let hits=kind=>rows.filter(c=>c.kind===kind&&c.collisions).length;
   result.push({dt,mode,sensing:hits('sense'),sharing:hits('shared'),rows});
  }
 }
 return result;
}
const results = checkInitialization();
check.deepEqual(results.map(r=>[r.mode,r.dt,r.sensing,r.sharing]),[["original",0.01,18,4],["fixedGap",0.01,27,4],["fixedTarget",0.01,19,0],["original",0.005,18,4],["fixedGap",0.005,26,4],["fixedTarget",0.005,19,0]]);
console.table(results.map(({mode,dt,sensing,sharing})=>({mode,dt,sensing,sharing})));
if(process.argv.includes('--save')){
  const out=path.resolve(__dirname,'../../outputs/atlas-robustness');
  fs.mkdirSync(out,{recursive:true});
  fs.writeFileSync(path.join(out,'grid.json'),JSON.stringify(results,null,2),{flag:'wx'});
}
