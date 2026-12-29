/* Draws everything that moves, on one canvas over the map, at its true height above the ground. */
const R=6371.0088,D2R=Math.PI/180;
const Sky=(()=>{
 const cv=document.getElementById('sky'),g=cv.getContext('2d');
 let W=0,H=0,dpr=1,main=null,flat=null,globe=true,cam=[0,0,9],spots=[],labels=[];
 function size(){dpr=Math.min(2,devicePixelRatio||1);W=innerWidth;H=innerHeight;cv.width=W*dpr;cv.height=H*dpr;}
 addEventListener('resize',size);size();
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
 return{g,begin,at,unit,on,spot,near,text,matrix,get W(){return W},get H(){return H},get globe(){return globe}};
})();

/* ---- satellites ---- */
const Sats=(()=>{
 const GROUPS=[['stations','Stations and docked ships','#ffb45e',3.4],['gps-ops','GPS','#7fd4ff',2.4],['geo','Geostationary','#f3a6c8',2],['visual','Brightest','#ffffff',2],['starlink','Starlink','#a9c7bd',1.1]];
 const sets={};let cursor=0;
 async function load(k){
  if(sets[k])return;sets[k]={list:[]};
  try{
   const j=await Feeds.sats(k),l=[];
   for(const o of j){try{const rec=satellite.json2satrec(o);if(!rec.error)l.push({k,name:o.OBJECT_NAME,id:o.NORAD_CAT_ID,epoch:o.EPOCH,rec,a:null,b:null,t:0})}catch{}}
   sets[k].list=l;for(const s of l)step(s,Date.now());
  }catch{delete sets[k]}
 }
 function where(rec,ms){
  const d=new Date(ms),p=satellite.propagate(rec,d);if(!p||!p.position||!Number.isFinite(p.position.x))return null;
  const e=satellite.eciToEcf(p.position,satellite.gstime(d)),v=p.velocity;
  return{x:e.y/R,y:e.z/R,z:e.x/R,v:Math.hypot(v.x,v.y,v.z)};
 }
 const SPAN=20000;
 function step(s,now){const a=where(s.rec,now),b=where(s.rec,now+SPAN);if(!a||!b){s.a=null;return}s.a=a;s.b=b;s.t=now}
 function pos(s,now){if(!s.a)return null;const f=(now-s.t)/SPAN;return[s.a.x+(s.b.x-s.a.x)*f,s.a.y+(s.b.y-s.a.y)*f,s.a.z+(s.b.z-s.a.z)*f]}
 function geo(s,now=Date.now()){const w=where(s.rec,now);if(!w)return null;const r=Math.hypot(w.x,w.y,w.z);return{lat:Math.asin(w.y/r)/D2R,lon:Math.atan2(w.x,w.z)/D2R,km:(r-1)*R,v:w.v}}
 function draw(on,picked){
  const now=Date.now(),g=Sky.g,all=[];
  for(const [k] of GROUPS)if(on[k]&&sets[k])all.push(...sets[k].list);
  if(!all.length)return;
  for(let i=0;i<Math.min(700,all.length);i++){cursor=(cursor+1)%all.length;const s=all[cursor];if(now-s.t>SPAN*.55)step(s,now)}
  for(const [k,,c,r] of GROUPS){
   if(!on[k]||!sets[k])continue;g.fillStyle=c;
   for(const s of sets[k].list){
    const q=pos(s,now);if(!q)continue;const p=Sky.unit(q[0],q[1],q[2]);if(!Sky.on(p))continue;
    if(r<2)g.fillRect(p[0]-r/2,p[1]-r/2,r+.3,r+.3);else{g.beginPath();g.arc(p[0],p[1],r,0,7);g.fill()}
    Sky.spot(p,r,{kind:'sat',s});
    if(s===picked||/^(ISS \(ZARYA\)|CSS \(TIANHE\))/.test(s.name))Sky.text(s.name.startsWith('ISS')?'ISS':s.name.startsWith('CSS')?'Tiangong':s.name,p[0]+8,p[1],{left:1,c:'#ffe0b8',w:600,force:s===picked});
   }
  }
  if(picked?.rec){ // one full orbit, drawn where the satellite will actually pass over the turning Earth
   const T=2*Math.PI/picked.rec.no*60000,n=140;g.strokeStyle='#ffb45e';g.lineWidth=1.4;g.beginPath();let pen=false;
   if(!picked.path||now-picked.pathAt>15000){picked.path=[];picked.pathAt=now;for(let i=0;i<=n;i++)picked.path.push(where(picked.rec,now+T*i/n))}
   for(const q of picked.path){const p=q&&Sky.unit(q.x,q.y,q.z);if(!p){pen=false;continue}pen?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1]);pen=true}g.stroke();
  }
 }
 const find=re=>{for(const k in sets)for(const s of sets[k].list)if(re.test(s.name))return s};
 return{GROUPS,sets,load,draw,geo,find};
})();
