/* Everything above satellite height, on one camera with true distances (in AU, Sun at the centre).
   Planets and Moon: Astronomy Engine, checked against NASA JPL. Stars: HYG catalogue, in 3D. */
const AU=149597870.7,LY=63241.077;
const Space=(()=>{
 const A=Astronomy,EPS=23.4393*D2R,CE=Math.cos(EPS),SE=Math.sin(EPS);
 const BODIES=[['Sun',695700,'#ffe2a0'],['Mercury',2439.7,'#b9aea2'],['Venus',6051.8,'#ead9ae'],['Earth',6371,'#6fa8d6'],['Moon',1737.4,'#c9c7c2'],['Mars',3389.5,'#d9764a'],['Jupiter',69911,'#d8b48c'],['Saturn',58232,'#e3cd94'],['Uranus',25362,'#a5dbe0'],['Neptune',24622,'#6f8ff0'],['Pluto',1188.3,'#cbb7a4']].map(([name,r,c])=>({name,r,c,p:[0,0,0]}));
 const B=Object.fromEntries(BODIES.map(b=>[b.name,b]));
 const X={on:false,az:0,el:0,H:3e5,focus:'auto',craft:{},near:[],stars:[],rocks:[],BODIES,B};
 const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len=a=>Math.hypot(a[0],a[1],a[2]),mix=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{const m=len(a)||1;return[a[0]/m,a[1]/m,a[2]/m]};
 const smooth=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)};
 X.len=len;X.sub=sub;
 /* ---- where things are ---- */
 let at=0;
 function update(ms){
  if(Math.abs(ms-at)<500)return;at=ms;const t=new Date(ms);
  for(const b of BODIES)if(b.name!=='Moon'&&b.name!=='Sun'){const v=A.HelioVector(b.name,t);b.p=[v.x,v.y,v.z]}
  const m=A.GeoMoon(t);B.Moon.p=add(B.Earth.p,[m.x,m.y,m.z]);
 }
 X.update=update;
 X.craftAt=(name,ms)=>{const k=X.craft[name],j=ms/864e5+2440587.5;if(!k||j<k[0][0]||j>k.at(-1)[0])return null;let i=0;while(i<k.length-2&&k[i+1][0]<j)i++;
  const p0=k[Math.max(0,i-1)],p1=k[i],p2=k[i+1],p3=k[Math.min(k.length-1,i+2)],t=(j-p1[0])/(p2[0]-p1[0]);
  return[1,2,3].map(n=>.5*(2*p1[n]+(p2[n]-p0[n])*t+(2*p0[n]-5*p1[n]+4*p2[n]-p3[n])*t*t+(3*p1[n]-p0[n]-3*p2[n]+p3[n])*t*t*t))};
 const ecl=(x,y,z)=>[x,y*CE-z*SE,y*SE+z*CE];
 X.rockAt=(r,ms)=>{const[,e,a,inc,om,w,ma,ep]=r,M=((ma+(ms/864e5+2440587.5-ep)*.9856076686/Math.pow(a,1.5))%360)*D2R;let E=M+e*Math.sin(M);for(let k=0;k<(e>.4?12:4);k++)E-=(E-e*Math.sin(E)-M)/(1-e*Math.cos(E));
  const x=a*(Math.cos(E)-e),y=a*Math.sqrt(1-e*e)*Math.sin(E);if(!r.R){const O=om*D2R,W=w*D2R,I=inc*D2R,cO=Math.cos(O),sO=Math.sin(O),cW=Math.cos(W),sW=Math.sin(W),cI=Math.cos(I),sI=Math.sin(I);r.R=[cO*cW-sO*sW*cI,-cO*sW-sO*cW*cI,sO*cW+cO*sW*cI,-sO*sW+cO*cW*cI,sW*sI,cW*sI]}const q=r.R;return ecl(q[0]*x+q[1]*y,q[2]*x+q[3]*y,q[4]*x+q[5]*y)};
 const paths={};
 function path(name){if(paths[name])return paths[name];const T=A.PlanetOrbitalPeriod(name),n=name==='Mercury'?90:140,o=[];for(let i=0;i<=n;i++){const v=A.HelioVector(name,new Date(at+(i/n-1)*T*864e5));o.push([v.x,v.y,v.z])}return paths[name]=o}
 /* ---- camera ---- */
 X.spot=n=>{if(n==='auto'){const w=smooth(Math.log(4e6),Math.log(2.5e8),Math.log(X.H));return mix(B.Earth.p,B.Sun.p,w)}if(B[n])return B[n].p;if(X.craft[n])return X.craftAt(n,Clock.now())||[0,0,0];const s=X.stars.find(s=>s[5]===n);if(s)return[s[0]*LY,s[1]*LY,s[2]*LY];const r=X.rocks.find(r=>r[0]===n);return r?X.rockAt(r,Clock.now()):[0,0,0]};
 X.size=n=>B[n]?B[n].r:0;
 let cam=null;
 function aim(focus,az,el,dist,w){ // w leans the frame from Earth's axis to the plane of the planets
  const c=Math.cos(EPS*w),s=Math.sin(EPS*w),f=v=>[v[0],v[1]*c-v[2]*s,v[1]*s+v[2]*c];
  const dir=f([Math.cos(el)*Math.cos(az),Math.cos(el)*Math.sin(az),Math.sin(el)]),right=unit(cross(f([0,0,1]),dir)),up=cross(dir,right);
  return{C:[focus[0]+dir[0]*dist,focus[1]+dir[1]*dist,focus[2]+dir[2]*dist],dir,right,up,f:camPx(),cx:wide()?190+(Sky.W-570)/2:Sky.W/2,cy:wide()?Sky.H/2:50+(Sky.H*.54-50)/2};
 }
 const proj=P=>{const x=P[0]-cam.C[0],y=P[1]-cam.C[1],z=P[2]-cam.C[2],d=-(x*cam.dir[0]+y*cam.dir[1]+z*cam.dir[2]);if(d<=0)return null;const k=cam.f/d;return[cam.cx+k*(x*cam.right[0]+y*cam.right[1]+z*cam.right[2]),cam.cy-k*(x*cam.up[0]+y*cam.up[1]+z*cam.up[2]),d]};
 X.proj=proj;
 /* ---- pictures ---- */
 const tex={};
 function picture(name,url,merc){const i=new Image();i.crossOrigin='anonymous';i.onload=()=>{const c=document.createElement('canvas');c.width=512;c.height=merc?512:256;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0,c.width,c.height);try{tex[name]={d:x.getImageData(0,0,c.width,c.height).data,w:c.width,h:c.height,merc}}catch{}redraw()};i.src=url}
 X.pictures=()=>{if(X.pics)return;X.pics=1;picture('Moon','data/moon.jpg');picture('Earth','https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/0/0/0.jpeg',1)};
 const balls={};
 function ball(b,rpx){ // a lit sphere, seen from the camera, with its real day side
  const n=Math.min(150,Math.max(4,Math.ceil(rpx))),toSun=unit(sub([0,0,0],b.p)),L=[dot(toSun,cam.right),dot(toSun,cam.up),dot(toSun,cam.dir)],t=tex[b.name];
  let ax=null;if(t){let north=[0,0,1],pm;if(b.name==='Earth'){const g=satellite.gstime(new Date(Clock.now()));pm=[Math.cos(g),Math.sin(g),0]}else{north=ecl(0,0,1);const q=unit(sub(B.Earth.p,b.p)),k=dot(q,north);pm=unit([q[0]-north[0]*k,q[1]-north[1]*k,q[2]-north[2]*k])}const e=cross(north,pm);ax=[pm,e,north].map(v=>[dot(v,cam.right),dot(v,cam.up),dot(v,cam.dir)])}
  const key=[n,!!t,...L.map(v=>v.toFixed(2)),...(ax?ax.flat().map(v=>v.toFixed(2)):[])].join(),old=balls[b.name];if(old?.key===key)return old.c;
  const c=old?.c||document.createElement('canvas');c.width=c.height=n*2+2;const x=c.getContext('2d',{willReadFrequently:true}),im=x.createImageData(c.width,c.height),d=im.data,h=parseInt(b.c.slice(1),16),base=[h>>16,h>>8&255,h&255];
  for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++){const u=(i-n-.5)/n,v=(n+.5-j)/n,q=u*u+v*v;if(q>1.03)continue;const z=Math.sqrt(Math.max(0,1-q));let col=base;
   if(ax){const X0=ax[0][0]*u+ax[0][1]*v+ax[0][2]*z,Y0=ax[1][0]*u+ax[1][1]*v+ax[1][2]*z,Z0=Math.max(-.9999,Math.min(.9999,ax[2][0]*u+ax[2][1]*v+ax[2][2]*z)),lon=Math.atan2(Y0,X0)/(2*Math.PI)+.5,la=Math.asin(Z0),ty=t.merc?.5-Math.log(Math.tan(Math.PI/4+la/2))/(2*Math.PI):.5-la/Math.PI,o=(Math.min(t.h-1,Math.max(0,ty*t.h|0))*t.w+Math.min(t.w-1,lon*t.w|0))*4;col=[t.d[o],t.d[o+1],t.d[o+2]];if(b.name==='Earth')col=[col[0]*1.15+8,col[1]*1.15+10,col[2]*1.2+16]}
   const lit=.09+.98*Math.max(0,Math.min(1,(L[0]*u+L[1]*v+L[2]*z)*1.25+.06)),o=(j*c.width+i)*4;d[o]=col[0]*lit;d[o+1]=col[1]*lit;d[o+2]=col[2]*lit;d[o+3]=255*Math.min(1,Math.max(0,(1.015-Math.sqrt(q))*n))}
  x.putImageData(im,0,0);balls[b.name]={key,c};return c;
 }
 const tint=ci=>ci<0?'#b8ccff':ci<.3?'#dbe5ff':ci<.6?'#fffaf0':ci<1?'#ffe9c4':ci<1.4?'#ffd29c':'#ffb380';
 function starfield(g,names,block){
  const lyC=[cam.C[0]/LY,cam.C[1]/LY,cam.C[2]/LY],far=len(lyC)>.3,all=[];
  const {right:r,up:u,dir:q,f,cx,cy}=cam,W=Sky.W,H=Sky.H,moving=map.isMoving()||X.flying;
  for(const s of X.stars){const x=s[0]-lyC[0],y=s[1]-lyC[1],z=s[2]-lyC[2],d=-(x*q[0]+y*q[1]+z*q[2]);if(d<=0)continue;const k=f/d,px=cx+k*(x*r[0]+y*r[1]+z*r[2]);if(px<0||px>W)continue;const py=cy-k*(x*u[0]+y*u[1]+z*u[2]);if(py<0||py>H)continue;
   let m=s[3];if(far)m=s.M+5*Math.log10(Math.sqrt(x*x+y*y+z*z)/32.616);if(m>(far?9.5:6.5)||moving&&m>5.2)continue;if(block&&(px-block[0])**2+(py-block[1])**2<block[2]**2)continue;
   const a=Math.min(1,.42+(6.5-m)*.17),rad=m<4.4?Math.min(4.6,.8+(4.4-m)*.48):0;g.globalAlpha=Math.max(.3,a);g.fillStyle=s.c;if(rad){g.beginPath();g.arc(px,py,rad,0,7);g.fill()}else g.fillRect(px,py,1.4,1.4);
   if(names&&s[5]&&(far?1:m<1.6))all.push([m,s,px,py])}
  g.globalAlpha=1;all.sort((a,b)=>a[0]-b[0]);
  for(const[m,s,px,py]of all.slice(0,far?70:14)){Sky.text(s[5],px+7,py,{left:1,s:12,w:500,c:'#cfd9ea'});if(X.on)Sky.spot([px,py],5,{kind:'star',s})}
 }
 /* stars, Sun and Moon behind the map's own Earth */
 X.backdrop=()=>{const c=map.getCenter(),ms=Clock.now();update(ms);const th=satellite.gstime(new Date(ms));cam=aim(B.Earth.p,th+c.lng*D2R,c.lat*D2R,(6371+S.km)/AU,0);const g=Sky.g,rp=cam.f*6371/(6371+S.km)/Math.sqrt(1-(6371/(6371+S.km))**2);
  g.save();g.beginPath();g.rect(0,0,Sky.W,Sky.H);g.arc(cam.cx,cam.cy,rp*1.015,0,7,true);g.clip('evenodd');if(ON.stars)starfield(g,false,[cam.cx,cam.cy,rp*1.02]);for(const n of['Sun','Moon'])drawBody(g,B[n]);g.restore()};
 function drawBody(g,b,label){
  const p=proj(b.p);if(!p)return;const rp=cam.f*(b.r/AU)/p[2],big=rp>2.2;if(p[0]<-rp-60||p[0]>Sky.W+rp+60||p[1]<-rp-60||p[1]>Sky.H+rp+60)return;
  if(b.name==='Sun'){const R0=Math.max(rp,3.2),gl=g.createRadialGradient(p[0],p[1],0,p[0],p[1],R0*7);gl.addColorStop(0,'#fffbe8');gl.addColorStop(.14,'#ffe9a8');gl.addColorStop(.2,'#ffcf6a66');gl.addColorStop(1,'#ffb84a00');g.fillStyle=gl;g.beginPath();g.arc(p[0],p[1],R0*7,0,7);g.fill()}
  else{
   const ring=b.name==='Saturn'&&rp>1.2;const N=[.0853,.0733,.9937];
   const hoop=front=>{const e=unit(cross(N,[1,0,0])),n=cross(N,e),m=96;for(const[r0,r1,o]of[[1.24,1.52,.35],[1.53,1.95,.85],[2.03,2.27,.6]]){const at=(k,i)=>{const a=i/m*2*Math.PI;return proj(add(b.p,[0,1,2].map(q=>(e[q]*Math.cos(a)+n[q]*Math.sin(a))*k*b.r/AU)))};g.fillStyle=`rgba(226,205,156,${o})`;
    let run=[];const flush=()=>{if(run.length>1){g.beginPath();run.forEach((r,q)=>q?g.lineTo(r[1][0],r[1][1]):g.moveTo(r[1][0],r[1][1]));for(let q=run.length-1;q>=0;q--)g.lineTo(run[q][0][0],run[q][0][1]);g.fill()}run=[]};
    const mid=i=>{const q=at((r0+r1)/2,i);return q&&(q[2]<p[2])===front};let s0=0;for(let i=0;i<m;i++)if(mid(i)&&!mid((i-1+m)%m)){s0=i;break}
    for(let k=0;k<=m;k++){const i=(s0+k)%m,A0=at(r0,i),B0=at(r1,i);if(mid(i)&&k<m&&A0&&B0)run.push([A0,B0]);else{if(run.length&&A0&&B0)run.push([A0,B0]);flush()}}}};
   if(ring)hoop(false);
   if(big)g.drawImage(ball(b,rp),p[0]-rp*1.01,p[1]-rp*1.01,rp*2.02,rp*2.02);else{g.fillStyle=b.c;g.beginPath();g.arc(p[0],p[1],b.name==='Moon'?2.2:2.8,0,7);g.fill()}
   if(ring)hoop(true)}
  if(label!==undefined){if(label)Sky.text(b.name,p[0]+Math.max(rp,4)+7,p[1],{left:1,s:14,w:650,force:S.pick?.name===b.name});Sky.spot(p,Math.max(rp,5),{kind:'body',name:b.name})}
 }
 const line=(g,pts,c,w)=>{g.strokeStyle=c;g.lineWidth=w||1;g.beginPath();let pen=0;for(const P of pts){const p=proj(P);if(!p||Math.abs(p[0])>2e4||Math.abs(p[1])>2e4){pen=0;continue}pen?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1]);pen=1}g.stroke()};
 X.lean=()=>smooth(Math.log(4e6),Math.log(2.5e8),Math.log(X.H));
 let lean1=null;const tilt=()=>{const t=X.focus==='auto'?X.lean():1;if(lean1==null||X.H<6e5&&X.focus==='auto')lean1=t;lean1+=(t-lean1)*.14;if(Math.abs(t-lean1)>.002)redraw();else lean1=t;return lean1};
 X.draw=()=>{
  const g=Sky.g,ms=Clock.now(),b=S.b.id;update(ms);X.pictures();
  const f=X.spot(X.focus);cam=aim(f,X.az,X.el,(X.H+(X.focus==='auto'?6371*(1-X.lean()):X.size(X.focus)))/AU,tilt());
  if(ON.stars)starfield(g,ON.starnames&&(b==='stars'||X.H>5e6));
  const H=X.H,solar=H<8e11;
  if(solar){
   if(ON.orbits&&H>8e6)for(const o of BODIES)if(!['Sun','Moon'].includes(o.name)&&!(H>4e9&&['Mercury','Venus','Mars'].includes(o.name)))line(g,path(o.name),o.name===S.pick?.name?'#f0a35c':o.c+'66',1.1);
   if(H<3e7){const pts=[];const m=ms;for(let i=0;i<=72;i++){const v=A.GeoMoon(new Date(m+(i/72-1)*27.32*864e5));pts.push(add(B.Earth.p,[v.x,v.y,v.z]))}line(g,pts,'#c9c7c266',1.1)}
   if(ON.rocks&&H>8e7&&H<6e10){g.fillStyle='#a89f8f';g.globalAlpha=.7;for(const r of X.rocks){if(H<1.2e9&&r[2]>6)continue;const p=proj(X.rockAt(r,ms));if(!p||!Sky.on(p))continue;g.fillRect(p[0],p[1],1.3,1.3);if(r[0]&&(r[9]>500||r[2]>30&&r[8]<2.6)){Sky.spot(p,4,{kind:'rock',r});if(H>(r[2]>30?2e9:2e8)&&H<4e10)Sky.text(r[0],p[0]+6,p[1],{left:1,s:11.5,c:'#c9bfae'})}}g.globalAlpha=1}
   const order=BODIES.slice().sort((x,y)=>len(sub(y.p,cam.C))-len(sub(x.p,cam.C))),e=proj(B.Earth.p);
   for(const o of order){const p=proj(o.p),near=o.name!=='Sun'&&o.name!=='Earth'&&p&&e&&Math.hypot(p[0]-e[0],p[1]-e[1])<(o.name==='Moon'?9:0),inner=['Mercury','Venus','Mars'].includes(o.name);drawBody(g,o,!near&&!(inner&&H>4e9)&&!(o.name==='Earth'&&H>9e9)&&!(o.name==='Moon'&&H>2e7))}
   if(ON.craft)for(const n in X.craft){const q=X.craftAt(n,ms);if(!q)continue;const p=proj(q);if(!p||!Sky.on(p))continue;const d=e?Math.hypot(p[0]-e[0],p[1]-e[1]):99;if(d<12&&S.pick?.name!==n)continue;const j=proj(B.Jupiter.p);if(j&&n==='Juno'&&Math.hypot(p[0]-j[0],p[1]-j[1])<8)continue;g.fillStyle='#8fe3c0';g.beginPath();g.moveTo(p[0],p[1]-4.5);g.lineTo(p[0]+4,p[1]+3.5);g.lineTo(p[0]-4,p[1]+3.5);g.fill();Sky.text(n,p[0]+8,p[1],{left:1,s:12,c:'#a9ecd0',force:S.pick?.name===n});Sky.spot(p,6,{kind:'craft',name:n})}
  }else{const p=proj([0,0,0]);if(p&&Sky.on(p)){g.fillStyle='#ffe2a0';g.beginPath();g.arc(p[0],p[1],3.4,0,7);g.fill();Sky.text('Sun, and us',p[0]+9,p[1],{left:1,s:14,w:650,force:1});Sky.spot(p,6,{kind:'body',name:'Sun'})}}
 };
 /* ---- moving around ---- */
 X.top=3.4e15;
 const LOW=()=>X.focus==='auto'?EXIT:X.size(X.focus)?X.size(X.focus)*1.6:2e6;
 const cv=document.getElementById('sky');
 X.enter=()=>{if(X.on)return;const c=map.getCenter();X.on=true;X.focus='auto';lean1=null;X.az=satellite.gstime(new Date(Clock.now()))+c.lng*D2R;X.el=c.lat*D2R;X.H=Math.max(height(),EXIT*1.01);document.body.classList.add('space');X.changed()};
 X.leave=()=>{const lon=((X.az-satellite.gstime(new Date(Clock.now())))/D2R%360+540)%360-180,lat=Math.max(-70,Math.min(70,X.el/D2R));X.on=false;X.focus='auto';document.body.classList.remove('space');map.jumpTo({center:[lon,lat],zoom:Math.max(-1.8,zoomFor(EXIT*.97,lat)),pitch:0,bearing:0,padding:pad()});onMove();settle()};
 X.under=()=>({lng:((X.az-satellite.gstime(new Date(Clock.now())))/D2R%360+540)%360-180,lat:X.el/D2R});
 X.home=()=>{const n=X.focus,id=n==='Moon'||n==='Earth'?'moon':['Sun','Mercury','Venus','Mars'].includes(n)?'sun':B[n]||X.craft[n]||X.rocks.some(r=>r[0]===n)?'outer':'stars';return BANDS.find(b=>b.id===id)};
 X.changed=()=>{redraw();onMove()};
 X.zoom=k=>{const h=Math.min(X.top,X.H*k);if(X.focus==='auto'&&h<EXIT){X.H=EXIT;return X.leave()}const was=X.lean();X.H=Math.max(LOW(),h);if(X.focus==='auto'&&!X.held){const d=X.lean()-was;if(d>0)X.el+=(32*D2R-X.el)*Math.min(1,d*2.2);else if(d<0)X.el+=(15*D2R-X.el)*Math.min(1,-d)}X.changed()};
 let gone=0;
 X.to=(h,o={})=>new Promise(done=>{const id=++gone,H0=X.H,t0=performance.now(),e0=X.el,f0=o.focus&&o.focus!==X.focus?X.spot(X.focus):null,ms=o.ms||Math.min(2600,700+Math.abs(Math.log10(h/H0))*420);if(o.focus)X.focus=o.focus;X.flying=1;
  // arrive on the sunny side
  let sunny=null;if(o.focus&&B[o.focus]&&!['Sun','Earth'].includes(o.focus)){const q=X.spot(o.focus),x=-q[0],y=-(q[1]*CE+q[2]*SE),a=Math.atan2(y,x)+.75;sunny=[X.az+((a-X.az)%(2*Math.PI)+3*Math.PI)%(2*Math.PI)-Math.PI,.3]}
  const az0=X.az,az1=o.at?az0+((((satellite.gstime(new Date(Clock.now()))+o.at[0]*D2R-az0)%(2*Math.PI))+3*Math.PI)%(2*Math.PI)-Math.PI):0;if(o.at)X.held=1;
  if(f0){const d=len(sub(X.spot(X.focus),f0))*AU,sp=X.spot;const step=()=>{if(id!==gone||!X.on){X.flying=0;return done(false)}const t=calm?1:Math.min(1,(performance.now()-t0)/ms),e=t*t*(3-2*t),hop=Math.min(X.top,Math.max(H0,h,d*.9));X.H=Math.exp(e<.5?Math.log(H0)+(Math.log(hop)-Math.log(H0))*smooth(0,.5,e):Math.log(hop)+(Math.log(h)-Math.log(hop))*smooth(.5,1,e));const k=smooth(.3,.62,e);if(sunny){X.az=az0+(sunny[0]-az0)*k;X.el=e0+(sunny[1]-e0)*k}X.spot=n=>n===X.focus?mix(f0,sp(n),k):sp(n);X.changed();if(t<1)requestAnimationFrame(step);else{X.spot=sp;X.flying=0;X.changed();settle();done(true)}};return step()}
  const step=()=>{if(id!==gone||!X.on){X.flying=0;return done(!X.on)}const t=calm?1:Math.min(1,(performance.now()-t0)/ms),e=o.soft?t*t:t*t*(3-2*t),want=Math.exp(Math.log(H0)+(Math.log(h)-Math.log(H0))*e);if(o.at){X.az=az0+(az1-az0)*smooth(0,.85,t);X.el=e0+(o.at[1]*D2R-e0)*smooth(0,.85,t)}X.zoom(want/X.H);if(t<1&&X.on)requestAnimationFrame(step);else{X.flying=0;settle();done(true)}};step()});
 let drag=null;const pts=new Map();
 cv.addEventListener('pointerdown',e=>{if(!X.on)return;gone++;X.flying=0;pts.set(e.pointerId,[e.clientX,e.clientY]);try{cv.setPointerCapture(e.pointerId)}catch{}drag={x:e.clientX,y:e.clientY,m:0,pinch:0}});
 cv.addEventListener('pointermove',e=>{if(!X.on)return;if(!pts.has(e.pointerId)){hover({point:{x:e.clientX,y:e.clientY}});return}pts.set(e.pointerId,[e.clientX,e.clientY]);
  if(pts.size===2){const[a,b]=[...pts.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(drag.pinch)X.zoom((drag.pinch/d)**2);drag.pinch=d;drag.m=99;return}
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.m+=Math.abs(dx)+Math.abs(dy);drag.x=e.clientX;drag.y=e.clientY;if(drag.m>4){X.held=X.H>5e6;X.az-=dx*.005;X.el=Math.max(-1.45,Math.min(1.45,X.el+dy*.005));X.changed()}});
 const up=e=>{if(!pts.delete(e.pointerId)||!X.on)return;if(drag&&drag.m<=4){const o=Sky.near(e.clientX,e.clientY,8);if(o)pick(o,false)}settle()};
 cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
 cv.addEventListener('wheel',e=>{if(!X.on)return;e.preventDefault();gone++;X.flying=0;X.zoom(Math.exp((e.deltaMode?e.deltaY*30:e.deltaY)*.0035));settle()},{passive:false});
 X.load=()=>{if(X.asked)return;X.asked=1;
  Feeds.data('stars.json').then(l=>{for(const s of l){s.c=tint(s[4]);s.M=s[3]-5*Math.log10(Math.hypot(s[0],s[1],s[2])/32.616)}X.stars=l;Feeds.log.hyg={ok:true,saved:1};redraw()}).catch(()=>{});
  Feeds.space().then(j=>{X.craft=j.craft;X.near=j.near;redraw();refresh()}).catch(()=>{})};
 X.loadRocks=()=>{if(X.askedR)return;X.askedR=1;Feeds.data('asteroids.json').then(l=>{X.rocks=l;Feeds.log.jpl={ok:true,saved:1};redraw()}).catch(()=>{})};
 return X;
})();
