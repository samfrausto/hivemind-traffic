// Run with Node.js from any directory. No packages or network access required.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const read = name => fs.readFileSync(path.join(__dirname, name), 'utf8');
function verify(test, name) { if (!test) throw new Error(name); }
const html = read('auditor.html');
const ids = new Map([...html.matchAll(/\sid="([^"]+)"/g)].map(([,id])=>[id,{
    value:'',style:{},addEventListener(n,f){ this[n]=f },setAttribute(k,v){ this[k]=v }
}]));
const field = id => ids.get('v7-'+id);
field('inventory').querySelector = id => ids.get(id.slice(1));
field('stage').value='7';
for(const [id,n] of Object.entries({workers:4,mins250:16,mins500:31,mins1400:85})) ids.get(id).value=String(n);
const doc={getElementById:id=>ids.get(id)};
const parts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
verify(parts.length===2,'Expected inventory and scheduler scripts');
// Exercise the actual offline form logic with a small DOM substitute.
const [inventory,cost] = parts;
new Function('document', inventory)(doc);
new Function('document', cost)(doc);
const m=new Function(inventory.slice(inventory.indexOf('function inventoryModel'),inventory.indexOf('function renderAudit'))+';return inventoryModel()')();
const queue=new Function(cost.slice(0,cost.indexOf('function updateBudget'))+';return queueModel()')();
const csvFile = name => read(name).trim().split(/\r?\n/).slice(1).map(row=>row.split(','));
const manifest=csvFile('pilot-manifest.csv');
const merge=csvFile('merge-grid.csv');
const timing=csvFile('timing.csv');
verify(manifest.length===144 && manifest.every(r=>r.length===11 && +r[5]===Math.floor(+r[1]*+r[3]/100+.5) && +r[6]===40 && +r[7]===1200 && r[8]==='baseline-v4' && r[10]==='49bac2b259b7ab024aa1ce4d98c9f8b0363e921c'),'Pilot protocol');
verify(merge.length===54 && new Set(merge.map(r=>r.slice(1,4).join('/'))).size===54 && merge.every(r=>r[10]==='unrun' && r[4]+r[5]+r[6]==='') && merge.reduce((sum,r)=>sum+Number(r[9]),0)===144,'Merge grid');
verify(timing.length===12 && new Set(timing.map(r=>r[1])).size===3 && timing.every(r=>Math.abs(+r[10]*.4-r[11])<1e-7),'Recorded timing');
const estimates=queue.schedule(4,{250:16,500:31,1400:85});
verify(estimates.map(x=>Math.round(x.hours*60)).join(',')==='170,264,567,1247,1623','Four-process schedule');
verify(ids.get('timebody').innerHTML.includes('27.05'),'Timing display');
ids.get('workers').value='2';
ids.get('workers').input();
verify(ids.get('timebody').innerHTML.includes('53.70'),'Worker change');
function fixture(m,stage){
const rows=[],checkRows=[];
for(let key of m.roster(stage)){
const [total,seed,share,arm]=key.split('/'),k=Math.floor(total*share/100+.5);
const shared={total,seed,share,arm,collisions:0,teleports:0,code:'49bac2b259'};
rows.push({...shared,treated_share:k/total,H_s:2400.0,inputs_sha:total+'-'+seed,reg_cars:total-k,hm_cars:k,all_cars:total,completed:total-3,unfinished:3,valid:1,layer_counts:JSON.stringify(Object.fromEntries(m.layers[arm].map(n=>[n,n==='UniformAV'?{av_cars:k}:{ticks:55}])))});
checkRows.push({...shared,cell:key,finished:1,ok:1,code_dirty:0,cars:total,treated:k,settings_changed_regular:0,trips_done:total-3,flags:'',legs_short_of_notice:0});
}
function csv(a){return '\uFEFF'+Object.keys(a[0]).join(',')+'\r\n'+a.map(r=>Object.values(r).map(x=>/[",\r\n]/.test(x)?'"'+String(x).replaceAll('"','""')+'"':String(x)).join(',')).join('\r\n')+'\r\n'}
return {rows,checkRows,csv};
}

async function run(){
  for(const stage of [7,21,48,80,144]){
    const planned=manifest.filter(r=>Number(r[0])<=stage).map(r=>r.slice(1,5).join('/'));
    verify(planned.length===stage && new Set(planned).size===stage && m.roster(stage).every(k=>planned.includes(k)),'Manifest '+stage);
    const {rows,checkRows,csv}=fixture(m,stage);
    field('stage').value=String(stage);
    field('stage').change();
    field('cells-paste').value=csv(rows);
    field('checks').files=[{text:async()=>csv(checkRows)}];
    await field('run').click();
    verify(field('state').textContent.startsWith('All '+stage+' CSV pairs passed') && field('issues').hidden,'Valid stage '+stage);
    checkRows.pop();
    await field('run').click();
    verify(!field('issues').hidden && field('detail').textContent.includes('missing checks row'),'Missing row '+stage);
  }
  const {rows,checkRows,csv}=fixture(m,7);
  rows.pop();
  rows.push(rows[0]);
  checkRows[2].flags='incident, "line"\ncheck';
  rows[3].layer_counts='{}';
  checkRows[1].code_dirty=1;
  checkRows[4].settings_changed_regular=1;
  rows[5].hm_cars=0;
  const bad=()=>m.inspect(7,csv(rows),csv(checkRows));
  const flagged=bad();
  verify(!flagged.matched.length && flagged.missing.length===1,'Corrupt cases');
  rows[3].inputs_sha='different';
  verify([...bad().flags.values()].every(r=>r.includes('different input hashes in pair')),'Pair mismatch');
  rows.push({...rows[0],share:80});
  verify(bad().notices.length===1,'Unexpected share');
  console.log('PASS: pilot manifests, merge design, schedule, CSV checks and negative controls.');
}
run().catch(err=>{console.error(err);process.exitCode=1});
