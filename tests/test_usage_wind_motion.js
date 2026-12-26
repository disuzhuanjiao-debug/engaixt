const assert=require('node:assert/strict');
const flow=require('../web/usage_wind_motion');
const layouts=[[900,670,165,132],[893,670,166,148],[600,444,145,105],[440,220,340,116],[1440,1110,200,148],[315,157,320,104]];
let checks=0, minimum=Infinity, frameCount=0;
function segmentDistance(x1,y1,x2,y2,cx,cy){
    const dx=x2-x1,dy=y2-y1;
    const k=Math.max(0,Math.min(1,((cx-x1)*dx+(cy-y1)*dy)/(dx*dx+dy*dy||1)));
    return Math.hypot(x1+k*dx-cx,y1+k*dy-cy);
}
for (const [w,cx,cy,r] of layouts){
    const tracks=flow.makeTracks(w,cx,cy,r);
    const last=new Map();
    for(let frame=0;frame<=240;frame++){
        const t=frame/240,dist=flow.distanceAt(tracks,t);
        for(const track of tracks){
            const ps=flow.sample(track,dist);
            const head=flow.positionAt(track,dist),tail=flow.positionAt(track,dist-96);
            assert(head>tail,'front feather always forward and continuous');
            if(frame===240)assert(tail>=w,'resting artwork fully revealed');
            if(!ps.length){assert.equal(frame,0);continue;}
            frameCount++;
            assert.equal(ps[0].x,-32);
            assert(ps.at(-1).x >= (last.get(track.name)??-32)-1e-8);
            last.set(track.name,ps.at(-1).x);
            const right=ps.some(p=>p.x>=cx+r);
            if(right){
                assert(ps.some(p=>p.x<cx-r),'upstream present');
                assert(ps.some(p=>Math.abs(p.x-cx)<4),'same path includes the bypass');
            }
            if(frame===240)assert.equal(ps.at(-1).x,w+32);
            function check(x1,y1,x2,y2){
                const d=segmentDistance(x1,y1,x2,y2,cx,cy);
                const clearance=d-r;minimum=Math.min(minimum,clearance);checks++;
                assert(clearance>1.2,`collision: ${track.name} frame=${frame} clearance=${clearance}`);
            }
            for(let i=0;i<ps.length;i++){
                const p=ps[i];
                // Each quad strip is wholly on its branch side of the dial.
                // Its minimum distance occurs on a boundary since it cannot
                // enclose the circle centre. Check both sides + cross bars.
                if(Math.abs(p.x-cx)<r+1.2)assert((p.a-cy)*track.sign>0 && (p.b-cy)*track.sign>0);
                check(p.x,p.a,p.x,p.b);
                if(i){
                    const q=ps[i-1];assert(p.x>q.x);
                    assert(p.x-q.x<=2.5);
                    for(const k of ['a','b','centre'])check(q.x,q[k],p.x,p[k]);
                }
            }
        }
    }
}
console.log(`${checks} exact line-segment checks; ${frameCount} rendered track samples; minimum clearance ${minimum.toFixed(3)} px, required >1.2 px. Continuous left prefix, downstream ordering, no collision across 6 layouts.`);

// Highlight is always an exact subsegment of the already transported primary
// trajectory: no independent geometry, no light before the base wind head.
let lightChecks=0;
for(const [w,cx,cy,r] of layouts){
    const track=flow.makeTracks(w,cx,cy,r)[0];
    for(let phase=0;phase<=100;phase++){
        for(const reveal of [0,.2*track.length,.65*track.length,track.length]){
            const ps=flow.lightSegment(track,phase/100,reveal);
            if(!ps.length)continue;
            assert(ps.at(-1).distance<=reveal+1e-6);
            for(let i=0;i<ps.length;i++){
                const p=ps[i];
                assert(Math.hypot(p.x-cx,p.a-cy)>r+1.2);
                if(i){
                    const q=ps[i-1];assert(p.distance>=q.distance);
                    assert(segmentDistance(q.x,q.a,p.x,p.a,cx,cy)>r+1.2);
                }
                const expected=flow.sample(track,p.distance).at(-1);
                if(expected)assert(Math.hypot(p.x-expected.x,p.a-expected.a)<1e-6);
                lightChecks++;
            }
        }
    }
    assert.equal(flow.lightSegment(track,0,track.length).length,0);
    assert.equal(flow.lightSegment(track,1,track.length).length,0);
}
// Simulate page lifecycle using real production scheduler.
const vm=require('node:vm'),fs=require('node:fs');
let active=true,reduced=false,hidden=false,nextId=0;
const pendingFrames=new Map(),pendingTimers=new Map(),listeners={},attributes={};
const generic={setAttribute:(k,v)=>{attributes[k]=v},classList:{contains:()=>active}};
const mockDoc={get hidden(){return hidden},getElementById:()=>generic,addEventListener:(key,cb)=>listeners[key]=cb};
const context=vm.createContext({USAGE_WIND_FLOW:flow,document:mockDoc,matchMedia:()=>({matches:reduced,addEventListener:(e,cb)=>listeners.motion=cb}),
    requestAnimationFrame:cb=>{pendingFrames.set(++nextId,cb);return nextId},
    cancelAnimationFrame:id=>pendingFrames.delete(id),
    setTimeout:cb=>{pendingTimers.set(++nextId,cb);return nextId},clearTimeout:id=>pendingTimers.delete(id)});
