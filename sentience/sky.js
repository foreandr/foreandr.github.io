/* Draws everything that moves, on one canvas over the map, at its true height above the ground. */
const R=6371.0088,D2R=Math.PI/180;
const Sky=(()=>{
 const cv=document.getElementById('sky'),g=cv.getContext('2d');
 let W=0,H=0,dpr=1,main=null,flat=null,globe=true,cam=[0,0,9],spots=[],labels=[];
 function size(){dpr=Math.min(2,devicePixelRatio||1);W=innerWidth;H=innerHeight;cv.width=W*dpr;cv.height=H*dpr;}
 addEventListener('resize',()=>{size();dispatchEvent(new Event('skysize'))});size();
 const matrix=(args,tr)=>{const d=args.defaultProjectionData;main=d.mainMatrix;flat=d.fallbackMatrix;globe=(d.projectionTransition??0)>.5;const c=tr.cameraPosition;if(globe&&c)cam=[c[0],c[1],c[2]]};
 const mul=(m,x,y,z)=>{const w=m[3]*x+m[7]*y+m[11]*z+m[15];if(w<=0)return null;return[((m[0]*x+m[4]*y+m[8]*z+m[12])/w*.5+.5)*W,(.5-(m[1]*x+m[5]*y+m[9]*z+m[13])/w*.5)*H]};
 function hidden(x,y,z){
  const dx=x-cam[0],dy=y-cam[1],dz=z-cam[2],dd=dx*dx+dy*dy+dz*dz,t=-(cam[0]*dx+cam[1]*dy+cam[2]*dz)/dd;
  if(t<=0||t>=1)return false;const a=cam[0]+t*dx,b=cam[1]+t*dy,c=cam[2]+t*dz;return a*a+b*b+c*c<.9995;
 }
 /* a point in Earth radii: maplibre's axes are x=lon 90, y=north, z=lon 0 */
 const unit=(x,y,z)=>!main||!globe||hidden(x,y,z)?null:mul(main,x,y,z);
 function at(lon,lat,km=0){
  if(!main)return null;
  const p=lat*D2R,l=lon*D2R,c=Math.cos(p);
  if(globe){const r=1+km/R;return unit(r*Math.sin(l)*c,r*Math.sin(p),r*Math.cos(l)*c)}
  return mul(flat||main,lon/360+.5,.5-Math.log(Math.tan(Math.PI/4+p/2))/(2*Math.PI),km/(40030*c));
 }
 const on=p=>p&&p[0]>-20&&p[1]>-20&&p[0]<W+20&&p[1]<H+20;
 const spot=(p,r,o)=>spots.push([p[0],p[1],r,o]);
 function near(x,y,pad=5){let b=null,bd=1/0;for(const s of spots){const d=Math.hypot(s[0]-x,s[1]-y);if(d<s[2]+pad&&d<bd){bd=d;b=s[3]}}return b}
 function text(t,x,y,o={}){
  g.font=`${o.w||500} ${o.s||13}px Schib,system-ui,sans-serif`;const w=g.measureText(t).width,h=(o.s||13)+3,x0=o.left?x:x-w/2;
  if(!o.force&&labels.some(b=>x0<b[2]+5&&x0+w>b[0]-5&&y-h/2<b[3]&&y+h/2>b[1]))return false;
  labels.push([x0,y-h/2,x0+w,y+h/2]);g.textBaseline='middle';g.textAlign='left';
  g.lineWidth=3.2;g.lineJoin='round';g.strokeStyle=o.halo||'#0b1f1bcc';g.strokeText(t,x0,y);g.fillStyle=o.c||'#fff';g.fillText(t,x0,y);return true;
 }
 function begin(){g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);spots=[];labels=[]}
 /* Night: the part of the visible disc where the Sun is below the horizon, once each for sunset,
    civil and nautical twilight, so the edge is soft. One flat shape per step, no map tiles. */
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],norm=a=>{const m=Math.hypot(...a)||1;return[a[0]/m,a[1]/m,a[2]/m]},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 function ring(axis,h,n){const u=norm(cross(Math.abs(axis[1])<.9?[0,1,0]:[1,0,0],axis)),v=cross(axis,u),r=Math.sqrt(1-h*h),o=[];for(let i=0;i<n;i++){const a=i/n*2*Math.PI,c=Math.cos(a)*r,d=Math.sin(a)*r;o.push([axis[0]*h+u[0]*c+v[0]*d,axis[1]*h+u[1]*c+v[1]*d,axis[2]*h+u[2]*c+v[2]*d])}return o}
 const arc=(pts,ok)=>{const n=pts.length,f=pts.map(ok);if(f.every(Boolean))return pts;const s=f.findIndex((x,i)=>x&&!f[(i-1+n)%n]);if(s<0)return[];const o=[];for(let i=0;i<n&&f[(s+i)%n];i++)o.push(pts[(s+i)%n]);return o};
 const gap=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]);
 function dark(sun,strength){
  if(!main||!globe)return;const k=1/Math.hypot(...cam),c=norm(cam),limb=ring(c,k,160);
  for(const [alt,o] of [[0,.3],[-6,.3],[-12,.34]]){
   const h=Math.sin(alt*D2R),edge=arc(limb,p=>dot(p,sun)<h),line=arc(ring(sun,h,160),p=>dot(p,c)>k);
   if(!edge.length)continue;let path=edge;
   if(edge.length<limb.length&&line.length){const e=edge.at(-1);path=edge.concat(gap(e,line[0])<=gap(e,line.at(-1))?line:line.slice().reverse())}
   g.beginPath();path.forEach((p,i)=>{const q=mul(main,p[0],p[1],p[2]);if(q)i?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1])});g.closePath();g.fillStyle=`rgba(1,6,12,${o*strength})`;g.fill();
  }
 }
 return{fit(){if(W!==innerWidth||H!==innerHeight||dpr!==Math.min(2,devicePixelRatio||1)){size();redraw()}},g,begin,dark,at,unit,on,spot,near,text,matrix,get W(){return W},get H(){return H},get globe(){return globe}};
})();

