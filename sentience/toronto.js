/* Everything else Toronto publishes: about a hundred map layers, neighbourhood figures and city figures.
   collector/toronto_atlas.py packs them once a week. The list loads when you reach Toronto, a layer when
   you turn it on, and the long ones (trees, pipes, hydrants) a few blocks at a time. */
const Atlas=(()=>{
 const BASE=CITY+'atlas/',INK=['#c2410c','#1d4ed8','#86198f','#0f766e','#be123c','#4d7c0f','#92400e','#a16207','#0369a1','#6d28d9','#374151','#15803d'];
 const OWN={green:'#3b8f45',trees:'#4d8a3f',wild:'#2f6b3a',subway:'#1d4ed8',rail:'#b91c1c',cycling:'#0f766e',mains:'#0369a1',bigmains:'#0369a1',hydrants:'#dc2626',beaches:'#0891b2'},on=new Map(),files={},cells={},trees={};let ix=null,want=null,kinds=null,by={},M={},drawnCells='',drawnTrees='';
 const get=u=>fetch(BASE+u).then(r=>{if(!r.ok)throw Error(u);return r.json()});
 const none={type:'FeatureCollection',features:[]};
 function load(){return want||=get('index.json').then(j=>{ix=j;for(const s of j.sets)by[s.k]=s;for(const m of j.metrics)M[m.k]=m;ix.has=new Set(j.cells);Feeds.log.atlas={ok:true,at:Date.parse(j.made+'T12:00')};for(const s of j.sets)if(s.on)start.add(s.k);refresh();return j}).catch(e=>{Feeds.log.atlas={ok:false,at:Date.now()};setTimeout(()=>want=null,6e4);throw e})}
 const start=new Set(),page=u=>'https://open.toronto.ca/dataset/'+u+'/';
 const group=k=>({people:'Who lives here, 2021 census',money:'Money and work',fun:'Pets, weddings and wildlife'})[k]||ix.groups.find(g=>g[0]===k)?.[1]||k;

 /* ---- layers on the map ---- */
 const shape=(s,r,i)=>{const g=r[7],p={i};if(!g)return{type:'Feature',properties:p,geometry:{type:'Point',coordinates:[r[0],r[1]]}};
  const c=g.map(l=>{const a=[];for(let j=0;j<l.length;j+=2)a.push([l[j],l[j+1]]);return a});return{type:'Feature',properties:p,geometry:s.t==='a'?{type:'MultiPolygon',coordinates:c.map(q=>[q])}:{type:'MultiLineString',coordinates:c}}};
 function layer(k){
  const s=by[k],id='at-'+k,c=on.get(k);if(map.getSource(id))return;
  map.addSource(id,{type:'geojson',data:none,tolerance:.2});
  if(s.t==='a'){map.addLayer({id,type:'fill',source:id,paint:{'fill-color':c,'fill-opacity':.2}},'street-name');map.addLayer({id:id+'-l',type:'line',source:id,paint:{'line-color':c,'line-width':1.6}},'street-name')}
  else if(s.t==='l')map.addLayer({id,type:'line',source:id,layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':c,'line-opacity':.85,'line-width':['interpolate',['linear'],['zoom'],9,k==='busroutes'?.7:1.4,13,3,17,6]}},'street-name');
  else map.addLayer({id,type:'circle',source:id,paint:{'circle-color':c,'circle-radius':['interpolate',['linear'],['zoom'],9,s.c>3000?1.5:2.6,12,s.c>3000?2.8:4.4,16,7],'circle-stroke-color':'#fff','circle-stroke-width':['interpolate',['linear'],['zoom'],9,s.c>3000?0:.7,13,1.4]}});
 }
 const put=(k,rows)=>{files[k]=rows;map.getSource('at-'+k)?.setData({type:'FeatureCollection',features:rows.map((r,i)=>shape(by[k],r,i))})};
 async function show(k){
  if(on.has(k)||!by[k])return;on.set(k,OWN[k]||INK.find(c=>![...on.values()].includes(c))||INK[on.size%INK.length]);
  if(by[k].t==='tree'){blocks();return}
  layer(k);
  if(by[k].h){drawnCells='';blocks()}else{if(!files[k]){by[k].wait=1;try{files[k]=await get(k+'.json')}catch{by[k].bad=1}by[k].wait=0}if(on.has(k)&&files[k])put(k,files[k])}
 }
 function hide(k){on.delete(k);const id='at-'+k;for(const l of [id+'-l',id])if(map.getLayer(l))map.removeLayer(l);if(map.getSource(id))map.removeSource(id);if(by[k]?.h)delete files[k];if(k==='trees')map.getSource('at-trees')?.setData(none)}
 const flip=k=>{start.delete(k);S.touched=1;on.has(k)?hide(k):show(k).then(again);again()};
 const again=()=>{S.force=1;bar();if(Hoods)hoods();refresh()};

 /* ---- a few blocks at a time ---- */
 const cellOf=(x,y)=>Math.floor((x+80)/.006)+'_'+Math.floor((y-43)/.004);
 const cell=k=>cells[k]||=ix.has.has(k)?get('c/'+k+'.json').catch(()=>{delete cells[k];return{}}):Promise.resolve({});
 function around(x,y,m){const dy=m/111320,dx=dy/.7228,out=[];for(let i=Math.floor((x-dx+80)/.006);i<=Math.floor((x+dx+80)/.006);i++)for(let j=Math.floor((y-dy-43)/.004);j<=Math.floor((y+dy-43)/.004);j++)out.push(i+'_'+j);return out}
 const far=(x,y,r)=>Math.hypot((r[0]-x)*.7228,r[1]-y)*111320;
 async function near(x,y,m){
  await load();const out={};
  for(const c of await Promise.all(around(x,y,m).map(cell)))for(const k in c)for(const r of c[k]){const d=far(x,y,r);if(d<=m)(out[k]||=[]).push([d,r])}
  for(const k in out)out[k].sort((a,b)=>a[0]-b[0]);return out;
 }
 function sight(){const b=map.getBounds(),c=map.getCenter(),z=map.getZoom(),r=z>16?900:z>15?1500:2100;return around(c.lng,c.lat,r).filter(k=>{const[i,j]=k.split('_').map(Number),x=i*.006-80,y=j*.004+43;return x<b.getEast()&&x+.006>b.getWest()&&y<b.getNorth()&&y+.004>b.getSouth()})}
 const roof=(x,y,d)=>{const r=(1.1+Math.min(d,110)*.045)/111320,a=[];for(let i=0;i<=7;i++){const t=i*Math.PI*2/7;a.push([x+r*Math.cos(t)/.7228,y+r*Math.sin(t)])}return a};
 async function blocks(){
  if(!ix||Space.on)return;const z=map.getZoom(),heavy=[...on.keys()].filter(k=>by[k].h&&k!=='trees'),ks=z>=13.4?sight():[],id=ks.join()+heavy;
  if(id!==drawnCells){drawnCells=id;const got=await Promise.all(heavy.length?ks.map(cell):[]);if(id!==drawnCells)return;for(const k of heavy)if(on.has(k))put(k,got.flatMap(c=>c[k]||[]))}
  const tk=on.has('trees')&&z>=15?ks:[],ti=tk.join();if(ti===drawnTrees)return;drawnTrees=ti;
  if(tk.length)kinds||=await get('trees.json').catch(()=>[]);
  const L=await Promise.all(tk.map(k=>trees[k]||=get('t/'+k+'.json').catch(()=>[])));if(ti!==drawnTrees)return;
  if(!map.getSource('at-trees')){if(!tk.length)return;map.addSource('at-trees',{type:'geojson',data:none,tolerance:0});
   map.addLayer({id:'at-trees',type:'fill-extrusion',source:'at-trees',minzoom:15,paint:{'fill-extrusion-color':['match',['%',['get','s'],5],0,'#6f9a5b',1,'#84a964',2,'#5d8b57',3,'#97b36b','#779f66'],'fill-extrusion-base':['*',['get','h'],.28],'fill-extrusion-height':['interpolate',['linear'],['zoom'],15,0,15.6,['get','h']],'fill-extrusion-opacity':.88}},'picked')}
  const F=[];for(const a of L)for(let i=0;i<a.length;i+=4){const x=a[i]/1e5-80,y=a[i+1]/1e5+43,d=a[i+3];F.push({type:'Feature',properties:{s:a[i+2],d,x,y,h:Math.min(24,3+d*.2)},geometry:{type:'Polygon',coordinates:[roof(x,y,d)]}})}
  map.getSource('at-trees').setData({type:'FeatureCollection',features:F});
 }
 /* what is under the pointer */
 function at(pt){
  if(!on.size||Space.on)return null;const box=[[pt.x-4,pt.y-4],[pt.x+4,pt.y+4]],ls=t=>[...on.keys()].filter(k=>by[k].t===t&&map.getLayer('at-'+k)).map(k=>'at-'+k);
  for(const [t,b] of [['p',box],['l',box],['tree',pt],['a',pt]]){const l=ls(t);if(!l.length)continue;const f=map.queryRenderedFeatures(b,{layers:l})[0];if(!f)continue;const k=f.layer.id.slice(3);
   if(t==='tree'){const p=f.properties,n=kinds[p.s]||'Tree';return{kind:'tree',n,p,key:p.x+','+p.y}}
   const r=files[k]?.[f.properties.i];if(r)return item(k,r)}
  return null;
 }
 const item=(k,r)=>({kind:'atlas',k,r,key:k+r[0]+','+r[1]+r[2]});
 const go=(k,r)=>{if(!on.has(k)&&by[k].t!=='tree')show(k).then(bar);pick(item(k,r),false);const c=map.getCenter();if(map.getZoom()<14.5||far(c.lng,c.lat,r)>700)fly([r[0],r[1]],by[k].t==='a'?6:.9)};

 /* ---- neighbourhoods ---- */
 const pop=h=>Hoods.features.find(f=>+f.properties.HOOD_ID===h)?.properties.POPULATION_2025||0;
 const rate=m=>m.r||=!m.c?m.v:m.v.map((v,i)=>v==null?null:m.per==='k'?v/pop(ix.hoods[i])*1000:v/ix.km2[i]);
 const per=m=>m.per==='k'?'per 1,000 residents':m.per==='km2'?'per square km':m.unit==='%'?'':m.unit==='$'?'':m.unit==='year'?'':m.unit;
 const fm=(m,v)=>v==null?'No figure':m.unit==='year'&&!m.c?String(Math.round(v)):m.unit==='$'?'$'+nf(Math.round(v)):m.c?nf(v,v<10?1:0):nf(v,v%1?1:0)+(m.unit==='%'?'%':'');
 function colour(){
  const m=M[S.am],r=rate(m),q=quant([...r].filter(v=>v!=null));S.hoodCuts=q;const f=['match',['to-number',['get','HOOD_ID']]],g=LIGHT.map(()=>[]);let empty=[];
  r.forEach((v,i)=>v==null?empty.push(ix.hoods[i]):g[q.filter(c=>v>=c).length].push(ix.hoods[i]));g.forEach((l,i)=>l.length&&f.push(l,LIGHT[i]));f.push('#d9d9d2');return f;
 }
 const label=h=>{const m=M[S.am],i=ix.hoods.indexOf(+h.HOOD_ID);return[h.AREA_NAME,`${m.n}: ${fm(m,rate(m)[i])} ${per(m)}`]};
 function chooser(){
  const groups={};for(const m of ix?ix.metrics:[])(groups[m.g]||=[]).push(m);
  const sel=el('select',{'aria-label':'Colour the neighbourhoods by','data-k':'crime'},el('optgroup',{label:'Crime, 2014 to 2025'},Object.entries(CR).map(([v,l])=>el('option',{value:v},l))),['people',...(ix?ix.groups.map(g=>g[0]):[])].filter(k=>groups[k]).map(k=>el('optgroup',{label:group(k)},groups[k].map(m=>el('option',{value:'@'+m.k},m.n)))));
  sel.value=S.am?'@'+S.am:S.crime;sel.onchange=()=>{const v=sel.value;if(v[0]==='@')S.am=v.slice(1);else{S.am=null;S.crime=v}ON.hoods=1;S.force=1;bar();hoods().then(refresh)};return sel;
 }
 const seen=m=>m.d&&/^\d{4}-\d\d/.test(m.d)?'Updated '+new Date(m.d+'T12:00').toLocaleDateString('en-CA',{month:'long',year:'numeric'}):m.d||'';
 function metric(){
  const m=M[S.am],r=rate(m),l=ix.hoods.map((h,i)=>[Hoods.features.find(f=>+f.properties.HOOD_ID===h).properties,r[i],m.v[i]]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]),mid=l[l.length>>1],u=per(m),line=([p,v,c],i)=>row(`${i}. ${p.AREA_NAME}`,fm(m,v),{sub:m.c?nf(c)+' in all':'',on:()=>pick({kind:'hood',p})});
  return[P(`${m.n}: ${fm(m,l[0][1])}${u?' '+u:''} in ${l[0][0].AREA_NAME}, ${fm(m,l.at(-1)[1])} in ${l.at(-1)[0].AREA_NAME}.`,'lead'),chooser(),el('div',{style:'height:12px'}),legend(S.hoodCuts,LIGHT,v=>fm(m,v)),P([u&&cap(u)+'.','The middle neighbourhood is '+mid[0].AREA_NAME+', at '+fm(m,mid[1])+'.',m.s,m.d==='2021 census'?'From the 2021 census.':seen(m)+'.'].filter(Boolean).join(' '),'note'),
   rows(l.slice(0,5).map((x,i)=>line(x,i+1))),H('At the other end'),rows(l.slice(-3).map((x,i)=>line(x,l.length-2+i))),
   csv('toronto-'+slug(m.n),['neighbourhood','id',m.n+(u?' '+u:''),...(m.c?['count']:[])],()=>l.map(([p,v,c])=>[p.AREA_NAME,p.HOOD_ID,Math.round(v*100)/100,...(m.c?[c]:[])]))];
 }
 /* one neighbourhood, everything known */
 function hood(p){
  if(!ix)return[];const i=ix.hoods.indexOf(+p.HOOD_ID),g={};for(const m of ix.metrics)(g[m.g]||=[]).push(m);
  return['people',...ix.groups.map(x=>x[0])].filter(k=>g[k]).flatMap(k=>[H(group(k)),rows(g[k].filter(m=>m.v[i]!=null).map(m=>{const r=rate(m),rk=r.filter(v=>v!=null&&v>r[i]).length+1,n=r.filter(v=>v!=null).length;return row(m.n,m.c?nf(m.v[i]):fm(m,m.v[i]),{sub:`${m.c?fm(m,r[i])+' '+per(m)+', ':''}${rk>n/2?ord(n-rk+1)+' lowest':ord(rk)+' highest'} of ${n}`,pressed:S.am===m.k,on:()=>{S.am=m.k;ON.hoods=1;S.force=1;bar();hoods().then(refresh)}})}))]);
 }

 /* ---- the list of layers ---- */
 function list(){
  if(!ix)return[H('City files'),P(down('atlas')?'The city files did not load. Trying again in a minute.':'Loading the city files.','note')];
  const f=el('input',{type:'search',class:'find',placeholder:`Find one of ${ix.sets.length}`,'aria-label':'Find a city file','data-k':'atq',autocomplete:'off'}),box=el('div',{});f.value=S.atq||'';
  const line=s=>row(s.n,big(s.c),{sub:s.wait?'Loading':s.bad?'Did not load':s.h&&on.has(s.k)&&map.getZoom()<(s.t==='tree'?15:13.4)?'On. Go down to street height to see them':'',pressed:on.has(s.k),on:()=>flip(s.k)});
  const fill=()=>{const v=(S.atq||'').toLowerCase().trim();box.replaceChildren(...(v?[rows(ix.sets.filter(s=>(s.n+' '+group(s.g)).toLowerCase().includes(v)).map(line))]:ix.groups.map(([k,n])=>{const l=ix.sets.filter(s=>s.g===k),a=l.filter(s=>on.has(s.k)).length,d=el('details',{class:'files',...(S['at'+k]?{open:''}:{})},el('summary',{},n,el('small',{},a?`${a} on, ${l.length} in all`:l.length+' files')),rows(l.map(line)));d.ontoggle=()=>S['at'+k]=d.open;return d})));if(v&&!box.querySelector('li'))box.replaceChildren(P('Nothing by that name.','note'))};
  f.oninput=()=>{S.atq=f.value;fill()};fill();
  return[H('Put it on the map'),P(`${nf(ix.sets.reduce((a,s)=>a+s.c,0))} records from ${ix.sets.length} city files. Turn on as many as you like, then click one.`,'note'),f,box,on.size>1&&el('button',{class:'back',on:()=>{[...on.keys()].forEach(hide);again()}},'Turn them all off')];
 }
 function figures(){
  if(!ix)return[];const g={};for(const f of ix.figures)(g[f[0]]||=[]).push(f);
  const val=f=>typeof f[2]==='string'?f[2]:f[6]==='$'?'$'+big(f[2]):f[6]==='%'?nf(f[2],f[2]<1?2:1)+'%':nf(f[2]);
  return[H('The city in numbers'),...['money','home','move','help','kids','park','fun'].filter(k=>g[k]).map(k=>{const d=el('details',{class:'files',...(S['fg'+k]?{open:''}:{})},el('summary',{},group(k),el('small',{},g[k].length+' figures')),rows(g[k].map(f=>row(f[1],val(f),{sub:f[3],spark:f[5].length>3?f[5]:null}))));d.ontoggle=()=>S['fg'+k]=d.open;return d})];
 }

 /* ---- street level ---- */
 const m=d=>d<1000?Math.round(d/10)*10+' m':(d/1000).toFixed(1)+' km';
 async function street(c){
  const R=300,n=await near(c.lng,c.lat,R).catch(()=>null);if(!n)return[];const ks=Object.keys(n),all=ks.reduce((a,k)=>a+n[k].length,0);if(!all)return[];
  return[H(`City files within ${R} m`),P(`${nf(all)} records from ${ks.length} files around the middle of the screen. Click one to put it on the map.`,'note'),...ix.groups.map(([g,t])=>{const l=ix.sets.filter(s=>s.g===g&&n[s.k]);if(!l.length)return null;
   const d=el('details',{class:'files',...(S['nr'+g]?{open:''}:{})},el('summary',{},t,el('small',{},nf(l.reduce((a,s)=>a+n[s.k].length,0)))),rows(l.map(s=>{const[q,r]=n[s.k][0];return row(s.n,nf(n[s.k].length),{sub:`Closest: ${r[2]}, ${m(q)}`,pressed:on.has(s.k),on:()=>{on.has(s.k)?flip(s.k):go(s.k,r)}})})));d.ontoggle=()=>S['nr'+g]=d.open;return d}),on.has('trees')||!by.trees?null:el('button',{class:'back',on:()=>flip('trees')},'Show the street trees')];
 }
 async function building(o){
  const n=await near(o.at[0],o.at[1],600).catch(()=>null);if(!n)return[];
  const pts=o.g.coordinates[0],edge=r=>{let b=1e9;for(let i=0;i<pts.length-1;i++){const ax=(pts[i][0]-r[0])*.7228,ay=pts[i][1]-r[1],bx=(pts[i+1][0]-r[0])*.7228-ax,by=pts[i+1][1]-r[1]-ay,t=Math.max(0,Math.min(1,-(ax*bx+ay*by)/(bx*bx+by*by||1e-20)));b=Math.min(b,Math.hypot(ax+t*bx,ay+t*by))}return b*111320};
  const skip=new Set(['shootings','homicides','crashes','biketheft','fires','signals','junctions','streets','benches','bins','shelters','bikerings','hydrants','stops','digs','mains','bigmains','rail','busroutes','cycling','repaving','roadworks','sidewalks','outfalls']),here=[];
  for(const s of ix.sets)if(!skip.has(s.k)&&s.t==='p')for(const[d,r]of n[s.k]||[])if(inside([r[0],r[1]],o.g)||d<150&&edge(r)<9)here.push([s,r]);
  const close=['subway','stops','libraries','schools','daycare','rec','washrooms','fountains','rinks','greenp','hydrants','cams'].map(k=>n[k]&&[by[k],n[k][0]]).filter(Boolean).sort((a,b)=>a[1][0]-b[1][0]),c=(k,q)=>(n[k]||[]).filter(x=>x[0]<=q).length;
  const facts=[c('crashes',200)&&row('Serious road collisions',c('crashes',200),{sub:'Within 200 m, five years'}),c('digs',200)&&row('Open permits to dig up the road',c('digs',200),{sub:'Within 200 m'}),c('shops',200)&&row('Licensed shops and restaurants',c('shops',200),{sub:'Within 200 m'}),n.streets&&row('Traffic outside',n.streets[0][1][3].replace(' vehicles a day',''),{sub:'Vehicles a day, '+n.streets[0][1][2]}),n.mains&&row('Water main',(n.mains[0][1][2].match(/laid (\d+)/)||['',''])[1],{sub:n.mains[0][1][2].replace(/, laid.*/,'')+' under '+(n.mains[0][1][3]||'the street')})].filter(Boolean);
  return[here.length&&H('Also on file here'),here.length&&rows(here.slice(0,S.allhere?99:8).map(([s,r])=>row(r[2],'',{sub:[s.n,r[3]].filter(Boolean).join('. '),img:r[6],on:()=>go(s.k,r)}))),more('here',8,here.length),facts.length&&H('Around it'),facts.length&&rows(facts),close.length&&H('Closest'),close.length&&rows(close.map(([s,[d,r]])=>row(r[2],m(d),{sub:s.n,on:()=>go(s.k,r)})))];
 }

 /* ---- cards ---- */
 CARD.atlas=({k,r})=>{const s=by[k],l=(r[4]||[]);
  return[back(),el('h2',{},r[2]),P([r[3],r[3]&&s.n.toLowerCase().startsWith(r[3].toLowerCase())?'':s.n].filter(Boolean).join('. '),'sub'),r[6]&&(()=>{const i=el('img',{src:r[6]+(k==='cams'?'?'+Math.floor(Date.now()/12e4):''),alt:r[2],style:'width:100%;border-radius:6px;margin-bottom:12px'});i.onerror=()=>i.remove();return i})(),
   ...l.filter(x=>x[1].length>70).map(x=>P(x[1])),l.some(x=>x[1].length<=70)&&rows(l.filter(x=>x[1].length<=70).map(x=>row(x[0],x[1]))),
   el('div',{style:'height:14px'}),r[5]&&/^https?:/.test(r[5])&&P(link('Open its page',r[5])),map.getZoom()<14.5&&s.t!=='a'&&el('button',{class:'go',on:()=>fly([r[0],r[1]],.9)},'Go down to it'),
   s.s&&P(s.s,'note'),P([link('City of Toronto: '+s.n.toLowerCase(),page(s.u)),seen(s)?'. '+seen(s)+'.':'']),on.has(k)&&el('button',{class:'back',on:()=>{S.pick=null;flip(k)}},'Take this file off the map')].filter(x=>x)};
 CARD.tree=({n,p})=>[back(),el('h2',{},cap(n)),P('Street tree','sub'),rows(row('Trunk',p.d?p.d+' cm across':'Not measured'),row('Street trees of this kind in view',nf(new Set(map.querySourceFeatures('at-trees',{filter:['==',['get','s'],p.s]}).map(f=>f.properties.x+','+f.properties.y)).size))),P('The size on the map is a guess from the trunk. The city does not record height.','note'),P(link('City of Toronto: street trees',page('street-tree-data')))];

 const busy=()=>[...on.keys()].some(k=>by[k].t!=='tree');
 const chips=()=>[...on].map(([k,c])=>el('button',{'aria-pressed':'true',title:'Take it off the map',on:()=>flip(k)},el('i',{style:`background:${c};box-shadow:0 0 0 1.5px #fff`}),by[k].n));
 const find=n=>!ix?[]:[...ix.sets.filter(s=>s.n.toLowerCase().includes(n)).slice(0,4).map(s=>[s.n,`Toronto, ${nf(s.c)} on the map`,()=>{if(!on.has(s.k))flip(s.k);if(!inToronto()||s.h)fly([-79.385,s.h?43.65:43.7],s.h?1.4:42)}]),...ix.metrics.filter(q=>q.n.toLowerCase().includes(n)).slice(0,3).map(q=>[q.n,'Toronto, by neighbourhood',()=>{S.am=q.k;ON.hoods=1;hoods();fly([-79.385,43.7],42)}])];
 /* called whenever the view settles */
 function settle(TO){if(!TO)return;load().then(()=>{if(S.b.id==='street'&&!S.touched&&!S.began){S.began=1;for(const k of ['trees','subway','cams','art','events'])show(k).then(bar)}bar();blocks()}).catch(()=>{})}
 return{busy,load,settle,at,colour,label,chooser,metric,hood,list,figures,street,building,chips,find,on,get ix(){return ix}};
})();
Feeds.src.atlas=['City of Toronto Open Data','https://open.toronto.ca/','More than a hundred files, collected once a week under the Open Government Licence, Toronto. Each one has its own link on its card. Private houses are only counted by neighbourhood.'];
window.Atlas=Atlas;