vm.runInContext(fs.readFileSync(require.resolve('../web/usage_statistics.js'),'utf8'),context);
const run=s=>vm.runInContext(s,context);
run('_usageWind={tracks:USAGE_WIND_FLOW.makeTracks(892,670,165,147),complete:true,revealedDistance:2000};_usageWindLightSchedule()');
assert.equal(pendingTimers.size,1);
hidden=true;listeners.visibilitychange();assert.equal(pendingTimers.size,0);assert.equal(attributes.d,'');
hidden=false;listeners.visibilitychange();assert.equal(pendingTimers.size,1);
active=false;run('_usageWindLightVisibility()');assert.equal(pendingTimers.size,0);
active=true;reduced=true;listeners.motion();assert.equal(pendingTimers.size,0);
reduced=false;listeners.motion();assert.equal(pendingTimers.size,1);
run('_usageWindLightStop();_usageWind.complete=false;_usageWindLightSchedule()');assert.equal(pendingTimers.size,0);
run('_usageWind.complete=true;_usageWindLightPaint(.5)');assert(attributes.d.startsWith('M'));
hidden=true;run('_usageWindLightVisibility()');assert.equal(attributes.d,'');
console.log(lightChecks+' light subsegment points checked; idle timer, hidden/leave/reduced-motion cancellation passed');
// All three highlights follow their own revealed edge, with the accent
// windows restricted to visible parts and separated from the main stroke.
let accentChecks=0;
for(const layout of layouts){
    const [w,cx,cy,r]=layout,tracks=flow.makeTracks(...layout),primary=tracks[0];
    const edgeY=(tr,x,key)=>{const i=tr.points.findIndex(p=>p.x>=x);if(i<=0)return tr.points[0][key];const a=tr.points[i-1],b=tr.points[i];return a[key]+(b[key]-a[key])*(x-a.x)/(b.x-a.x);};
    for(const track of tracks){
        const [lo,hi]=flow.lightWindow(track),key=track.edge==='outer'?'b':'a';
        for(let phase=0;phase<=120;phase++){
            for(const reveal of [0,track.length*.40,track.length*.75,track.length]){
                const ps=flow.lightSegment(track,phase/120,reveal);
                for(let i=0;i<ps.length;i++){
                    const p=ps[i];assert(p.distance>=lo-1e-5&&p.distance<=Math.min(hi,reveal)+1e-5);
                    assert(Math.hypot(p.x-cx,p[key]-cy)>r+1.2);
                    if(i){const q=ps[i-1];assert(segmentDistance(q.x,q[key],p.x,p[key],cx,cy)>r+1.2);}
                    const expected=flow.sample(track,p.distance).at(-1);
                    if(expected)assert(Math.hypot(p.x-expected.x,p[key]-expected[key])<1e-6);
                    if(track.name==='secondary'){
                        assert(p.x>=.24*w-1e-5&&p.x<=.54*w+1e-5);
                        assert(Math.abs(p[key]-edgeY(primary,p.x,'a'))>4.9);
                    }
                    if(track.name==='orbit'){
                        assert(p.x>=.525*w-1e-5&&p.x<=.715*w+1e-5);
                        assert(Math.abs(p[key]-edgeY(primary,p.x,'a'))>4.9);
                    }
                    accentChecks++;
                }
            }
        }
    }
}
const schedule=run('_usageWindLightPlan');
assert.equal(new Set(schedule.map(c=>c.first)).size,3);
assert.equal(new Set(schedule.map(c=>c.pause)).size,3);
let maxActive=0,bothIdle=false;
for(let ms=0;ms<24000;ms+=15){
    const activeNow=run('_usageWindLightPlan.filter(c=>_usageWindLightPhase(c,'+ms+').active).length');
    maxActive=Math.max(maxActive,activeNow);
    if(!activeNow&&ms>3000)bothIdle=true;
}
assert(bothIdle); // there really are intervals with no RAF work
assert(maxActive>=2&&maxActive<=3);
console.log(accentChecks+' 3-track light points passed, hidden/merge portions excluded, independent first/pauses and idle gaps verified');