/* ---- the clock: real time unless you push it ---- */
const Clock={base:Date.now(),real:Date.now(),rate:1,now(){return this.base+(Date.now()-this.real)*this.rate},set(t,rate=this.rate){this.base=t;this.real=Date.now();this.rate=rate},live(){return this.rate===1&&Math.abs(this.now()-Date.now())<2000},reset(){this.set(Date.now(),1)}};

/* ---- satellites ---- */
const Sats=(()=>{
 const GROUPS=[['stations','Stations and docked ships','#ffb45e',3.4],['gps-ops','GPS','#7fd4ff',2.4],['geo','Geostationary','#f3a6c8',2],['visual','Brightest','#ffffff',2],['starlink','Starlink','#a9c7bd',1.1]];
 const sets={};let cursor=0;
 async function load(k){
  if(sets[k])return;sets[k]={list:[]};
  try{
   const j=await Feeds.sats(k),l=[];
   for(const o of j){try{const rec=satellite.json2satrec(o);if(!rec.error)l.push({k,name:o.OBJECT_NAME,id:o.NORAD_CAT_ID,epoch:o.EPOCH,rec,a:null,b:null,t:0})}catch{}}
   sets[k].list=l;const t0=Clock.now();for(const s of l)step(s,t0);
  }catch{delete sets[k]}
 }
 const eci=(rec,ms)=>{const p=satellite.propagate(rec,new Date(ms));return p&&p.position&&Number.isFinite(p.position.x)?p:null};
 function where(rec,ms){
  const p=eci(rec,ms);if(!p)return null;const e=satellite.eciToEcf(p.position,satellite.gstime(new Date(ms))),v=p.velocity;
  return{x:e.y/R,y:e.z/R,z:e.x/R,v:Math.hypot(v.x,v.y,v.z)};
 }
 /* The full SGP4 model fixes each orbit every so often. Between fixes a near-circular orbit is just a
    turn in its own plane, which costs almost nothing. Stretched orbits always get the full model. */
 function step(s,now){const p=eci(s.rec,now);if(!p){s.a=null;return}const q=p.position,v=p.velocity,r=Math.hypot(q.x,q.y,q.z),m=Math.hypot(v.x,v.y,v.z);s.a=[q.x/R,q.y/R,q.z/R];const k=r/m/R;s.b=[v.x*k,v.y*k,v.z*k];s.w=s.rec.no/60000;s.t=now;s.round=s.rec.ecco<.02}
 const out=[0,0,0];
 function pos(s,now,cg,sg){
  if(!s.a)return null;if(!s.round&&Math.abs(now-s.t)>4000)step(s,now);if(!s.a)return null;
  const t=(now-s.t)*s.w,c=Math.cos(t),d=Math.sin(t),x=s.a[0]*c+s.b[0]*d,y=s.a[1]*c+s.b[1]*d;
  out[0]=y*cg-x*sg;out[1]=s.a[2]*c+s.b[2]*d;out[2]=x*cg+y*sg;return out;
 }
 function geo(s,now=Clock.now()){const w=where(s.rec,now);if(!w)return null;const r=Math.hypot(w.x,w.y,w.z);return{lat:Math.asin(w.y/r)/D2R,lon:Math.atan2(w.x,w.z)/D2R,km:(r-1)*R,v:w.v}}
 function draw(on,picked){
  const now=Clock.now(),g=Sky.g,all=[],th=satellite.gstime(new Date(now)),cg=Math.cos(th),sg=Math.sin(th);
  for(const [k] of GROUPS)if(on[k]&&sets[k])all.push(...sets[k].list);
  if(!all.length)return;
  for(let i=0;i<Math.min(500,all.length);i++){cursor=(cursor+1)%all.length;const s=all[cursor];if(Math.abs(now-s.t)>30000)step(s,now)}
  for(const [k,,c,r] of GROUPS){
   if(!on[k]||!sets[k])continue;g.fillStyle=c;
   for(const s of sets[k].list){
    const q=pos(s,now,cg,sg);if(!q)continue;const p=Sky.unit(q[0],q[1],q[2]);if(!Sky.on(p))continue;
    if(r<2)g.fillRect(p[0]-r/2,p[1]-r/2,r+.3,r+.3);else{g.beginPath();g.arc(p[0],p[1],r,0,7);g.fill()}
    Sky.spot(p,r,{kind:'sat',s});
    if(s===picked||/^(ISS \(ZARYA\)|CSS \(TIANHE\))/.test(s.name))Sky.text(s.name.startsWith('ISS')?'ISS':s.name.startsWith('CSS')?'Tiangong':s.name,p[0]+8,p[1],{left:1,c:'#ffe0b8',w:600,force:s===picked});
   }
  }
  if(picked?.rec){ // one full orbit, drawn where the satellite will actually pass over the turning Earth
   const T=2*Math.PI/picked.rec.no*60000,n=140;g.strokeStyle='#ffb45e';g.lineWidth=1.4;g.beginPath();let pen=false;
   if(!picked.path||Math.abs(now-picked.pathAt)>T/60){picked.path=[];picked.pathAt=now;for(let i=0;i<=n;i++)picked.path.push(where(picked.rec,now+T*i/n))}
   for(const q of picked.path){const p=q&&Sky.unit(q.x,q.y,q.z);if(!p){pen=false;continue}pen?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1]);pen=true}g.stroke();
  }
 }
 const find=re=>{for(const k in sets)for(const s of sets[k].list)if(re.test(s.name))return s};
 const check=(s,t)=>{const w=where(s.rec,t),th=satellite.gstime(new Date(t)),q=pos(s,t,Math.cos(th),Math.sin(th));return w&&q?Math.hypot(w.x-q[0],w.y-q[1],w.z-q[2])*R:null};
 return{GROUPS,sets,load,draw,geo,find,check};
})();
