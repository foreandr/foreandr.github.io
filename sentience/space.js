/* Everything above satellite height, on one camera with true distances (in AU, Sun at the centre).
   Planets and Moon: Astronomy Engine, checked against NASA JPL. Stars: HYG catalogue, in 3D.
   Planets of other stars: NASA Exoplanet Archive. */
const AU=149597870.7,LY=63241.077;
const Space=(()=>{
 const A=Astronomy,EPS=23.4393*D2R,CE=Math.cos(EPS),SE=Math.sin(EPS);
 const BODIES=[['Sun',695700,'#ffe2a0'],['Mercury',2439.7,'#b9aea2'],['Venus',6051.8,'#ead9ae'],['Earth',6371,'#6fa8d6'],['Moon',1737.4,'#c9c7c2'],['Mars',3389.5,'#d9764a'],['Jupiter',69911,'#d8b48c'],['Saturn',58232,'#e3cd94'],['Uranus',25362,'#a5dbe0'],['Neptune',24622,'#6f8ff0'],['Pluto',1188.3,'#cbb7a4']].map(([name,r,c])=>({name,r,c,p:[0,0,0]}));
 const B=Object.fromEntries(BODIES.map(b=>[b.name,b]));
 const X={freeP:[0,0,0],warp:0,target:null,byId:new Map(),on:false,az:0,el:0,H:3e5,focus:'auto',craft:{},near:[],stars:[],rocks:[],BODIES,B};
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
 X.spot=n=>{if(n==='auto'){const w=smooth(Math.log(4e6),Math.log(2.5e8),Math.log(X.H));return mix(B.Earth.p,B.Sun.p,w)}if(B[n])return B[n].p;if(X.craft[n])return X.craftAt(n,Clock.now())||[0,0,0];if(n==='free')return X.freeP;const s=X.byId.get(n);if(s)return[s[0]*LY,s[1]*LY,s[2]*LY];const w=X.world(n);if(w)return add(X.spot(w.s.id),X.xpAt(w.p,Clock.now()));const r=X.rocks.find(r=>r[0]===n);return r?X.rockAt(r,Clock.now()):[0,0,0]};
 X.size=n=>B[n]?B[n].r:X.byId.has(n)?X.byId.get(n).R:X.world(n)?X.width(X.world(n).p):0;
 /* ---- other suns ----
    A planet's id is its star's id, a bar, and its letter. */
 X.world=n=>{const i=typeof n==='string'?n.lastIndexOf('|'):-1;if(i<0)return null;const s=X.byId.get(n.slice(0,i)),p=s?.sys?.find(p=>p[0]===n.slice(i+1));return p?{s,p}:null};
 X.width=p=>(p[4]||(p[5]?(p[5]<2?p[5]**.28:p[5]<130?.81*p[5]**.59:13):2))*6371;
 const hash=t=>{let h=9;for(const c of t)h=Math.imul(h^c.charCodeAt(0),16777619);return(h>>>0)/4294967296};
 const lap=(p,E)=>{const a=p[1],e=p[3],w=(p.w??=hash(p[0]+p[2])*6.283),x=a*(Math.cos(E)-e),y=a*Math.sqrt(1-e*e)*Math.sin(E),t=(p.t??=(hash(p[2]+'t')-.5)*.09);return ecl(x*Math.cos(w)-y*Math.sin(w),x*Math.sin(w)+y*Math.cos(w),(x*Math.sin(w)+y*Math.cos(w))*t)};
 X.xpAt=(p,ms)=>{const M=((p.f??=hash(p[2]+'f'))+ms/864e5/p[2])%1*2*Math.PI;let E=M+p[3]*Math.sin(M);for(let k=0;k<(p[3]>.4?12:4);k++)E-=(E-p[3]*Math.sin(E)-M)/(1-p[3]*Math.cos(E));return lap(p,E)};
 X.kind=p=>{const r=X.width(p)/6371,t=p[6];return r<1.7?(t>1000?['Lava world','#e0673a']:t&&t<200?['Frozen rock','#c5dbe6']:t&&t<330?['Rocky and mild','#7fae9a']:['Rocky','#b88e6c']):r<4?['Smaller than Neptune','#7fb9cf']:r<9?['Like Neptune','#6d8ff0']:t>1000?['Hot giant','#e08a4f']:['Gas giant','#d9b98c']};
 X.wide=s=>s.sys?Math.max(s.R*14,s.sys.at(-1)[1]*(1+s.sys.at(-1)[3]*.5)*AU*3):s.R*16;
 /* whichever is nearest to a point, in light years */
 X.around=(P,n=8,only)=>{const q=[P[0]/LY,P[1]/LY,P[2]/LY];return X.stars.filter(s=>(s[5]||s.sys)&&(!only||s.sys)).map(s=>[s,Math.hypot(s[0]-q[0],s[1]-q[1],s[2]-q[2])]).filter(x=>x[1]>1e-3).sort((a,b)=>a[1]-b[1]).slice(0,n)};
 let cam=null;
 function aim(focus,az,el,dist,w){ // w leans the frame from Earth's axis to the plane of the planets
  const c=Math.cos(EPS*w),s=Math.sin(EPS*w),f=v=>[v[0],v[1]*c-v[2]*s,v[1]*s+v[2]*c];
  const dir=f([Math.cos(el)*Math.cos(az),Math.cos(el)*Math.sin(az),Math.sin(el)]),right=unit(cross(f([0,0,1]),dir)),up=cross(dir,right);
  return{C:[focus[0]+dir[0]*dist,focus[1]+dir[1]*dist,focus[2]+dir[2]*dist],dir,right,up,f:camPx(),cx:LEFT()+(Sky.W-LEFT()-RIGHT())/2,cy:wide()?Sky.H/2:50+(Sky.H*.54-50)/2};
 }
 const proj=P=>{const x=P[0]-cam.C[0],y=P[1]-cam.C[1],z=P[2]-cam.C[2],d=-(x*cam.dir[0]+y*cam.dir[1]+z*cam.dir[2]);if(d<=0)return null;const k=cam.f/d;return[cam.cx+k*(x*cam.right[0]+y*cam.right[1]+z*cam.right[2]),cam.cy-k*(x*cam.up[0]+y*cam.up[1]+z*cam.up[2]),d]};
 X.proj=proj;
 /* ---- pictures ---- */
 const tex={};
 function picture(name,url,merc){const i=new Image();i.crossOrigin='anonymous';i.onload=()=>{const c=document.createElement('canvas');c.width=512;c.height=merc?512:256;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0,c.width,c.height);try{tex[name]={d:x.getImageData(0,0,c.width,c.height).data,w:c.width,h:c.height,merc}}catch{}redraw()};i.src=url}
 X.pictures=()=>{if(X.pics)return;X.pics=1;picture('Moon','data/moon.jpg');picture('Earth','https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/0/0/0.jpeg',1)};
 const balls={};
 function ball(b,rpx){ // a lit sphere, seen from the camera, with its real day side
  const n=Math.min(150,Math.max(4,Math.ceil(rpx))),toSun=unit(sub(b.sun||[0,0,0],b.p)),L=[dot(toSun,cam.right),dot(toSun,cam.up),dot(toSun,cam.dir)],t=tex[b.name];
  let ax=null;if(t){let north=[0,0,1],pm;if(b.name==='Earth'){const g=satellite.gstime(new Date(Clock.now()));pm=[Math.cos(g),Math.sin(g),0]}else{north=ecl(0,0,1);const q=unit(sub(B.Earth.p,b.p)),k=dot(q,north);pm=unit([q[0]-north[0]*k,q[1]-north[1]*k,q[2]-north[2]*k])}const e=cross(north,pm);ax=[pm,e,north].map(v=>[dot(v,cam.right),dot(v,cam.up),dot(v,cam.dir)])}
  const key=[n,!!t,...L.map(v=>v.toFixed(2)),...(ax?ax.flat().map(v=>v.toFixed(2)):[])].join(),old=balls[b.name];if(old?.key===key)return old.c;
  const c=old?.c||document.createElement('canvas');c.width=c.height=n*2+2;const x=c.getContext('2d',{willReadFrequently:true}),im=x.createImageData(c.width,c.height),d=im.data,h=parseInt(b.c.slice(1),16),base=[h>>16,h>>8&255,h&255];
  for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++){const u=(i-n-.5)/n,v=(n+.5-j)/n,q=u*u+v*v;if(q>1.03)continue;const z=Math.sqrt(Math.max(0,1-q));let col=base;if(b.look!=null){const w=b.gas?.86+.2*Math.sin(v*(9+b.look*14)+Math.sin(u*3+b.look*9)*.5+b.look*30)*Math.sin(v*23+b.look*7):.82+.26*Math.sin(u*5+b.look*40+Math.sin(v*7+b.look*11)*1.6)*Math.sin(v*6+b.look*17+Math.sin(u*9)*.8);col=[base[0]*w,base[1]*w,base[2]*w]}
   if(ax){const X0=ax[0][0]*u+ax[0][1]*v+ax[0][2]*z,Y0=ax[1][0]*u+ax[1][1]*v+ax[1][2]*z,Z0=Math.max(-.9999,Math.min(.9999,ax[2][0]*u+ax[2][1]*v+ax[2][2]*z)),lon=Math.atan2(Y0,X0)/(2*Math.PI)+.5,la=Math.asin(Z0),ty=t.merc?.5-Math.log(Math.tan(Math.PI/4+la/2))/(2*Math.PI):.5-la/Math.PI,o=(Math.min(t.h-1,Math.max(0,ty*t.h|0))*t.w+Math.min(t.w-1,lon*t.w|0))*4;col=[t.d[o],t.d[o+1],t.d[o+2]];if(b.name==='Earth')col=[col[0]*1.15+8,col[1]*1.15+10,col[2]*1.2+16]}
   const lit=(b.look!=null&&n<16?.42:.09)+.98*Math.max(0,Math.min(1,(L[0]*u+L[1]*v+L[2]*z)*1.25+.06)),o=(j*c.width+i)*4;d[o]=col[0]*lit;d[o+1]=col[1]*lit;d[o+2]=col[2]*lit;d[o+3]=255*Math.min(1,Math.max(0,(1.015-Math.sqrt(q))*n))}
  x.putImageData(im,0,0);balls[b.name]={key,c};return c;
 }
 const tint=ci=>ci<0?'#b8ccff':ci<.3?'#dbe5ff':ci<.6?'#fffaf0':ci<1?'#ffe9c4':ci<1.4?'#ffd29c':'#ffb380';
 function starfield(g,names,block){
  const lyC=[cam.C[0]/LY,cam.C[1]/LY,cam.C[2]/LY],far=len(lyC)>.3;let all=[];
  const {right:r,up:u,dir:q,f,cx,cy}=cam,W=Sky.W,H=Sky.H,moving=!X.warp&&(map.isMoving()||X.flying),deepIn=X.byId.has(X.focus)&&X.H<2e13||X.world(X.focus);X.target=null;let aimD=1e9;g.lineCap='round';
  for(const s of X.stars){const x=s[0]-lyC[0],y=s[1]-lyC[1],z=s[2]-lyC[2],d=-(x*q[0]+y*q[1]+z*q[2]);if(d<=0)continue;const k=f/d,px=cx+k*(x*r[0]+y*r[1]+z*r[2]);if(px<0||px>W)continue;const py=cy-k*(x*u[0]+y*u[1]+z*u[2]);if(py<0||py>H)continue;
   let m=s[3];if(far)m=s.M+5*Math.log10(Math.sqrt(x*x+y*y+z*z)/32.616);if(m>(far?9.5:6.5)||moving&&m>5.2)continue;if(block&&(px-block[0])**2+(py-block[1])**2<block[2]**2)continue;
   const a=Math.min(1,.42+(6.5-m)*.17),lyr=far?Math.hypot(x,y,z):0,rad=(m<4.4?Math.min(4.6,.8+(4.4-m)*.48):0)+(far&&lyr<45?(1-lyr/45)**2*3.6:0)+(far&&!deepIn?.5:0);g.globalAlpha=Math.max(.3,a);g.fillStyle=s.c;if(X.warp>.02){const qx=px-cx,qy=py-cy,l=X.warp*(.25+.75*hash1(s))*.9;g.strokeStyle=s.c;g.lineWidth=Math.max(1,rad*.9);g.beginPath();g.moveTo(px,py);g.lineTo(px+qx*l,py+qy*l);g.stroke();continue}if(rad){if(rad>1.7){const o=g.globalAlpha;g.globalAlpha=o*.16;g.beginPath();g.arc(px,py,rad*3.2,0,7);g.fill();g.globalAlpha=o}g.beginPath();g.arc(px,py,rad,0,7);g.fill()}else g.fillRect(px,py,1.4,1.4);
   const ly=Math.hypot(x,y,z);if(far&&names&&!deepIn&&s.sys&&ly<70){g.globalAlpha=.85-ly/110;g.strokeStyle='#7fe0b8';g.lineWidth=1.2;g.beginPath();g.arc(px,py,rad+4.5,0,7);g.stroke()}
   if(far&&names&&(s[5]||s.sys)&&s.id!==X.focus){const o=Math.hypot(px-cx,py-cy)*(s.sys?.7:1)+Math.min(120,ly*1.1);if(o<aimD&&Math.hypot(px-cx,py-cy)<230){aimD=o;X.target={s,p:[px,py],ly}}}
   if(names&&s[5]&&s.id!==X.focus&&(far?1:m<1.6))all.push([m-(s.sys&&ly<40?4:0),s,px,py])}
  g.globalAlpha=1;if(deepIn)X.target=null;all.sort((a,b)=>a[0]-b[0]);if(X.target)all=all.filter(a=>a[1]!==X.target.s);
  for(const[m,s,px,py]of all.slice(0,X.warp?0:deepIn?9:far?70:14)){Sky.text(s[5],px+7,py,{left:1,s:12,w:500,c:'#cfd9ea'});if(X.on)Sky.spot([px,py],5,{kind:'star',s})}
 }
 const hash1=s=>(s.h??=hash(s.id));
 /* the star the ship is pointing at */
 function reticle(g){const t=X.target;if(!t||X.warp||X.flying)return;const[x,y]=t.p,r=15;g.strokeStyle='#ffd27a';g.lineWidth=1.6;g.beginPath();for(const[a,b]of[[-1,-1],[1,-1],[1,1],[-1,1]]){g.moveTo(x+a*r,y+b*(r-6));g.lineTo(x+a*r,y+b*r);g.lineTo(x+a*(r-6),y+b*r)}g.stroke();const n=t.s.sys?.length;Sky.text(t.s.title,x+r+8,y-8,{left:1,s:14,w:650,force:1});Sky.text(`${t.ly<10?t.ly.toFixed(1):Math.round(t.ly)} light years${n?`, ${n} planet${n>1?'s':''}`:''}. Enter to jump`,x+r+8,y+9,{left:1,s:12,force:1,c:'#ffd27a'});Sky.spot(t.p,r,{kind:'star',s:t.s})}
 function sunGlow(g,p,R0,c){const gl=g.createRadialGradient(p[0],p[1],0,p[0],p[1],R0*7);gl.addColorStop(0,'#ffffff');gl.addColorStop(.12,'#fffdf6');gl.addColorStop(.155,c);gl.addColorStop(.24,c+'55');gl.addColorStop(.5,c+'18');gl.addColorStop(1,c+'00');g.fillStyle=gl;g.beginPath();g.arc(p[0],p[1],R0*7,0,7);g.fill()}
 function system(g,s,ms){
  const O=X.spot(s.id),p=proj(O),order=(s.sys||[]).map(q=>({q,P:add(O,X.xpAt(q,ms))})).sort((a,b)=>len(sub(b.P,cam.C))-len(sub(a.P,cam.C)));
  if(ON.hz&&s.sys){const L=Math.sqrt(s.L),loop=a=>{const o=[];for(let i=0;i<=90;i++){const t=i/90*2*Math.PI,q=proj(add(O,ecl(Math.cos(t)*a,Math.sin(t)*a,0)));if(!q||Math.abs(q[0])>2e4||Math.abs(q[1])>2e4)return null;o.push(q)}return o},i=loop(L*.95),o=loop(L*1.67);if(i&&o){g.beginPath();for(const r of[i,o])r.forEach((q,k)=>k?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]));g.fillStyle='#5fd39a1c';g.fill('evenodd')}}
  if(ON.orbits)for(const{q}of order){const l=[];for(let i=0;i<=120;i++)l.push(add(O,lap(q,i/120*2*Math.PI)));line(g,l,S.pick?.kind==='xp'&&S.pick.p===q?'#f0a35c':X.kind(q)[1]+'77',1.2)}
  const star=()=>{if(!p)return;const rp=cam.f*(s.R/AU)/p[2];if(p[0]<-rp*7-60||p[0]>Sky.W+rp*7+60)return;sunGlow(g,p,Math.max(rp,8),s.c);Sky.text(s.title,p[0]+Math.max(rp*1.2,9)+7,p[1],{left:1,s:15,w:650,force:1});Sky.spot(p,Math.max(rp,9),{kind:'star',s})};
  let done=0;for(const{q,P}of order){const c=proj(P);if(!done&&p&&c&&c[2]<p[2]){star();done=1}if(!c)continue;const rp=cam.f*(X.width(q)/AU)/c[2];if(c[0]<-rp-40||c[0]>Sky.W+rp+40||c[1]<-rp-40||c[1]>Sky.H+rp+40)continue;const r=Math.max(rp,Math.min(13,4.5+X.width(q)/6371*.65)),k=X.kind(q),b={name:s.id+'|'+q[0],p:P,sun:O,c:k[1],look:q.w??=0,gas:X.width(q)/6371>=1.7};b.look=(q.w%6.283)/6.283;g.drawImage(ball(b,r),c[0]-r*1.01,c[1]-r*1.01,r*2.02,r*2.02);Sky.text(q[0].length<3?s.title+' '+q[0]:q[0],c[0]+r+6,c[1],{left:1,s:12.5,w:550});Sky.spot(c,Math.max(r,8),{kind:'xp',s,p:q})}
  if(!done)star();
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
 X.draw=()=>{if(X.H>2e11&&!X.askedP){X.wantP=1;X.planets?.()}
  const g=Sky.g,ms=Clock.now(),b=S.b.id;update(ms);X.pictures();
  const f=X.spot(X.focus);cam=aim(f,X.az,X.el,(X.H+(X.focus==='auto'?6371*(1-X.lean()):X.size(X.focus)))/AU,tilt());
  if(ON.stars)starfield(g,ON.starnames&&(b==='stars'||X.H>5e6));
  const H=X.H,sun=X.byId.get(X.focus)||X.world(X.focus)?.s,solar=H<8e11&&!sun&&X.focus!=='free';
  if(solar){
   if(ON.orbits&&H>8e6)for(const o of BODIES)if(!['Sun','Moon'].includes(o.name)&&!(H>4e9&&['Mercury','Venus','Mars'].includes(o.name)))line(g,path(o.name),o.name===S.pick?.name?'#f0a35c':o.c+'66',1.1);
   if(H<3e7){const pts=[];const m=ms;for(let i=0;i<=72;i++){const v=A.GeoMoon(new Date(m+(i/72-1)*27.32*864e5));pts.push(add(B.Earth.p,[v.x,v.y,v.z]))}line(g,pts,'#c9c7c266',1.1)}
   if(ON.rocks&&H>8e7&&H<6e10){g.fillStyle='#a89f8f';g.globalAlpha=.7;for(const r of X.rocks){if(H<1.2e9&&r[2]>6)continue;const p=proj(X.rockAt(r,ms));if(!p||!Sky.on(p))continue;g.fillRect(p[0],p[1],1.3,1.3);if(r[0]&&(r[9]>500||r[2]>30&&r[8]<2.6)){Sky.spot(p,4,{kind:'rock',r});if(H>(r[2]>30?2e9:2e8)&&H<4e10)Sky.text(r[0],p[0]+6,p[1],{left:1,s:11.5,c:'#c9bfae'})}}g.globalAlpha=1}
   const order=BODIES.slice().sort((x,y)=>len(sub(y.p,cam.C))-len(sub(x.p,cam.C))),e=proj(B.Earth.p);
   for(const o of order){const p=proj(o.p),near=o.name!=='Sun'&&o.name!=='Earth'&&p&&e&&Math.hypot(p[0]-e[0],p[1]-e[1])<(o.name==='Moon'?9:0),inner=['Mercury','Venus','Mars'].includes(o.name);drawBody(g,o,!near&&!(inner&&H>4e9)&&!(o.name==='Earth'&&H>9e9)&&!(o.name==='Moon'&&H>2e7))}
   if(ON.craft)for(const n in X.craft){const q=X.craftAt(n,ms);if(!q)continue;const p=proj(q);if(!p||!Sky.on(p))continue;const d=e?Math.hypot(p[0]-e[0],p[1]-e[1]):99;if(d<12&&S.pick?.name!==n)continue;const j=proj(B.Jupiter.p);if(j&&n==='Juno'&&Math.hypot(p[0]-j[0],p[1]-j[1])<8)continue;g.fillStyle='#8fe3c0';g.beginPath();g.moveTo(p[0],p[1]-4.5);g.lineTo(p[0]+4,p[1]+3.5);g.lineTo(p[0]-4,p[1]+3.5);g.fill();Sky.text(n,p[0]+8,p[1],{left:1,s:12,c:'#a9ecd0',force:S.pick?.name===n});Sky.spot(p,6,{kind:'craft',name:n})}
  }else{const p=proj([0,0,0]);if(p&&Sky.on(p)){g.fillStyle='#ffe2a0';g.beginPath();g.arc(p[0],p[1],3.4,0,7);g.fill();Sky.text('Sun, and us',p[0]+9,p[1],{left:1,s:14,w:650,force:1});Sky.spot(p,6,{kind:'body',name:'Sun'})}if(sun&&H<2e13&&!X.warp)system(g,sun,ms)}
  if(ON.stars&&(b==='stars'||sun))reticle(g);
 };
 /* ---- moving around ---- */
 X.top=3.4e15;
 const LOW=()=>X.focus==='auto'?EXIT:X.focus==='free'?2e12:X.size(X.focus)?X.size(X.focus)*1.6:2e6;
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
 /* Jump: turn to face the star, run at it, and drop out beside it. */
 X.jump=s=>new Promise(done=>{
  if(X.focus===s.id&&X.H<2e13)return done(true);const id=++gone,F=X.spot(X.focus),T=[s[0]*LY,s[1]*LY,s[2]*LY],u=unit(sub(F,T)),v=[u[0],u[1]*CE+u[2]*SE,u[2]*CE-u[1]*SE],el1=Math.max(-1.4,Math.min(1.4,Math.asin(Math.max(-1,Math.min(1,v[2]))))),az0=X.az,el0=X.el,az1=az0+((Math.atan2(v[1],v[0])-az0)%(2*Math.PI)+3*Math.PI)%(2*Math.PI)-Math.PI,H0=X.H,H1=X.wide(s),mid=Math.min(H0,len(sub(F,T))*AU*.25),t0=performance.now(),ms=4200;
  X.freeP=F;X.focus='free';X.flying=1;S.pick=null;const end=()=>{X.warp=0;X.flying=0;X.focus=s.id;X.H=H1;X.az=az1+.5;X.el=.42;X.changed();settle();done(true)};if(calm)return end();
  const step=()=>{if(id!==gone||!X.on){X.warp=0;X.flying=0;return done(false)}const t=Math.min(1,(performance.now()-t0)/ms),turn=smooth(0,.22,t),run=smooth(.2,.86,t),drop=smooth(.8,1,t);X.az=az0+(az1-az0)*turn+.5*drop;X.el=el0+(el1-el0)*turn+(.42-el1)*drop;X.H=Math.exp(Math.log(H0)+(Math.log(Math.max(H1,mid))-Math.log(H0))*smooth(.05,.4,t)+(Math.log(H1)-Math.log(Math.max(H1,mid)))*smooth(.62,1,t));X.freeP=mix(F,T,run);X.warp=smooth(.2,.42,t)*(1-smooth(.74,.9,t));X.changed();t<1?requestAnimationFrame(step):end()};step()});
 /* Flying by hand among the stars: faster when nothing is near */
 const held=new Set(),FLY={KeyW:[0,0,-1],KeyS:[0,0,1],KeyA:[-1,0,0],KeyD:[1,0,0],KeyE:[0,1,0],KeyQ:[0,-1,0],ArrowUp:[0,0,-1],ArrowDown:[0,0,1],ArrowLeft:[-1,0,0],ArrowRight:[1,0,0]};let last=0;
 const fly1=now=>{if(!held.size||!X.on||!cam){last=0;return}const dt=Math.min(.05,(now-last)/1000||.016);last=now;
  if(X.focus!=='free'){X.freeP=X.spot(X.focus);X.focus='free';X.H=Math.max(X.H,2e13);S.pick=null}
  const near=X.around(cam.C,1)[0],v=Math.min(X.H*1.2,Math.max(X.H*.12,(near?near[1]:5)*LY*AU*1.1))/AU*(held.has('ShiftLeft')?4:1)*dt;let m=[0,0,0];for(const k of held){const f=FLY[k];if(f)m=add(m,[0,1,2].map(i=>cam.right[i]*f[0]+cam.up[i]*f[1]+cam.dir[i]*f[2]))}
  if(len(m)){m=unit(m);const q=[0,1,2].map(i=>X.freeP[i]+m[i]*v),far=len(q)/LY;X.freeP=far>900?q.map(c=>c*900/far):q}X.changed();requestAnimationFrame(fly1)};
 const among=()=>X.on&&!X.warp&&(X.H>1e12||X.byId.has(X.focus)||X.world(X.focus)||X.focus==='free');
 addEventListener('keydown',e=>{if(!among()||e.ctrlKey||e.metaKey||e.altKey||e.target.closest?.('input,select,textarea'))return;if(e.key==='Enter'&&X.target&&!e.target.closest?.('button,a')){e.preventDefault();X.go(X.target.s);return}if(!FLY[e.code]&&e.code!=='ShiftLeft')return;e.preventDefault();e.stopPropagation();const idle=!held.size;held.add(e.code);if(FLY[e.code]){gone++;X.flying=0}if(idle)requestAnimationFrame(fly1)},true);
 addEventListener('keyup',e=>{if(held.delete(e.code)&&!held.size)settle()});addEventListener('blur',()=>held.clear());
 X.go=async s=>{if(await X.jump(s))pick({kind:'star',s},false)};
 let drag=null;const pts=new Map();
 cv.addEventListener('pointerdown',e=>{if(!X.on)return;gone++;X.flying=0;pts.set(e.pointerId,[e.clientX,e.clientY]);try{cv.setPointerCapture(e.pointerId)}catch{}drag={x:e.clientX,y:e.clientY,m:0,pinch:0}});
 cv.addEventListener('pointermove',e=>{if(!X.on)return;if(!pts.has(e.pointerId)){hover({point:{x:e.clientX,y:e.clientY}});return}pts.set(e.pointerId,[e.clientX,e.clientY]);
  if(pts.size===2){const[a,b]=[...pts.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(drag.pinch)X.zoom((drag.pinch/d)**2);drag.pinch=d;drag.m=99;return}
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.m+=Math.abs(dx)+Math.abs(dy);drag.x=e.clientX;drag.y=e.clientY;if(drag.m>4){X.held=X.H>5e6;X.az-=dx*.005;X.el=Math.max(-1.45,Math.min(1.45,X.el+dy*.005));X.changed()}});
 const up=e=>{if(!pts.delete(e.pointerId)||!X.on)return;if(drag&&drag.m<=4){const o=Sky.near(e.clientX,e.clientY,8);if(o)pick(o,false)}settle()};
 cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
 cv.addEventListener('wheel',e=>{if(!X.on)return;e.preventDefault();gone++;X.flying=0;X.zoom(Math.exp((e.deltaMode?e.deltaY*30:e.deltaY)*.0035));settle()},{passive:false});
 X.load=()=>{if(X.asked)return;X.asked=1;
  Pack.points('data/stars.bin',['n','n','n','n','n','t','t']).then(([x,y,z,m,c,n,k])=>{const l=n.map((t,i)=>[x[i]/100,y[i]/100,z[i]/100,m[i]/100,c[i]/100,t,k[i]]);for(const s of l){s.c=tint(s[4]);s.M=s[3]-5*Math.log10(Math.hypot(s[0],s[1],s[2])/32.616)}X.stars=l;Feeds.log.hyg={ok:true,saved:1};known();redraw();X.planets=()=>{if(X.askedP)return;X.askedP=1;
   Feeds.data('systems.json').then(h=>{for(const[i,n,x,y,z,m,teff,rad,mass,type,sys]of h){let s=l[i];if(!s){const t=teff||4500,ci=t<3700?1.55:Math.max(-.3,Math.min(1.39,(8540-t)/5000));s=[x,y,z,m??12,ci,n,type];s.c=tint(ci);s.M=s[3]-5*Math.log10(Math.hypot(x,y,z)/32.616);l.push(s)}s.sys=sys;s.host=n;s.rad=rad;s.teff=teff;s.mass=mass}Feeds.log.exo={ok:true,saved:1};known();redraw();refresh()}).catch(()=>{X.askedP=0})};if(X.wantP)X.planets()}).catch(()=>{});
  Feeds.space().then(j=>{X.craft=j.craft;X.near=j.near;redraw();refresh()}).catch(()=>{})};
 /* names to fly to, and how big and bright each star is */
 function known(){X.byId.clear();X.stars.forEach((s,i)=>{const T=s.teff||4600*(1/(.92*s[4]+1.7)+1/(.92*s[4]+.62));s.id=s[5]||s.host||'Star '+i;while(X.byId.has(s.id)||B[s.id])s.id+=' ';if(s.host==='KOI-351')s[5]=s.id='Kepler-90';s.title=s[5]||s.host||'Unnamed star';s.T=T;s.L=10**((4.74-s.M+(T<4000?(4000-T)/900:0))/2.5);if(s.rad)s.L=s.rad**2*(T/5772)**4;s.R=695700*(s.rad||Math.max(.1,Math.min(900,Math.sqrt(s.L)*(5772/T)**2)));X.byId.set(s.id,s)})}
 X.loadRocks=()=>{if(X.askedR)return;X.askedR=1;Feeds.data('asteroids.json').then(l=>{X.rocks=l;Feeds.log.jpl={ok:true,saved:1};redraw()}).catch(()=>{})};
 return X;
})();
