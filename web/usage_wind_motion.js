/* J image-traced asymmetrical silhouette. Each band is projected around
 * the measured dial and constrained to the exterior. The proven v4
 * continuous-prefix motion and single travelled-distance clock remain. */
const USAGE_WIND_FLOW = (() => {
    const duration = 2260;
    const smooth = x => {x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
    // J image tracing, pixels at 1529 × 1029. Each row is a cubic Bézier.
    const traces={
        lower:[[260,531,360,480,478,450,600,454],[600,454,738,455,828,479,915,525],[915,525,1010,569,1090,646,1200,646],[1200,646,1320,646,1460,552,1550,380]],
        fold:[[260,254,420,224,540,264,620,305],[620,305,760,375,850,463,915,510],[915,510,960,552,1005,569,1070,611]],
        orbitOuter:[[260,410,500,392,780,492,880,510],[880,510,912,516,917,485,918,459],[918,459,930,346,1026,267,1150,245],[1150,245,1270,223,1400,272,1550,411]],
        orbitInner:[[260,442,500,425,780,508,880,528],[880,528,925,529,952,491,980,451],[980,451,1000,383,1050,313,1150,271],[1150,271,1270,243,1400,278,1550,411]]
    };
    const cubic=(a,b,c,d,t)=>a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3;
    function ordinate(rows,x){
        const row=rows.find(c=>x<=c[6])||rows.at(-1);
        let lo=0,hi=1;
        for(let i=0;i<27;i++){
            const t=(lo+hi)/2;
            if(cubic(row[0],row[2],row[4],row[6],t)<x)lo=t;else hi=t;
        }
        return cubic(row[1],row[3],row[5],row[7],(lo+hi)/2);
    }
    function makeTracks(w,cx,cy,entityRadius){
        const k=entityRadius/184;
        const leftWidth=Math.max(1,cx-entityRadius),rightWidth=Math.max(1,w-cx-entityRadius);
        const leftSpan=1016-290,rightSpan=1529-1384;
        const pL=k*leftSpan/leftWidth,pR=k*rightSpan/rightWidth;
        const yproject=y=>cy+(y-443)*k;
        const sourceX=x=>{
            if(x<0)return 290+x*leftSpan/leftWidth;
            if(x<cx-entityRadius)return 290+leftSpan*(x/leftWidth)**(1/pL);
            if(x<=cx+entityRadius)return 1200+(x-cx)/k;
            if(x<=w)return 1529-rightSpan*((w-x)/rightWidth)**(1/pR);
            return 1529+(x-w)*rightSpan/rightWidth;
        };
        const configs=[{name:'primary',sign:1,edge:'inner'},{name:'secondary',sign:1,edge:'inner'},{name:'orbit',sign:-1,edge:'outer'}];
        function exterior(x,y,sign){
            const rr=entityRadius+5,dx=x-cx;
            if(Math.abs(dx)>=rr)return y;
            const wall=cy+sign*Math.sqrt(rr*rr-dx*dx);
            return sign>0?Math.max(y,wall):Math.min(y,wall);
        }
        return configs.map(c=>{
            const points=[],left=-32,right=w+32,n=Math.max(240,Math.ceil((right-left)/1.8));
            let distance=0;
            for(let i=0;i<=n;i++){
                const x=left+(right-left)*i/n,u=sourceX(x),lower=ordinate(traces.lower,u);
                let a,b;
                if(c.name==='primary'){
                    const width=50+145*(1-smooth((u-650)/490))+48*smooth((u-1300)/229);
                    a=lower;b=lower+width;
                }else if(c.name==='secondary'){
                    a=lower+(Math.min(ordinate(traces.fold,u),lower)-lower)*(1-smooth((u-930)/130));b=lower;
                }else{
                    a=ordinate(traces.orbitInner,u);b=Math.min(a,ordinate(traces.orbitOuter,u));
                }
                a=exterior(x,yproject(a),c.sign);b=exterior(x,yproject(b),c.sign);
                const centre=(a+b)/2;
                if(i)distance+=Math.hypot(x-points[i-1].x,centre-points[i-1].centre);
                points.push({x,a,b,centre,distance});
            }
            return {...c,points,length:distance,cx,cy,entityRadius};
        });
    }
    function sample(track,distance) {
        if(distance<=0)return [];
        const end=Math.min(distance,track.length);
        const prefix=[];
        let last;
        for(const p of track.points){
            if(p.distance<=end){prefix.push(p);last=p;}
            else {
                if(last&&end>last.distance){
                    const f=(end-last.distance)/(p.distance-last.distance);
                    const lerp=k=>last[k]+f*(p[k]-last[k]);
                    prefix.push({x:lerp('x'),a:lerp('a'),b:lerp('b'),centre:lerp('centre'),distance:end});
                }
                break;
            }
        }
        // The material retains its full cross section right up to the front.
        // Only opacity feathers out over the last 96px of travel; no spike.
        return prefix;
    }
    function positionAt(track,distance) {
        if(distance<=0)return track.points[0].x+distance;
        if(distance>=track.length)return track.points.at(-1).x+distance-track.length;
        let lo=0,hi=track.points.length-1;
        while(hi-lo>1){const m=(lo+hi)>>1;if(track.points[m].distance<=distance)lo=m;else hi=m;}
        const a=track.points[lo],b=track.points[hi];
        return a.x+(b.x-a.x)*(distance-a.distance)/(b.distance-a.distance);
    }
    function distanceAt(tracks,t) {
        const max=Math.max(...tracks.map(t=>t.length+t.entityRadius*.72+48));
        return max*smooth(t);
    }
    // Decorative moving highlight: an exact subsegment of the same
    // transported polyline, never a second path or a new geometry.
    // Accents are limited to the original visible stroke and clear of
    // the fold's merged tail. No light reveals a previously hidden route.
    function lightWindow(track) {
        if(track.name==='primary')return [0,track.length];
        const w=track.points.at(-1).x-32;
        const limits=track.name==='secondary'?[.24,.54]:[.525,.715];
        const pts=track.points.filter(p=>p.x>=w*limits[0]&&p.x<=w*limits[1]&&Math.abs(p.a-p.b)>5&&
            (track.name!=='orbit'||(p.x>=track.cx-1.55*track.entityRadius&&p.b<track.cy-.14*track.entityRadius)));
        if(pts.length<3)return [0,0];
        return [pts[0].distance,pts.at(-1).distance];
    }
    function lightSegment(track,phase,revealedDistance) {
        const [lo,hi]=lightWindow(track),length=hi-lo;
        if(length<=0)return [];
        const span=Math.min(track.name==='primary'?160:100,length*(track.name==='primary'?.20:.26));
        const centre=lo-span/2+(length+span)*smooth(phase);
        const from=Math.max(lo,centre-span/2),to=Math.min(hi,revealedDistance,centre+span/2);
        if(to<=from)return [];
        const prefix=sample(track,to),start=from>0?sample(track,from).at(-1):null;
        const points=prefix.filter(p=>p.distance>=from);
        if(start&&(!points.length||points[0].distance>from))points.unshift(start);
        return points;
    }
    return {duration,traces,ordinate,makeTracks,sample,distanceAt,positionAt,lightSegment,lightWindow};
})();
if(typeof module !== 'undefined') module.exports=USAGE_WIND_FLOW;
