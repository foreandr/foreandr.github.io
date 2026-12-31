/* Sentience. The view is one number, height above the ground. Each band of heights has its own
   layers, its own controls and its own data. */
const $=s=>document.querySelector(s);
const el=(t,a={},...kids)=>{const e=document.createElement(t);for(const k in a){if(k==='on')e.onclick=a[k];else if(k==='html')e.innerHTML=a[k];else if(a[k]!=null&&a[k]!==false)e.setAttribute(k,a[k])}e.append(...kids.flat().filter(x=>x!=null));return e};
const cap=s=>s?s[0].toUpperCase()+s.slice(1):s;
const nf=(v,d=0)=>v.toLocaleString('en-CA',{maximumFractionDigits:d,minimumFractionDigits:d});
const big=v=>{const a=Math.abs(v);for(const [n,u] of [[1e12,'T'],[1e9,'B'],[1e6,'M']])if(a>=n)return (v/n).toFixed(a/n>=100?0:1)+u;return nf(v,a<10&&v%1?1:0)};
const ago=t=>{const s=(Date.now()-t)/1000;return s<50?'just now':s<5400?Math.max(1,Math.round(s/60))+' min ago':s<172800?Math.round(s/3600)+' h ago':Math.round(s/86400)+' days ago'};
const calm=matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---- heights ---- */
const EXIT=2.6e5; // above this the map hands over to the space camera
const BANDS=[
 {id:'stars',name:'Stars',lo:1e12,hi:3.4e15,go:2.4e14,eg:'the nearest suns'},
 {id:'outer',name:'Planets',lo:1.5e9,hi:1e12,go:2.2e10,eg:'Jupiter to Voyager'},
 {id:'sun',name:'Sun',lo:3e7,hi:1.5e9,go:7e8,eg:'inner planets, asteroids'},
 {id:'moon',name:'Moon',lo:EXIT,hi:3e7,go:1.7e6,eg:'phase, eclipses, near misses'},
 {id:'orbit',name:'Orbit',lo:3e4,hi:EXIT,go:45000,eg:'satellites'},
 {id:'world',name:'World',lo:6000,hi:3e4,go:13000,eg:'economies, quakes, storms'},
 {id:'country',name:'Country',lo:600,hi:6000,go:3900,eg:'provinces, states, jobs'},
 {id:'sky',name:'Sky',lo:70,hi:600,go:220,eg:'planes, radar, counties'},
 {id:'city',name:'City',lo:4,hi:70,go:42,eg:'transit, neighbourhoods, air'},
 {id:'street',name:'Street',lo:.15,hi:4,go:1.3,eg:'buildings, landmarks'}];
const band=km=>BANDS.find(b=>km>=b.lo)||BANDS.at(-1);
const dist=k=>k>=5e12?(k/9.4607e12).toPrecision(3)+' light years':k>=1.2e9?nf(k/AU,k/AU<20?1:0)+' AU':k>=1e6?nf(k/1e6,k<1e7?1:0)+' million km':k>=100?nf(+k.toPrecision(3))+' km':k>=1?k.toFixed(1)+' km':nf(k*1000)+' m';const kmText=dist;

const map=new maplibregl.Map({container:'map',attributionControl:false,minZoom:-2,maxZoom:18,maxPitch:70,renderWorldCopies:false,
 center:[-60,28],zoom:.3,fadeDuration:0,pixelRatio:Math.min(devicePixelRatio||1,1.5),
 style:{version:8,projection:{type:'globe'},glyphs:'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
  sources:{
   earth:{type:'raster',tileSize:384,maxzoom:8,tiles:['https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg']},
   far:{type:'geojson',data:{type:'FeatureCollection',features:[]},maxzoom:2,tolerance:.8},
   countries:{type:'geojson',data:{type:'FeatureCollection',features:[]},maxzoom:7,tolerance:.8},
   states:{type:'geojson',data:{type:'FeatureCollection',features:[]},maxzoom:7,tolerance:.8},
   local:{type:'geojson',data:{type:'FeatureCollection',features:[]},maxzoom:9,tolerance:.8},
   alerts:{type:'geojson',data:{type:'FeatureCollection',features:[]}},
   hoods:{type:'geojson',data:{type:'FeatureCollection',features:[]},promoteId:'HOOD_ID'},
   picked:{type:'geojson',data:{type:'FeatureCollection',features:[]}},
   osm:{type:'vector',url:'https://tiles.openfreemap.org/planet'}},
  layers:[
   // Layers that share a data file sit together: every switch between files makes the map redraw a mask per tile.
   {id:'bg',type:'background',paint:{'background-color':['interpolate',['linear'],['zoom'],3,'#0e2b2c',7,'#a9c5c6',9,'#a9c5c6',9.6,'#f1eee4']}},
   {id:'land-far',type:'fill',source:'far',maxzoom:3.3,filter:['!',['has','lake']],paint:{'fill-antialias':false,'fill-color':'#2a4640'}},
   {id:'choro',type:'fill',source:'far',minzoom:1.1,maxzoom:3.4,filter:['!',['has','lake']],paint:{'fill-antialias':false,'fill-color':'#2a4640','fill-opacity':['interpolate',['linear'],['zoom'],2.9,1,3.4,0]}},
   {id:'lakes-far',type:'fill',source:'far',minzoom:2,maxzoom:3.3,filter:['has','lake'],paint:{'fill-antialias':false,'fill-color':'#0e2b2c'}},
   {id:'country-line-far',type:'line',source:'far',minzoom:.6,maxzoom:3.3,filter:['!',['has','lake']],paint:{'line-color':'#0c2422','line-width':.8}},
   {id:'country-on',type:'line',source:'far',maxzoom:3.3,layout:{visibility:'none'},paint:{'line-color':'#f08a3c','line-width':2.4}},
   {id:'earth',type:'raster',source:'earth',maxzoom:2.02,paint:{'raster-opacity':['interpolate',['linear'],['zoom'],1.1,1,2,0],'raster-fade-duration':0}},
   {id:'land',type:'fill',source:'countries',minzoom:3.3,maxzoom:9.7,filter:['!',['has','lake']],paint:{'fill-antialias':false,'fill-color':['interpolate',['linear'],['zoom'],3,'#2a4640',7,'#f1eee4']}},
   {id:'state-hit',type:'fill',source:'states',minzoom:3.3,maxzoom:12,paint:{'fill-opacity':0}},
   {id:'state-fill',type:'fill',source:'states',minzoom:3.1,maxzoom:7.5,paint:{'fill-color':'#fff','fill-opacity':0}},
   {id:'state-line',type:'line',source:'states',minzoom:3.3,maxzoom:9.7,paint:{'line-color':['interpolate',['linear'],['zoom'],3,'#dfeae2',7,'#50665d'],'line-opacity':['interpolate',['linear'],['zoom'],3,.15,4.5,.55],'line-width':.8}},
   {id:'state-on',type:'line',source:'states',minzoom:3.3,maxzoom:12,layout:{visibility:'none'},paint:{'line-color':'#d1601a','line-width':2.4}},
   {id:'lakes',type:'fill',source:'countries',minzoom:3.3,maxzoom:9.2,filter:['has','lake'],paint:{'fill-antialias':false,'fill-color':['interpolate',['linear'],['zoom'],3,'#0e2b2c',7,'#a9c5c6']}},
   {id:'country-line',type:'line',source:'countries',minzoom:3.3,maxzoom:9.7,filter:['!',['has','lake']],paint:{'line-color':['interpolate',['linear'],['zoom'],3,'#0c2422',7,'#31463e'],'line-width':['interpolate',['linear'],['zoom'],0,.4,6,1.5],'line-opacity':['interpolate',['linear'],['zoom'],1,.4,2,1,9,1,10,0]}},
   {id:'country-on2',type:'line',source:'countries',minzoom:3.3,maxzoom:9.7,layout:{visibility:'none'},paint:{'line-color':'#f08a3c','line-width':2.4}},
   {id:'local-fill',type:'fill',source:'local',minzoom:5.5,maxzoom:12,paint:{'fill-color':'#fff','fill-opacity':0}},
   {id:'local-line',type:'line',source:'local',minzoom:5.5,maxzoom:12,paint:{'line-color':'#6d7f76','line-opacity':.5,'line-width':.6}},
   {id:'alert-fill',type:'fill',source:'alerts',minzoom:3,maxzoom:12,layout:{visibility:'none'},paint:{'fill-color':['match',['get','level'],'warning','#d9381e','watch','#e8962e','#8a7fb5'],'fill-opacity':.32}},
   {id:'wood',type:'fill',source:'osm','source-layer':'landcover',minzoom:11,filter:['in',['get','class'],['literal',['wood','grass']]],paint:{'fill-color':'#dfe8d3','fill-opacity':.7}},
   {id:'green',type:'fill',source:'osm','source-layer':'park',minzoom:9,paint:{'fill-color':'#dbe6cf'}},
   {id:'hood-fill',type:'fill',source:'hoods',minzoom:8,maxzoom:15,paint:{'fill-color':'#fff','fill-opacity':0}},
   {id:'hood-line',type:'line',source:'hoods',minzoom:8,paint:{'line-color':'#4a5f56','line-opacity':.6,'line-width':['case',['boolean',['feature-state','on'],false],3,.7]}},
   {id:'water',type:'fill',source:'osm','source-layer':'water',minzoom:8.5,paint:{'fill-color':'#a9c5c6'}},
   {id:'road-case',type:'line',source:'osm','source-layer':'transportation',minzoom:11,filter:['in',['get','class'],['literal',['motorway','trunk','primary','secondary','tertiary','minor']]],layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#cfcab9','line-width':['interpolate',['exponential',1.6],['zoom'],11,.8,18,['match',['get','class'],['motorway','trunk','primary'],34,['secondary','tertiary'],26,16]]}},
   {id:'road',type:'line',source:'osm','source-layer':'transportation',minzoom:8,filter:['in',['get','class'],['literal',['motorway','trunk','primary','secondary','tertiary','minor']]],layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':['match',['get','class'],['motorway','trunk'],'#fbf0cf','#ffffff'],'line-opacity':['interpolate',['linear'],['zoom'],8,.5,11,1],'line-width':['interpolate',['exponential',1.6],['zoom'],8,.6,11,.7,18,['match',['get','class'],['motorway','trunk','primary'],30,['secondary','tertiary'],22,13]]}},
   {id:'rail',type:'line',source:'osm','source-layer':'transportation',minzoom:11,filter:['in',['get','class'],['literal',['rail','transit']]],paint:{'line-color':'#a6a294','line-width':1}},
   {id:'build-flat',type:'fill',source:'osm','source-layer':'building',minzoom:14.4,filter:['<',['coalesce',['get','render_height'],0],14],paint:{'fill-antialias':false,'fill-color':'#dcd6c6'}},
   {id:'build',type:'fill-extrusion',source:'osm','source-layer':'building',minzoom:14,filter:['any',['>=',['coalesce',['get','render_height'],0],14],['>=',['zoom'],16]],paint:{'fill-extrusion-color':['interpolate',['linear'],['coalesce',['get','render_height'],5],0,'#e2dccd',60,'#c9c6b6',250,'#8fa79d'],'fill-extrusion-height':['coalesce',['get','render_height'],5],'fill-extrusion-base':['coalesce',['get','render_min_height'],0]}},
   {id:'picked',type:'fill-extrusion',source:'picked',minzoom:12,paint:{'fill-extrusion-color':'#e07a2f','fill-extrusion-height':['+',['get','h'],.6],'fill-extrusion-base':['get','b']}},
   {id:'street-name',type:'symbol',source:'osm','source-layer':'transportation_name',minzoom:13.5,layout:{'symbol-placement':'line','text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':12},paint:{'text-color':'#4e5a50','text-halo-color':'#fffdf6','text-halo-width':1.4}},
   {id:'place-name',type:'symbol',source:'osm','source-layer':'poi',minzoom:15,filter:['all',['has','name'],['<=',['coalesce',['get','rank'],99],['step',['zoom'],14,16,40,17,400]]],layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':11.5,'text-max-width':8,'symbol-sort-key':['coalesce',['get','rank'],99],'text-padding':4},paint:{'text-color':'#7a3f12','text-halo-color':'#fffdf6','text-halo-width':1.5}},
   {id:'house-number',type:'symbol',source:'osm','source-layer':'housenumber',minzoom:16.6,layout:{'text-field':['get','housenumber'],'text-font':['Noto Sans Regular'],'text-size':10.5,'text-padding':3},paint:{'text-color':'#59645c','text-halo-color':'#fffdf6','text-halo-width':1.2}}
  ]}});
map.scrollZoom.setWheelZoomRate(1/110);map.scrollZoom.setZoomRate(1/60);map.dragRotate.enable();map.touchZoomRotate.enable();map.keyboard.enable();
const circ=lat=>40030e3*Math.cos(lat*D2R);
const camPx=()=>map.getContainer().clientHeight*.5/Math.tan((map.getVerticalFieldOfView?.()||36.87)*D2R/2);
const height=()=>circ(map.getCenter().lat)*camPx()/(512*2**map.getZoom())/1000;
const zoomFor=(km,lat)=>Math.log2(circ(lat)*camPx()/(512*km*1000));
const wide=()=>innerWidth>1000;
const LEFT=()=>wide()?344:0,RIGHT=()=>wide()&&S.desk?372:0;
const pad=()=>wide()?{right:RIGHT(),left:LEFT(),top:0,bottom:0}:{bottom:innerHeight*.46,top:50,left:0,right:0};
/* Up: the map zooms out to its limit, then space takes over. Down: the reverse, turned to face the target. */
async function rise(km,focus){
 if(!Space.on){await new Promise(r=>{map.once('moveend',r);map.easeTo({zoom:-1.95,pitch:0,bearing:0,duration:calm?0:Math.min(1100,200+(map.getZoom()+2)*110),easing:t=>t*t,essential:true})});if(!Space.on)Space.enter()}
 Space.held=0;return Space.to(km,{focus:focus||'auto'});
}
async function fly(c,km,o={}){
 if(Space.on){if(Space.focus!=='auto')await Space.to(3e6,{focus:'auto'});await Space.to(EXIT*.9,{at:c,soft:1});if(Space.on)return;await new Promise(r=>setTimeout(r,30))}
 const landed=new Promise(r=>map.once('moveend',r));
 const to={center:c,zoom:zoomFor(km,c[1]),pitch:o.pitch??(km<3?52:km<70?28:0),bearing:o.bearing??0,padding:pad(),essential:true};
 if(calm)map.jumpTo(to);else{const dz=Math.abs(to.zoom-map.getZoom());map.flyTo({...to,duration:o.ms||Math.min(1900,600+dz*140),curve:dz>5?1.15:1.3})}
 return landed;
}

/* ---- state ---- */
const S={desk:(()=>{if(innerWidth<=1000)return 0;try{return localStorage.getItem('sentience-desk')==='0'?0:1}catch{return 1}})(),rm:null,ry:null,sat:'',b:BANDS[0],pick:null,metric:'NY.GDP.PCAP.CD',year:null,ind:null,crime:'AUTOTHEFT',crimeYear:2025,play:null};
const ON={stars:1,starnames:1,hz:1,orbits:1,craft:1,rocks:1,stations:1,'gps-ops':1,geo:1,visual:1,starlink:1,night:1,quakes:1,events:1,alerts:0,'p:minerals':1,'p:power':0,'p:airports':0,'p:volcanoes':1,'p:bigquakes':0,'p:heritage':0,'p:ports':0,planes:1,radar:0,ttc:1,bikes:0,calls:0,hoods:1,wiki:1};
const LIVE={planes:[],ttc:[],quakes:[],events:[],bikes:[],calls:[],wiki:[]};
const PLACES=[['p:power','Power','#ffd166'],['p:minerals','Minerals','#c79bff'],['p:airports','Airports','#9fd3ff'],['p:volcanoes','Volcanoes','#ff6b57'],['p:bigquakes','Past quakes','#ff9d6b'],['p:heritage','Heritage','#ff9ec7'],['p:ports','Ports','#7fd4c1']];
const LAYERS={
 stars:[['stars','Stars','#dfe7ff'],['starnames','Names','#8fa3c9'],['orbits','Orbits','#8fb7c9'],['hz','Where water could be liquid','#5fd39a']],
 outer:[['orbits','Orbits','#8fb7c9'],['craft','Spacecraft','#8fe3c0'],['rocks','Dwarf planets and asteroids','#a89f8f'],['stars','Stars','#dfe7ff']],
 sun:[['orbits','Orbits','#8fb7c9'],['craft','Spacecraft','#8fe3c0'],['rocks','Asteroids','#a89f8f'],['stars','Stars','#dfe7ff']],
 moon:[['orbits','Moon\'s path','#c9c7c2'],['craft','Spacecraft','#8fe3c0'],['stars','Stars','#dfe7ff']],
 orbit:[...Sats.GROUPS.map(g=>[g[0],g[1],g[2]]),['stars','Stars','#dfe7ff'],['night','Night side','#33505a']],
 world:[['quakes','Earthquakes','#ff7a4d'],['events','Storms and fires','#ffd166'],['stations','Space stations','#ffb45e'],['planes','Planes','#ffb27a'],['night','Night side','#33505a'],...PLACES],
 country:[['planes','Planes','#ffb27a'],['alerts','Weather alerts','#d9381e'],['quakes','Earthquakes','#ff7a4d'],['stations','Space stations','#ffb45e'],...PLACES],
 sky:[['planes','Planes','#d1601a'],['radar','Rain radar','#4aa3df'],['alerts','Weather alerts','#d9381e'],['quakes','Earthquakes','#ff7a4d'],...PLACES],
 city:[['hoods','Neighbourhoods','#2f7d6b',1],['ttc','TTC vehicles','#c8102e',1],['bikes','Bike share','#2e8b57'],['calls','Police calls','#2456a6',1],['planes','Planes','#d1601a'],['radar','Rain radar','#4aa3df'],...PLACES],
 street:[['wiki','Landmarks','#7a4b9a'],['ttc','TTC vehicles','#c8102e',1],['bikes','Bike share','#2e8b57',1],['calls','Police calls','#2456a6',1],['planes','Planes','#d1601a']]
};
const inToronto=()=>{const c=map.getCenter();return c.lat>43.45&&c.lat<43.98&&c.lng>-79.8&&c.lng<-78.95};
let C={},Slist=[],Places=[],wdiIndex=[],Local=null,US=null;

/* ---- country data on the map ---- */
const RAMP=['#38594f','#4f8069','#7fa974','#bccb7c','#f4e5a0'];
const kind=t=>/US\$|\(DOD/.test(t)?'$':/%/.test(t)?'%':'';
const fmt=(v,t)=>v==null?'no data':kind(t)==='$'?(v<0?'-$':'$')+big(Math.abs(v)):kind(t)==='%'?v.toFixed(Math.abs(v)>=100?0:1)+'%':big(v);
const title=c=>wdiIndex.find(x=>x[0]===c)?.[1]||c;
const quant=a=>{a=a.filter(Number.isFinite).sort((x,y)=>x-y);return[.2,.4,.6,.8].map(q=>a[Math.floor(q*a.length)])};
const bin=(v,q)=>v==null?-1:q.filter(x=>v>=x).length;
async function paintWorld(){
 const d=await Feeds.wdi(S.metric);
 if(!d.cuts){const n=d.years.map((y,i)=>Object.values(d.v).filter(r=>r[i]!=null).length),m=Math.max(...n)*.6;let i=n.length-1;while(i>0&&n[i]<m)i--;d.cuts=quant(Object.values(d.v).map(r=>r[i]).filter(v=>v!=null));d.base=d.years[i]}
 const seen=d.seen||=d.years.map((y,i)=>Object.values(d.v).filter(r=>r[i]!=null).length);
 if(S.year==null||S.year>d.years.at(-1)||S.year<d.years[0]){let i=d.years.length-1;while(i>0&&seen[i]<seen.reduce((a,b)=>Math.max(a,b),0)*.6)i--;S.year=d.years[i]}
 const i=d.years.indexOf(S.year),m=['match',['get','iso']];
 for(const c in d.v){const v=d.v[c][i];if(v!=null&&v!==undefined)m.push(c,RAMP[bin(v,d.cuts)])}
 map.setPaintProperty('choro','fill-color',m.length>2?[...m,'#26302f']:'#26302f');
 Feeds.log.wdi={ok:true,saved:1};return d;
}

/* ---- provinces ---- */
const PROV={'Newfoundland and Labrador':[2,3],'Prince Edward Island':[3,5],'Nova Scotia':[4,7],'New Brunswick':[5,9],'Quebec':[6,11],'Ontario':[7,14],'Manitoba':[8,18],'Saskatchewan':[9,20],'Alberta':[10,23],'British Columbia':[11,26]};
const PM={jobless:['Unemployment rate','%'],gdp:['Output per person','$'],cpi:['Price rise over a year','%'],grow:['Population growth over a year','%']};
let provData=null;
async function provinces(){
 if(provData)return provData;
 const names=[['Canada',[1,2]],...Object.entries(PROV)],req=[];
 for(const [,[a,c]] of names)req.push([14100287,[a,7,1,1,1,1],25],[36100222,[a,2,38],2],[17100009,[a],14],[18100004,[c,2],25]);
 const r=await Feeds.statcan(req),out={};
 names.forEach(([n],i)=>{const [u,g,p,c]=r.slice(i*4,i*4+4),L=a=>a.at(-1);
  const gd=L(g),pop=gd&&p.find(x=>x[0]===gd[0].slice(0,4)+'-07-01');const yo=(a,k)=>a.length>k?(L(a)[1]/a.at(-1-k)[1]-1)*100:null;
  out[n]={jobless:L(u)?.[1],jd:L(u)?.[0],js:u.map(x=>x[1]),gdp:gd&&pop?gd[1]/pop[1]:null,gd:gd?.[0].slice(0,4),cpi:yo(c,12),cd:L(c)?.[0],pop:L(p)?.[1],pd:L(p)?.[0],grow:yo(p,4),ps:p.map(x=>x[1])}});
 return provData=out;
}
S.pm='jobless';S.ind='513110';let ready2;const statesReady=new Promise(r=>ready2=r);
const LIGHT=['#eef0d8','#cfdfb4','#93c19b','#4b9180','#1d5a50'];
const usShare=(row,code)=>{let t=0;for(const k in row)t+=row[k][0]||0;return row[code]?.[0]!=null&&t?row[code][0]/t:null};
async function paintStates(){
 await statesReady;
 const ctry=S.home,m=['match',['get','name']];let used=false;
 if(ctry&&(S.rm||!PAINTED[ctry])){if(await Region.start())return}
 if(ctry==='Canada'){
  const d=await provinces().catch(()=>null);if(!d)return clear();
  const rows=Object.keys(PROV).map(n=>[n,d[n][S.pm]]).filter(r=>r[1]!=null),q=quant([...new Set(rows.map(r=>r[1]))]);S.provCuts=q;
  for(const [n,v] of rows)m.push(n,LIGHT[bin(v,q)]);used=rows.length;
 }else if(ctry==='United States of America'){
  US||=await Feeds.data('us/states.json');Feeds.log.qcew={ok:true,saved:1};
  const rows=Object.entries(US.states).map(([n,r])=>[n,usShare(r,S.ind)]).filter(r=>r[1]!=null),q=quant(rows.map(r=>r[1]));S.usCuts=q;S.usRows=rows;
  for(const [n,v] of rows)m.push(n,LIGHT[bin(v,q)]);used=rows.length;
 }
 if(!used)return clear();
 map.setFilter('state-fill',['==',['get','country'],ctry]);
 map.setPaintProperty('state-fill','fill-color',[...m,'#d9d8ce']);
 map.setPaintProperty('state-fill','fill-opacity',['interpolate',['linear'],['zoom'],3.1,0,3.6,.95,...(S.home==='United States of America'?[5.6,.95,6.6,0]:[6.2,.9,7.4,0])]);
 function clear(){map.setFilter('state-fill',null);map.setPaintProperty('state-fill','fill-opacity',0)}
}
const slug=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
let localFor='';
async function loadLocal(){
 const s=S.homeState;if(!s||localFor===s.name)return;
 Local||=await Feeds.data('local/index.json');const e=Local[s.country]?.[s.name];localFor=s.name;
 if(!e){map.getSource('local').setData({type:'FeatureCollection',features:[]});return}
 map.getSource('local').setData(await Feeds.data('local/'+e[0]+'.json'));await paintLocal();refresh();
}
async function paintLocal(){
 const s=S.homeState;if(!s||s.country!=='United States of America'||!S.ind){map.setPaintProperty('local-fill','fill-opacity',0);S.coRows=null;return}
 US||=await Feeds.data('us/states.json');Feeds.log.qcew={ok:true,saved:1};const d=await Feeds.data('us/'+slug(s.name)+'.json').catch(()=>null);if(!d)return;
 const rows=Object.entries(d).map(([n,r])=>[n,usShare(r,S.ind),r[S.ind]?.[0]]).filter(r=>r[1]!=null);S.coRows=rows;
 const q=quant(rows.map(r=>r[1])),m=['match',['get','name']];for(const [n,v] of rows)m.push(n,LIGHT[bin(v,q)]);
 map.setPaintProperty('local-fill','fill-color',rows.length?[...m,'#e6e4da']:'#e6e4da');
 map.setPaintProperty('local-fill','fill-opacity',['interpolate',['linear'],['zoom'],5.6,0,6.6,.85,9,.6,10,0]);
}

/* ---- Toronto ---- */
const CR={AUTOTHEFT:'Auto theft',BREAKENTER:'Break and enter',THEFTFROMMV:'Theft from vehicles',BIKETHEFT:'Bike theft',ROBBERY:'Robbery',ASSAULT:'Assault',SHOOTING:'Shootings',HOMICIDE:'Homicide'};
let Hoods=null;
async function hoods(){
 if(!Hoods){Hoods=await Feeds.hoods();map.getSource('hoods').setData(new URL('data/toronto.json',location.href).href)}
 const k=S.crime+'_RATE_',q=quant([...new Set(Hoods.features.flatMap(f=>[2019,2021,2023,2025].map(y=>f.properties[k+y])).filter(v=>v>0))]);S.hoodCuts=q;
 map.setPaintProperty('hood-fill','fill-color',['step',['coalesce',['get',k+S.crimeYear],0],LIGHT[0],...q.flatMap((v,i)=>[Math.max(v,1e-6*(i+1)),LIGHT[i+1]])].filter((v,i,a)=>true));
 if(S.am&&window.Atlas?.ix)map.setPaintProperty('hood-fill','fill-color',Atlas.colour());
 const show=ON.hoods&&S.b.id==='city';
 map.setPaintProperty('hood-fill','fill-opacity',show?['interpolate',['linear'],['zoom'],8.5,0,9.6,window.Atlas?.busy()?.42:.82,13,window.Atlas?.busy()?.3:.6,14.5,0]:0);
 map.setPaintProperty('hood-line','line-opacity',show?.6:0);
 return Hoods;
}
const cityTotal=y=>Hoods.features.reduce((a,f)=>a+(f.properties[S.crime+'_'+y]||0),0);

/* ---- drawing what moves ---- */
map.on('style.load',()=>{
 map.setProjection({type:'globe'});
 map.setSky({'sky-color':'#0c2326','horizon-color':'#9cc6c9','atmosphere-blend':['interpolate',['linear'],['zoom'],0,1,4,.8,7,0]});
 map.addLayer({id:'eye',type:'custom',renderingMode:'3d',render:(gl,a)=>Sky.matrix(a,map.transform)});
});
function ahead(o,ms,kmh){const d=kmh*Math.max(0,ms)/36e5/R,t=o.trk*D2R,a=o.lat*D2R;return[o.lon+d*Math.sin(t)/Math.cos(a)/D2R,o.lat+d*Math.cos(t)/D2R]}
function plane(p,ang,s,c){const g=Sky.g;g.save();g.translate(p[0],p[1]);g.rotate(ang);g.scale(s,s);g.beginPath();g.moveTo(0,-9);g.lineTo(1.6,-3);g.lineTo(9,2);g.lineTo(9,4);g.lineTo(1.5,2);g.lineTo(1,6.5);g.lineTo(3.5,8.5);g.lineTo(3.5,9.6);g.lineTo(0,8.8);g.lineTo(-3.5,9.6);g.lineTo(-3.5,8.5);g.lineTo(-1,6.5);g.lineTo(-1.5,2);g.lineTo(-9,4);g.lineTo(-9,2);g.lineTo(-1.6,-3);g.closePath();g.lineWidth=2/s;g.strokeStyle='#fffaf0';g.stroke();g.fillStyle=c;g.fill();g.restore()}
const DAYINK={c:'#17302a',halo:'#f6f3e9dd'};
/* Redraw only as often as something on screen would move about half a pixel. From orbit at normal speed
   that is once a second; beside a plane it is every frame. */
/* The map can miss a resize while its panel is hidden, and then the Earth slides out from under everything else. */
function fit(){const c=map.getCanvas(),e=map.getContainer();if(Math.abs(c.clientWidth-e.clientWidth)>1||Math.abs(c.clientHeight-e.clientHeight)>1){map.resize();if(!Space.on)map.jumpTo({padding:pad()})}Sky.fit()}
let last=0,dirty=1;
const redraw=()=>{dirty=1};
function pace(){
 if(Space.on)return Space.flying||Clock.rate>1||Clock.rate<0?16:1000;
 const b=S.b.id,px=(S.km||1e4)/camPx(),has=k=>ON[k]&&LAYERS[b].some(l=>l[0]===k);let v=0; // v: fastest thing in view, km per second
 if(b==='orbit'||has('stations'))v=8*Math.abs(Clock.rate);
 if(has('planes')&&Reel.on&&Reel.play)v=Math.max(v,.25*Reel.speed());
 if(has('ttc')&&LIVE.ttc.length)v=Math.max(v,.014);
 return v?Math.min(1000,Math.max(16,px*500/v)):1000;
}
function frame(t){
 requestAnimationFrame(frame);
 if(document.hidden)return;fit();const gap=pace();if(t-last<gap&&!map.isMoving()&&!dirty)return;last=t;dirty=0;Hud.tick();
 const g=Sky.g,now=Date.now(),b=S.b.id,km=S.km||1e4,past=Time.on&&Time.can(),has=k=>!past&&ON[k]&&LAYERS[b].some(l=>l[0]===k),day=document.body.classList.contains('day'),z=map.getZoom();
 Sky.begin();
 if(Space.on){Orbit.step(t);Space.draw();return}
 const ctr=map.getCenter(),reach=Math.max(1.5,km*1.5/111),cl=Math.cos(ctr.lat*D2R),far=(x,y)=>Math.abs(y-ctr.lat)>reach||Math.abs(x-ctr.lng)*cl>reach*1.4;
 if(ON.night&&z<4.4&&(b==='orbit'||b==='world')){const s=Sun(Clock.now()),q=s.lat*D2R,l=s.lon*D2R;Sky.dark([Math.sin(l)*Math.cos(q),Math.sin(q),Math.cos(l)*Math.cos(q)],Math.min(1,(4.4-z)/1.4)*(z<1.6?1:.55))}
 Spots.on.clear();if(!past)for(const l of LAYERS[b])if(l[0][1]===':'&&ON[l[0]]&&!(b==='city'&&inToronto()))Spots.on.add(l[0].slice(2));if(Spots.on.size)Spots.draw(g,km);
 if(Time.on&&(b==='world'||b==='orbit')){for(const c of Clist){if(c.area<60)break;const p=Sky.at(...c.at);if(Sky.on(p))Sky.text(c.name.replace("People's Republic of ",'').replace('United States of America','United States'),p[0],p[1],{s:12.5,w:600})}return}
 if(has('quakes'))for(const q of LIVE.quakes){const p=Sky.at(...q.at);if(!Sky.on(p))continue;const r=Math.max(2.5,1.7**(q.m-2)*1.5);g.beginPath();g.arc(p[0],p[1],r,0,7);g.fillStyle='#ff7a4d66';g.fill();g.lineWidth=1.3;g.strokeStyle='#ff7a4d';g.stroke();Sky.spot(p,r,{kind:'quake',q})}
 if(has('events'))for(const e of LIVE.events){const p=Sky.at(...e.at);if(!Sky.on(p))continue;const storm=e.cat==='severeStorms';
  if(storm&&e.path.length>1){g.strokeStyle='#ffd166';g.lineWidth=1.4;g.beginPath();let pen=0;for(const c of e.path){const s=Sky.at(...c);if(!s){pen=0;continue}pen?g.lineTo(...s):g.moveTo(...s);pen=1}g.stroke()}
  g.fillStyle=storm?'#ffd166':e.cat==='volcanoes'?'#ff5c5c':'#ffa040';g.beginPath();if(e.cat==='volcanoes'){g.moveTo(p[0],p[1]-6);g.lineTo(p[0]+5,p[1]+4);g.lineTo(p[0]-5,p[1]+4)}else g.arc(p[0],p[1],storm?5:2.4,0,7);g.fill();if(storm)Sky.text(e.title,p[0]+9,p[1],{left:1,s:12,c:'#ffe7a8'});Sky.spot(p,5,{kind:'event',e})}
 if(b==='orbit'){Orbit.step(t);if(z<1.5)Space.backdrop()}
 if(b==='orbit')Sats.draw(ON,S.pick?.kind==='sat'?S.pick.s:null);else if(has('stations'))Sats.draw({stations:1},S.pick?.kind==='sat'?S.pick.s:null);
 if(has('bikes'))for(const s of LIVE.bikes){const p=Sky.at(s.lon,s.lat);if(!Sky.on(p))continue;const r=z>13?6:3;g.beginPath();g.arc(p[0],p[1],r,0,7);g.fillStyle=s.n?'#2e8b57':'#f6f3e9';g.fill();g.lineWidth=1.2;g.strokeStyle='#1c5c39';g.stroke();Sky.spot(p,r,{kind:'bike',s})}
 if(has('calls'))for(const s of LIVE.calls){const p=Sky.at(s.lon,s.lat);if(!Sky.on(p))continue;g.fillStyle='#2456a6';g.strokeStyle='#fff';g.lineWidth=1.5;g.beginPath();g.rect(p[0]-5,p[1]-5,10,10);g.fill();g.stroke();Sky.spot(p,7,{kind:'call',s})}
 if(has('ttc'))for(const v of LIVE.ttc){const q=ahead(v,Math.min(25000,now-v.at),v.kmh),p=Sky.at(...q);if(!Sky.on(p))continue;const car=/^[35]\d\d$/.test(v.route),r=z>13?8:z>11?3.6:2.4;
  g.fillStyle=car?'#c8102e':'#6b1f2b';g.beginPath();g.arc(p[0],p[1],r,0,7);g.fill();if(z>13){g.lineWidth=1.5;g.strokeStyle='#fff';g.stroke();g.fillStyle='#fff';g.font='600 9px Schib,sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(v.route,p[0],p[1]+.5)}Sky.spot(p,r+1,{kind:'ttc',v})}
 if(has('wiki'))LIVE.wiki.forEach((w,i)=>{const p=Sky.at(w.lon,w.lat);if(!Sky.on(p))return;g.fillStyle='#7a4b9a';g.beginPath();g.arc(p[0],p[1],4.5,0,7);g.fill();g.strokeStyle='#fff';g.lineWidth=1.5;g.stroke();if(i<18)Sky.text(w.title,p[0],p[1]-13,{...DAYINK,s:12.5,w:600});Sky.spot(p,6,{kind:'wiki',w})});
 if(has('planes')&&Reel.on&&km>650){Reel.step(t);Reel.swarm(g,km)}
 else if(has('planes')&&Reel.on){Reel.step(t);const sel=S.pick?.kind==='plane'&&S.pick.a.id;
  for(const a of Reel.now()){const h=a.alt*.0003048,p=Sky.at(a.lon,a.lat,h);if(!Sky.on(p))continue;const f=Sky.at(...a.next,h),me=sel===a.id;
   g.strokeStyle=me?'#d1601a':'#d1601a66';g.lineWidth=me?2.2:1.3;g.beginPath();let pen=0;for(const q of Reel.trail(a.tr,me?1e9:300)){const s=Sky.at(q[0],q[1],q[2]*.0003048);if(!s){pen=0;continue}pen?g.lineTo(...s):g.moveTo(...s);pen=1}g.stroke();
   if(km<70&&h<km*.96){const s=Sky.at(a.lon,a.lat);if(s){g.strokeStyle='#d1601a55';g.lineWidth=1;g.beginPath();g.moveTo(...p);g.lineTo(...s);g.stroke()}}
   plane(p,f?Math.atan2(f[1]-p[1],f[0]-p[0])+Math.PI/2:0,km>300?.75:km>70?.95:1.25,me?'#7a2b00':'#d1601a');
   if(a.flight&&(km<350||me))Sky.text(a.flight,p[0]+12,p[1],{...DAYINK,left:1,s:12});Sky.spot(p,9,{kind:'plane',a})}}
 // names, biggest first, never overlapping
 if(b==='world'||b==='country'){const lim=b==='world'?(km>14000?90:25):.6;for(const c of Clist){if(c.area<lim)break;if(b==='country'&&(z>4.8||c.name===S.home&&z>3.5&&PAINTED[c.name]))continue;const p=Sky.at(...c.at);if(Sky.on(p))Sky.text(c.name.replace("People's Republic of ",'').replace('United States of America','United States'),p[0],p[1],{s:13,w:600})}}
 if(z>3.5&&z<7.5)for(const s of Slist){if(s.country!==S.home&&z<5||s.area<(z<5?9:1.2)||far(s.at[0],s.at[1]))continue;const p=Sky.at(...s.at);if(Sky.on(p))Sky.text(s.name,p[0],p[1],{...DAYINK,s:12.5})}
 if(z>5.2&&z<12.5){const max=z<6.2?3:z<7.3?5:z<8.6?6.7:9;let n=0;for(const c of Places){if(c[3]>max||n>60)break;if(far(c[0],c[1]))continue;const p=Sky.at(c[0],c[1]);if(!Sky.on(p))continue;const ok=Sky.text(c[2],p[0]+7,p[1],{...DAYINK,left:1,s:c[3]<4?15:13,w:c[3]<4?700:500});if(ok){n++;g.fillStyle='#17302a';g.beginPath();g.arc(p[0],p[1],2.6,0,7);g.fill();Sky.spot(p,5,{kind:'town',c})}}}
}
let Clist=[];const PAINTED={'Canada':1,'United States of America':1};

/* ---- night side ---- */
/* Where the Sun is straight overhead, from the Astronomical Almanac's short formula (good to about 0.01 degrees). */
function Sun(ms){
 const n=(ms-Date.UTC(2000,0,1,12))/864e5,L=(280.46+.9856474*n)%360,G=(357.528+.9856003*n)*D2R,lam=(L+1.915*Math.sin(G)+.02*Math.sin(2*G))*D2R,ep=(23.439-4e-7*n)*D2R;
 const dec=Math.asin(Math.sin(ep)*Math.sin(lam)),ra=Math.atan2(Math.cos(ep)*Math.sin(lam),Math.cos(lam)),lon=((ra/D2R-(280.46062+360.98564737*n))%360+540)%360-180;
 return{lat:dec/D2R,lon};
}
/* ---- time in orbit: push the clock and the Earth turns under a fixed Sun ---- */
const Orbit=(()=>{
 const box=$('#clock'),[pp,nowB]=box.querySelectorAll('button'),rg=box.querySelector('input'),out=box.querySelector('output'),sp=box.querySelector('select');
 const X={spin:true};let seen=Clock.now(),drew=0,said=0,rate=1,held=0;
 const lab=()=>{const t=Clock.now(),h=(t-Date.now())/36e5;pp.textContent=Clock.rate?'Pause':'Play';nowB.hidden=Clock.live();rg.value=h*60;const far=Math.abs(h)>4000;out.replaceChildren(new Date(t).toLocaleTimeString('en-CA',{hour:'numeric',minute:'2-digit'}),el('small',{},Clock.live()?'Right now, your time':new Date(t).toLocaleDateString('en-CA',far?{year:'numeric',month:'short',day:'numeric'}:{weekday:'short',month:'short',day:'numeric'})+', your time'))};
 pp.onclick=()=>{redraw();Clock.rate?Clock.set(Clock.now(),0):Clock.set(Clock.now(),+sp.value);lab()};
 nowB.onclick=()=>{redraw();sp.value='1';Clock.reset();lab()};
 sp.onchange=()=>{redraw();const from=Clock.live();Clock.set(Clock.now(),+sp.value);lab();
  // start where day meets night, or you could be left watching the dark side
  if(from&&+sp.value>1&&X.spin&&!Space.on){const s=Sun(Clock.now()).lon,c=map.getCenter(),w=v=>((v%360)+540)%360-180,off=w(c.lng-s);map.easeTo({center:[c.lng+w((off<0?-62:62)-off),18],duration:calm?0:1400,essential:true})}};
 rg.oninput=()=>{redraw();Clock.set(Date.now()+rg.value*6e4,Clock.live()?0:Clock.rate);lab()};
 const DAY=1440,MODE={orbit:[DAY,[[1,'1×'],[60,'60×'],[600,'600×'],[3600,'3,600×']]],moon:[60*DAY,[[1,'1×'],[3600,'1 hour/s'],[86400,'1 day/s']]],sun:[370*DAY,[[1,'1×'],[86400,'1 day/s'],[604800,'1 week/s'],[2629800,'1 month/s']]],outer:[60*365*DAY,[[1,'1×'],[2629800,'1 month/s'],[31557600,'1 year/s'],[157788000,'5 years/s']]]};let mode='';
 X.show=b=>{const m=MODE[b];if((m?b:'')===mode)return;mode=m?b:'';box.hidden=!m;if(!m){if(b!=='stars')Clock.reset();return}
  rg.min=-m[0];rg.max=m[0];sp.replaceChildren(...m[1].map(([v,t])=>el('option',{value:v},t)));if(Math.abs(Clock.now()-Date.now())>m[0]*6e4)Clock.reset();
  if(!m[1].some(x=>x[0]===Clock.rate)&&Clock.rate)Clock.set(Clock.now(),Clock.live()?1:m[1][1][0]);sp.value=String(Clock.rate||1);lab()};
 X.step=t=>{
  const n=Clock.now();const cap=(MODE[mode]?.[0]||DAY)*6e4;if(n>Date.now()+cap){Clock.set(Date.now()+cap,0);lab()}
  const d=n-seen;seen=n;
  if(X.spin&&!Space.on&&d&&Math.abs(d)>1&&!Clock.live()&&!map.isMoving()){S.auto=1;const c=map.getCenter();map.setCenter([c.lng-d/864e5*360.9856,c.lat]);S.auto=0}
  if(t-said>300){said=t;lab();if(!Clock.live()&&Clock.rate&&!S.pick&&t-held>1500){held=t;refresh()}}
 };
 return X;
})();
/* ---- live refresh for the band you're in ---- */
const timers={};
const every=(k,ms,fn)=>{if(timers[k])return;const run=()=>{if(!document.hidden)fn()};run();timers[k]=setInterval(run,ms)};
const stop=k=>{clearInterval(timers[k]);delete timers[k]};
/* ---- recorded flights, replayed ---- */
const Reel=(()=>{
 const box=$('#reel'),btn=box.querySelector('button'),rg=box.querySelector('input'),clock=box.querySelector('output'),sp=box.querySelector('select');
 const X={on:false,area:null,t:0,play:!calm,areas:[],speed:()=>+sp.value};let last=0,said=0;
 const time=(s,o={hour:'numeric',minute:'2-digit'})=>new Date((X.area.start+s)*1000).toLocaleTimeString('en-CA',{timeZone:X.area.tz,...o});
 const day=()=>new Date(X.area.start*1000).toLocaleDateString('en-CA',{timeZone:X.area.tz,weekday:'short',month:'short',day:'numeric'});
 const len=()=>X.area.end-X.area.start;
 const zone=()=>X.area.key==='world'?'your time':X.area.name+' time';
 const show=()=>{btn.textContent=X.play?'Pause':'Play';rg.value=X.t;clock.replaceChildren(time(X.t),el('small',{},`Flights recorded ${day()}, ${zone()}`))};
 /* The world recording: each aircraft was seen every few minutes. Between sightings the path leaves and arrives on the headings it reported. */
 let W=null;const near=new Map();
 const world=()=>W||=(async()=>{const u='https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/world',[m,b]=await Promise.all([fetch(u+'.json').then(r=>{if(!r.ok)throw 0;return r.json()}),Pack.open(u+'.bin')]),nA=Pack.word(b,0,4),nP=Pack.word(b,4,4),L=Array.from({length:9},(_,i)=>Pack.word(b,8+4*i,4));let p=44;const col=(n,d,k)=>{const i=X.ci=(X.ci??-1)+1,go=Pack.reader(b,p);p+=L[i];const o=new Float32Array(n);let a=0;for(let j=0;j<n;j++){const v=go();a=d?a+v:v;o[j]=a*k}return o},text=()=>{const i=X.ci=X.ci+1,s=new TextDecoder().decode(b.subarray(p,p+L[i]));p+=L[i];return s.split('\n')};
  const cnt=col(nA,0,1),T=col(nP,1,1),LA=col(nP,1,.002),LO=col(nP,1,.002),AL=col(nP,1,100),TR=col(nP,0,3),GS=col(nP,0,5),F=text(),K=text(),off=new Uint32Array(nA+1);for(let i=0;i<nA;i++)off[i+1]=off[i]+cnt[i];Feeds.log.skyfi={ok:true,at:m.end*1000};return{m,n:nA,T,LA,LO,AL,TR,GS,F,K,off,x:new Float32Array(nA),y:new Float32Array(nA),ux:new Float32Array(nA),uy:new Float32Array(nA),uz:new Float32Array(nA),at:-1e9}})().catch(e=>{W=null;Feeds.log.skyfi={ok:false,at:Date.now()};throw e});
 const EXT=260;let w=null;
 /* where aircraft i is at second t: [lon, lat, feet] or null */
 function spot(i,t){const a=w.off[i],b=w.off[i+1]-1;let k=a;while(k<b&&w.T[k+1]<=t)k++;const go=(k,s)=>{const d=w.GS[k]*.000514444*s/111.2,h=w.TR[k]*D2R;return[w.LO[k]+d*Math.sin(h)/Math.max(.05,Math.cos(w.LA[k]*D2R)),w.LA[k]+d*Math.cos(h),w.AL[k]]};
  if(t<w.T[a])return w.T[a]-t<EXT?go(a,t-w.T[a]):null;if(k===b)return t-w.T[b]<EXT?go(b,t-w.T[b]):null;const D=w.T[k+1]-w.T[k];
  if(D>1500)return t-w.T[k]<EXT?go(k,t-w.T[k]):w.T[k+1]-t<EXT?go(k+1,t-w.T[k+1]):null;
  const f=(t-w.T[k])/D,c=Math.max(.05,Math.cos(w.LA[k]*D2R)),v=q=>{const z=w.GS[q]*.000514444/111.2*D,h=w.TR[q]*D2R;return[z*Math.sin(h)/c,z*Math.cos(h)]},v0=v(k),v1=v(k+1),h1=2*f*f*f-3*f*f+1,h2=f*f*f-2*f*f+f,h3=-2*f*f*f+3*f*f,h4=f*f*f-f*f;let dx=w.LO[k+1]-w.LO[k];if(Math.abs(dx)>180)return null;
  return[w.LO[k]*h1+v0[0]*h2+w.LO[k+1]*h3+v1[0]*h4,w.LA[k]*h1+v0[1]*h2+w.LA[k+1]*h3+v1[1]*h4,w.AL[k]+(w.AL[k+1]-w.AL[k])*f]}
 const track=i=>{let k=near.get(i);if(k)return k;k={id:'w'+i,flight:w.F[i],type:w.K[i],T:[],LA:[],LO:[],AL:[]};const a=Math.max(0,w.T[w.off[i]]-EXT+5),b=Math.min(X.area.end-X.area.start,w.T[w.off[i+1]-1]+EXT-5);for(let t=a;t<=b;t+=40){const p=spot(i,t);if(p){k.T.push(t);k.LO.push(p[0]);k.LA.push(p[1]);k.AL.push(p[2])}}if(near.size>3000)near.clear();near.set(i,k);return k};
 const place=()=>{if(Math.abs(X.t-w.at)<((S.km||0)>650?14:4))return;w.at=X.t;for(let i=0;i<w.n;i++){const p=spot(i,X.t);if(p){w.x[i]=p[0];w.y[i]=p[1];const a=p[1]*D2R,l=p[0]*D2R,c=Math.cos(a)*1.0016;w.ux[i]=Math.sin(l)*c;w.uy[i]=Math.sin(a)*1.0016;w.uz[i]=Math.cos(l)*c}else w.x[i]=NaN}};
 X.swarm=(g,km)=>{if(X.area?.key!=='world')return;place();g.fillStyle=km>6000?'#ffc48a':'#ffb27a';const r=km>6000?1.5:km>2500?2:2.6;X.up=0;for(let i=0;i<w.n;i++){if(w.x[i]!==w.x[i])continue;const p=Sky.globe?Sky.unit(w.ux[i],w.uy[i],w.uz[i]):Sky.at(w.x[i],w.y[i],10);if(!p||!Sky.on(p))continue;X.up++;g.fillRect(p[0]-r/2,p[1]-r/2,r,r)}};
 let boxed1=0;const inView=()=>{const now=performance.now();if(now-boxed1<900)return;boxed1=now;place();const c=map.getCenter(),r=Math.max(.7,(S.km||200)*1.25/111),rx=r*1.5/Math.max(.1,Math.cos(c.lat*D2R)),o=[];for(let i=0;i<w.n;i++)if(Math.abs(w.y[i]-c.lat)<r&&Math.abs(w.x[i]-c.lng)<rx)o.push(track(i));X.area.tracks=o};
 btn.onclick=()=>{X.play=!X.play;show()};rg.oninput=()=>{X.t=+rg.value;show();redraw();refresh()};
 X.load=async()=>{
  X.areas=await Feeds.planeAreas().catch(()=>[]);const c=map.getCenter(),near1=X.areas.map(a=>[Math.hypot((a.lon-c.lng)*Math.cos(c.lat*D2R),a.lat-c.lat)*111,a]).sort((p,q)=>p[0]-q[0])[0];
  if((S.km||1e4)>650||!near1||near1[0]>330){try{w=await world()}catch{if((S.km||0)>650||!near1||near1[0]>650){X.on=false;X.area=null;box.hidden=true;refresh();return}}
   if(w&&((S.km||1e4)>650||!near1||near1[0]>330)){if(X.area?.key!=='world'){X.area={key:'world',name:'your',tz:Intl.DateTimeFormat().resolvedOptions().timeZone,start:w.m.start,end:w.m.end,tracks:[]};X.t=Math.min(X.t||240,w.m.end-w.m.start);rg.max=len();LIVE.planes=[];boxed1=0}X.on=true;box.hidden=Time.on||['world','orbit'].includes(S.b.id);show();refresh();return}}
  if(X.area?.key!==near1[1].key||X.area.start!==near1[1].start){const r=await Feeds.planeReel(near1[1]).catch(()=>null);if(!r){X.on=false;box.hidden=true;refresh();return}X.area=r;X.t=0;rg.max=len();LIVE.planes=[]}
  X.on=true;box.hidden=false;show();refresh();
 };
 X.off=()=>{X.on=false;box.hidden=true};
 X.step=t=>{const d=Math.min(1200,t-last);last=t;if(!X.play||document.hidden)return;X.t+=d/1000*+sp.value;if(X.t>=len())X.t=0;if(t-said>250){said=t;show();if(['sky'].includes(S.b.id)&&!S.pick||S.pick?.kind==='plane'){if(t-(X.r||0)>2500){X.r=t;refresh()}}}};
 const find=(T,t)=>{let a=0,b=T.length-1;if(t<T[0]||t>T[b])return-1;while(b-a>1){const m=a+b>>1;T[m]<=t?a=m:b=m}return a};
 X.where=(k,t)=>{const i=find(k.T,t);if(i<0||k.T[i+1]-k.T[i]>400)return null;const f=(t-k.T[i])/(k.T[i+1]-k.T[i]),mix=A=>A[i]+(A[i+1]-A[i])*f,lat=mix(k.LA),lon=mix(k.LO),dt=k.T[i+1]-k.T[i],dx=(k.LO[i+1]-k.LO[i])*Math.cos(lat*D2R),dy=k.LA[i+1]-k.LA[i];
  return{tr:k,id:k.id,flight:k.flight,type:k.type,lat,lon,alt:mix(k.AL),kmh:Math.hypot(dx,dy)*111.2/dt*3600,trk:(Math.atan2(dx,dy)/D2R+360)%360,next:[lon+(k.LO[i+1]-k.LO[i]),lat+dy]}};
 X.now=()=>LIVE.planes=(X.area.key==='world'&&inView(),X.area.tracks).map(k=>X.where(k,X.t)).filter(Boolean);
 X.trail=(k,s)=>{const r=[];for(let i=0;i<k.T.length&&k.T[i]<=X.t;i++)if(k.T[i]>=X.t-s)r.push([k.LO[i],k.LA[i],k.AL[i]]);const w=X.where(k,X.t);if(w)r.push([w.lon,w.lat,w.alt]);return r};
 X.time=time;X.day=day;X.span=()=>`${day()}, ${time(0)} to ${time(len())}, ${zone()}`;return X;
})();
window.Reel=Reel;
async function getBikes(){const c=map.getCenter();const v=await(inToronto()?Feeds.bikes():Feeds.cityBikes(c.lat,c.lng)).catch(()=>[]);LIVE.bikes=v||[];S.bikeAt=[c.lng,c.lat];refresh()}
async function feeds(){
 if(Space.on||S.b.id==='orbit')Space.load();
 if(Space.on){Reel.off();for(const k of ['ttc','bikes','calls'])stop(k);Orbit.show(S.b.id);if(S.b.id==='sun'||S.b.id==='outer')Space.loadRocks();return}

 if(!S.bikeSet&&S.b.id==='city'){const v=inToronto()?0:1;if(ON.bikes!==v){ON.bikes=v;LIVE.bikes=[];bar()}}
 const b=S.b.id,has=k=>ON[k]&&LAYERS[b].some(l=>l[0]===k),TO=inToronto()&&(b==='city'||b==='street');
 for(const [k] of Sats.GROUPS)if(has(k))Sats.load(k).then(refresh);
 if(has('quakes'))Feeds.quakes().then(q=>{LIVE.quakes=q.map(f=>({m:f.properties.mag,place:f.properties.place,t:f.properties.time,url:f.properties.url,km:f.geometry.coordinates[2],at:f.geometry.coordinates.slice(0,2)}));refresh()}).catch(refresh);
 if(has('events'))Feeds.events().then(v=>{LIVE.events=v.map(e=>{const g=e.geometry.filter(x=>x.type==='Point');return g.length&&{title:e.title,cat:e.categories[0].id,kind:e.categories[0].title,at:g.at(-1).coordinates,path:g.map(x=>x.coordinates),t:Date.parse(g.at(-1).date),mag:g.at(-1).magnitudeValue,unit:g.at(-1).magnitudeUnit,url:e.sources?.[0]?.url}}).filter(Boolean);refresh()}).catch(refresh);
 if(has('alerts'))Feeds.alerts().then(f=>{LIVE.alerts=f;map.getSource('alerts').setData({type:'FeatureCollection',features:f});refresh()});
 map.setLayoutProperty('alert-fill','visibility',has('alerts')?'visible':'none');
 if(has('radar')){const r=await Feeds.radar().catch(()=>null);if(r&&!map.getSource('radar')){map.addSource('radar',{type:'raster',tiles:[r.url],tileSize:256,maxzoom:7});map.addLayer({id:'radar',type:'raster',source:'radar',paint:{'raster-opacity':.7}},'wood')}else if(r)map.getSource('radar').setTiles([r.url])}
 if(map.getLayer('radar'))map.setLayoutProperty('radar','visibility',has('radar')?'visible':'none');
 has('planes')?Reel.load():Reel.off();Orbit.show(b);
 TO&&has('ttc')?every('ttc',12000,()=>Feeds.ttc().then(v=>{LIVE.ttc=v;refresh()}).catch(refresh)):stop('ttc');
 has('bikes')&&(b==='city'||b==='street')?every('bikes',6e4,getBikes):stop('bikes');
 TO&&has('calls')?every('calls',12e4,()=>Feeds.calls().then(v=>{LIVE.calls=v;refresh()}).catch(refresh)):stop('calls');
 if(TO&&b==='city'||Hoods)hoods().then(refresh).catch(refresh);
 if(has('wiki')){const c=map.getCenter();Feeds.wikiNear(+c.lat.toFixed(3),+c.lng.toFixed(3),S.km*900).then(w=>{LIVE.wiki=w;refresh()}).catch(refresh)}
}

/* ---- choose any of the world figures ---- */
function chooser(){
 const d=el('details',{class:'files choose',...(S.choose?{open:''}:{})}),box=el('div'),f=el('input',{type:'search',class:'find',placeholder:`Find one of ${nf(wdiIndex.length)} datasets`,'aria-label':'Find a dataset','data-k':'wq',autocomplete:'off'});f.value=S.wq||'';d.ontoggle=()=>{S.choose=d.open;if(d.open)fill()};
 const use=c=>{S.metric=c;S.year=null;S.choose=0;S.force=1;paintWorld().then(()=>{Time.sync();refresh()})},line=x=>row(x[1],'',{sub:`${x[3]} to ${x[4]}, ${x[5]} places`,pressed:x[0]===S.metric,on:()=>use(x[0])});
 const fill=()=>{const v=(S.wq||'').toLowerCase().split(/\s+/).filter(Boolean);if(v.length){const l=wdiIndex.filter(x=>v.every(w=>x[1].toLowerCase().includes(w)));box.replaceChildren(l.length?rows(l.slice(0,60).map(line)):P('Nothing by that name.','note'));return}
  const g={};for(const x of wdiIndex)(g[x[2]]||=[]).push(x);box.replaceChildren(...Object.keys(g).sort((a,b)=>(b==='Newest figures')-(a==='Newest figures')||a.localeCompare(b)).map(k=>{const q=el('details',{class:'files'},el('summary',{},k,el('small',{},g[k].length)));q.ontoggle=()=>{if(q.open&&q.children.length<2)q.append(rows(g[k].map(line)))};return q}))};
 f.oninput=()=>{S.wq=f.value;fill()};d.append(el('summary',{},title(S.metric)),f,box);if(S.choose)fill();return d}
/* ---- the panel ---- */
const body=$('#body'),layersBox=el('div',{id:'layers',role:'group','aria-label':'Layers on the map'});
const spark=(a,c='#7fc7b2')=>{const v=a.filter(x=>x!=null);if(v.length<2)return '';const lo=Math.min(...v),hi=Math.max(...v),pts=a.map((x,i)=>x==null?null:[i/(a.length-1)*72+1,24-(x-lo)/((hi-lo)||1)*21]).filter(Boolean);const e=pts.at(-1);return `<svg viewBox="0 0 76 27" aria-hidden="true"><polyline points="${pts.map(p=>p.map(n=>n.toFixed(1)).join()).join(' ')}" fill="none" stroke="${c}" stroke-width="1.6"/><circle cx="${e[0]}" cy="${e[1]}" r="2.4" fill="${c}"/></svg>`};
/* The left panel picks data, the right one explains it. Every control says what it is by its shape:
   round mark, pick one. Square mark, pick any. Arrow, opens something. No mark, just a figure. */
const ONE='pick one',ANY='pick any',mark=c=>el('i',{class:'mark','aria-hidden':'true',style:c?'--c:'+c:null});
const row=(n,v,o={})=>{const can=o.on&&o.pressed!=null,r=el(o.on?'button':'div',{class:'row'+(can?o.many?' any':' one':o.on?' open':''),...(can?{role:o.many?'checkbox':'radio','aria-checked':String(!!o.pressed),'data-k':'r:'+n}:{}),...(o.on?{on:o.on}:{})});if(can)r.append(mark(o.pressed&&o.ink));if(o.img){const im=el('img',{src:o.img,alt:'',loading:'lazy'});im.onerror=()=>im.remove();r.append(im)};const nm=el('span',{class:'n'},n);if(o.sub)nm.append(el('small',{},o.sub));r.append(nm);if(o.spark)r.insertAdjacentHTML('beforeend',spark(o.spark));const b=el('b',{},v??'');if(o.vsub)b.append(el('small',{},o.vsub));r.append(b);return el('li',{},r)};
const rows=(...l)=>el('ul',{class:'rows'},l.flat().filter(Boolean));
const H=(t,tag)=>el('h3',{},t,tag?el('small',{},tag):null),P=(t,c)=>el('p',{class:c},t);
const U=t=>P(t,'cap'); // a unit, a date or a loading line: the only text that stays on the left
const act=(t,on,c='')=>el('button',{class:'act '+c,on},t);
/* Text goes to the right, under the heading it came with. A heading left with nothing under it goes too. */
function split(out){
 const left=[],right=[];let h=null,said=null;
 for(const n of out){
  if(n instanceof Element&&n.matches('p:empty,div:empty'))continue;
  if(n instanceof Element&&n.matches('h3')){if(left.at(-1)===h&&h)left.pop();h=n;left.push(n);continue}
  if(n instanceof Element&&n.matches('p:not(.cap,.sub),a,details.from')){if(h&&said!==h&&n.matches('p,a')&&!h.children.length&&!/^(Highest|Lowest)/.test(h.textContent)){said=h;right.push(el('h4',{},h.firstChild.textContent))}right.push(n);continue}
  left.push(n)}
 if(h&&left.at(-1)===h)left.pop();return[left,right]}
const link=(t,u)=>el('a',{href:u,target:'_blank',rel:'noopener'},t);
const legend=(cuts,ramp,f)=>el('div',{class:'legend'},ramp.map((c,i)=>el('span',{},el('i',{style:'background:'+c}),i?f(cuts[i-1])+'+':'under '+f(cuts[0]))));
const back=(t,go)=>el('button',{class:'back',on:()=>{if(go)return go();S.pick=null;S.force=1;refresh()}},'‹ '+(t||'Back'));
function sources(ids){
 const ul=el('ul',{class:'src'});
 for(const id of ids){const s=Feeds.src[id],l=Feeds.log[id];ul.append(el('li',{},s[1].startsWith('/')?el('a',{href:s[1]},s[0]):link(s[0],s[1]),el('small',{class:l&&!l.ok?'bad':''},!l?'Not loaded yet':!l.ok?'Not answering right now':l.saved?'Saved copy':'Fetched '+ago(l.at)),el('small',{},s[2])))}
 return el('details',{class:'from'},el('summary',{},'Sources'),ul);
}
let tick=0,drawn='';
function refresh(){clearTimeout(tick);tick=setTimeout(render,120)}
async function render(){
 redraw();
 const my=S.token=(S.token||0)+1,f=S.pick?CARD[S.pick.kind]:VIEW[S.b.id];if(!f)return;
 const k=S.pick?S.pick.kind+(S.pick.name||S.pick.s?.id||S.pick.a?.id||S.pick.p?.HOOD_ID||S.pick.c?.[2]||S.pick.key||S.pick.r?.[0]||''):S.b.id;
 outline();let out;try{out=await f(S.pick||{})}catch(e){console.error(e);out=[U('That data did not load. Try again in a minute.')]}
 if(my!==S.token)return;
 const story=$('#story'),old=document.querySelector('details.from')?.open,foc=document.activeElement?.dataset?.k;
 if(document.activeElement?.matches?.('#body select,#body input[type=range]')&&k===drawn&&!S.force)return;
 S.force=0;const[left,right]=split(out.flat().filter(Boolean)),at=left.findIndex(n=>n.matches?.('h2'));
 S.pick?left.push(layersBox):left.splice(at+1,0,layersBox); // the layers stay in reach either way
 body.replaceChildren(...left);if(wide())story.replaceChildren(...right);else{story.replaceChildren();if(right.length)body.append(el('section',{class:'story'},right))}
 if(old){const d=document.querySelector('details.from');if(d)d.open=true}
 if(foc)body.querySelector(`[data-k="${CSS.escape(foc)}"]`)?.focus({preventScroll:true});
 if(k!==drawn){$('#panel').scrollTop=0;if(wide())$('#desk').scrollTop=0;drawn=k}
}
function outline(){if(S.pick?.kind!=='bldg'&&S.lit){S.lit=0;map.getSource('picked').setData({type:'FeatureCollection',features:[]})}const p=S.pick,c=p?.kind==='country'&&p.name,s=p?.kind==='state'&&p.name+p.country;
 if(c!==S.onC){S.onC=c;for(const l of ['country-on','country-on2']){if(c)map.setFilter(l,['==',['get','name'],c]);map.setLayoutProperty(l,'visibility',c?'visible':'none')}}
 if(s!==S.onS){S.onS=s;if(s)map.setFilter('state-on',['all',['==',['get','name'],p.name],['==',['get','country'],p.country]]);map.setLayoutProperty('state-on','visibility',s?'visible':'none')}
 if(Hoods&&S.hoodOn!==(p?.p?.HOOD_ID||0)){if(S.hoodOn)map.setFeatureState({source:'hoods',id:S.hoodOn},{on:false});S.hoodOn=p?.p?.HOOD_ID||0;if(S.hoodOn)map.setFeatureState({source:'hoods',id:S.hoodOn},{on:true})}}
const down=k=>Feeds.log[k]&&!Feeds.log[k].ok;

function fall(){const s=el('select',{'aria-label':'Fall to another city','data-k':'fall'},el('option',{value:''},'Or fall to another city'),Object.keys(FALL).slice(1).map(n=>el('option',{value:n},n)));s.onchange=()=>{const v=s.value;s.blur();if(v)descend(v)};return el('div',{class:'fall'},el('button',{class:'go',on:()=>descend()},'Fall to Toronto',el('small',{},'One ride down to street level, about 40 seconds')),s)}
function csv(name,head,list){return el('button',{class:'act save',on:()=>{const q=v=>{let s=String(v??'');if(/^[=+\-@\t]/.test(s)&&isNaN(+s))s="'"+s;return /[",\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s},u=URL.createObjectURL(new Blob(['\ufeff'+[head,...list()].map(r=>r.map(q).join(',')).join('\r\n')],{type:'text/csv'})),k=el('a',{href:u,download:name+'.csv'});k.click();setTimeout(()=>URL.revokeObjectURL(u),2000)}},'Download CSV')}
const more=(k,n,all)=>all>n&&!S['all'+k]&&act(`Show all ${all}`,()=>{S['all'+k]=1;S.force=1;refresh()},'more');
const light=km=>{const s=km/299792.458;return s<90?s.toFixed(1)+' seconds':s<5400?nf(s/60,1)+' minutes':s<172800?nf(s/3600,1)+' hours':s<6e7?nf(s/86400)+' days':nf(s/31557600,1)+' years'};
const when=(t,y)=>new Date(t).toLocaleDateString('en-CA',{month:'long',day:'numeric',...(y?{year:'numeric'}:{})});
const near5=(a,b)=>Space.len(Space.sub(a,b))*AU;
const VIEW={
 async moon(){
  Space.load();const A=Astronomy,t=new Date(Clock.now());Space.update(+t);const d=near5(Space.B.Moon.p,Space.B.Earth.p),ph=A.MoonPhase(t),lit=A.Illumination('Moon',t).phase_fraction,name=[0,90,180,270,360].some(q=>Math.abs(ph-q)<6)?['New moon','First quarter','Full moon','Last quarter','New moon'][Math.round(ph/90)]:['Waxing crescent','Waxing gibbous','Waning gibbous','Waning crescent'][Math.floor(ph/90)],day=Math.floor(t/864e5);
  if(S.ecl?.day!==day){const o=new A.Observer(43.65,-79.38,76);S.ecl={day,full:A.SearchMoonPhase(180,t,40).date,lun:A.SearchLunarEclipse(t),sol:A.SearchGlobalSolarEclipse(t),tor:A.SearchLocalSolarEclipse(t,o)}}
  const e=S.ecl,soon=Space.near.filter(n=>(n[1]-2440587.5)*864e5>Date.now()).slice(0,8);
  return[el('h2',{},'The Moon'),P(`${name}, ${Math.round(lit*100)}% lit. It is ${nf(d)} km away, so you see it as it was ${light(d)} ago.`,'lead'),fall(),
   H('Coming up'),rows(row('Full moon',when(e.full)),row('Lunar eclipse',when(e.lun.peak.date,1),{sub:cap(e.lun.kind)}),row('Solar eclipse',when(e.sol.peak.date,1),{sub:cap(e.sol.kind)+(e.sol.latitude!=null?', deepest over '+over(e.sol.longitude,e.sol.latitude):'')}),row('Next solar eclipse seen from Toronto',when(e.tor.peak.time.date,1),{sub:`${cap(e.tor.kind)}, ${Math.round(e.tor.obscuration*100)}% of the Sun covered`})),
   soon.length&&H('Asteroids passing Earth'),soon.length&&U('Times the distance to the Moon'),soon.length&&rows(soon.map(n=>row(n[0],nf(n[2]*AU/384400,1)+'×',{sub:`${when((n[1]-2440587.5)*864e5)}, ${n[5]?nf(n[5]*1000)+' m':'about '+nf(1329/Math.sqrt(.14)*10**(-n[4]/5)*1000)+' m'} wide`}))),soon.length&&P('None of these is expected to hit. "About" means the size is a guess from brightness.','note'),
   sources(['ae','cad','horizons','hyg'])];
 },
 async sun(){
  Space.load();const t=Clock.now();Space.update(t);const E=Space.B.Earth.p,l=Space.BODIES.filter(b=>!['Earth','Moon','Pluto'].includes(b.name)).map(b=>[b,near5(b.p,E)]).sort((a,b)=>a[1]-b[1]);
  return[el('h2',{},'Around the Sun'),P(`Sunlight takes ${light(near5(E,[0,0,0]))} to reach us today.`,'lead'),fall(),H('How far, right now'),rows(l.map(([b,d])=>row(b.name,dist(d),{sub:'Light takes '+light(d),on:()=>pick({kind:'body',name:b.name},false)}))),P('The order changes. Speed up the clock and watch.','note'),crafts(d=>d<6*AU),sources(['ae','horizons','jpl','hyg'])];
 },
 async outer(){
  Space.load();const E=Space.B.Earth.p,v=Space.craftAt('Voyager 1',Clock.now()),d=v&&near5(v,E);
  return[el('h2',{},'The far planets'),d&&P(`Voyager 1 is the farthest thing people have ever made: ${nf(d/1e9,1)} billion km out. A radio message takes ${light(d)} to get there.`,'lead'),crafts(()=>true),H('Planets'),rows(['Jupiter','Saturn','Uranus','Neptune','Pluto'].map(n=>row(n,dist(near5(Space.B[n].p,E)),{sub:'Light takes '+light(near5(Space.B[n].p,E)),on:()=>pick({kind:'body',name:n},false)}))),fall(),sources(['ae','horizons','jpl','hyg'])];
 },
 async stars(){
  Space.load();const at=Space.spot(Space.focus),home=Space.len(at)<6e3,l=Space.around(at,10),h=Space.around(at,8,true),hop=([s,d])=>row(s.title,d.toFixed(1)+' ly',{sub:s.sys?`${s.sys.length} known planet${s.sys.length>1?'s':''}`:'No planets found yet',on:()=>Space.go(s)});
  return[el('h2',{},home?'The nearest suns':'Among the stars'),P('W A S D to fly, Q and E for down and up, Shift to go faster. Drag to look around, scroll to zoom. Enter jumps to the star in the brackets.','note'),!home&&el('button',{class:'go',on:()=>{S.pick=null;Space.to(2.4e14,{focus:'auto'})}},'Back to our Sun'),S.km<2.5e13?P('There is nothing out here. After the last planet it is about four light years of empty space to the next star. Keep going.','lead'):P('The Sun is just one of these dots. Drag to turn it: these are real places in 3D, not a flat sky.','lead'),H('Systems with planets near you'),rows(h.map(hop)),H('Nearest stars'),rows(l.map(hop)),P('Every star you could see without a telescope, the known ones within about 50 light years, and every star NASA lists with a planet. Green rings mark the ones with planets.','note'),fall(),sources(['hyg','exo'])];
 },
 async orbit(){
  const n=k=>Sats.sets[k]?.list.length||0,[kp,ll]=await Promise.all([Feeds.kp().catch(()=>null),Feeds.launches().catch(()=>null)]);
  const iss=Sats.find(/^ISS \(ZARYA/),i=iss&&Sats.geo(iss),k=kp?.at(-1),next=ll?.filter(l=>Date.parse(l.net)>Date.now()).slice(0,4);
  return[el('h2',{},'The Earth, from outside'),fall(),
   P('The shadow is real, worked out from where the Sun is.'),
   rows(row('Earth turns with the clock','',{many:1,pressed:Orbit.spin,on:()=>{Orbit.spin=!Orbit.spin;S.force=1;refresh()}})),
   H('In orbit'),rows(Sats.GROUPS.map(g=>n(g[0])?row(g[1],nf(n(g[0]))):row(g[1],'',{sub:down('sats')?'Source not answering':'Loading'}))),
   i&&P(`At ${new Date(Clock.now()).toLocaleTimeString('en-CA',{hour:'numeric',minute:'2-digit'})} the space station is ${nf(i.km)} km up, over ${over(i.lon,i.lat)}, moving at ${nf(i.v*3600)} km/h.`),
   iss&&rows(row('Space station','',{sub:'Show its path',on:()=>pick({kind:'sat',s:iss})})),
   k&&H('Space weather'),k&&P(`Planetary K index ${k.Kp}. ${k.Kp>=5?'A geomagnetic storm is under way.':k.Kp>=4?'Unsettled.':'Quiet.'}`),
   next?.length&&H('Next launches'),next?.length&&rows(next.map(l=>row(l.name.split('|')[1]?.trim()||l.name,new Date(l.net).toLocaleString('en-CA',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}),{sub:l.name.split('|')[0].trim()}))),
   sources(['sats','kp','launches'])];
 },
 async world(){
  const d=await paintWorld(),i=d.years.indexOf(S.year),t=title(S.metric),list=Object.entries(d.v).map(([c,v])=>[c,v[i]]).filter(r=>r[1]!=null&&C[r[0]]).sort((a,b)=>b[1]-a[1]);
  const q=[...LIVE.quakes].filter(x=>x.m!=null).sort((a,b)=>b.m-a.m)[0],st=LIVE.events.filter(e=>e.cat==='severeStorms');
  return[el('h2',{},'Countries'),H('Colour countries by',ONE),chooser(),
   legend(d.cuts,RAMP,v=>fmt(v,t)),P(`${list.length} of 215 places reported in ${S.year}. Colours are set by ${d.base} and held for every year.`,'note'),H('Highest, '+S.year),
   rows(list.slice(0,S.allw?999:12).map(([c,v],n)=>row(`${n+1}. ${C[c].name}`,fmt(v,t),{on:()=>pick({kind:'country',name:C[c].name})}))),more('w',12,list.length),csv(slug(t)+'-'+S.year,['rank','country','code',t,'year'],()=>list.map(([c,v],n)=>[n+1,C[c].name,c,v,S.year])),
   ...globe(await Feeds.fresh().catch(()=>null)),
   (q||st.length)&&H('Happening now'),Reel.on&&Reel.up>50&&rows(row('Planes in this view',nf(Reel.up),{sub:'Recorded '+Reel.day()+', replayed'})),q&&rows(row(q.place,'M '+q.m.toFixed(1),{sub:'Strongest quake in 24 hours, '+ago(q.t),on:()=>pick({kind:'quake',q})}),...st.map(e=>row(e.title,e.mag?e.mag+' '+e.unit:'',{sub:'Storm, last fix '+ago(e.t),on:()=>pick({kind:'event',e})}))),
   sources([/^MAD/.test(S.metric)?'mad':/^F\./.test(S.metric)?'fresh':'wdi','quakes','events','skyfi',...(S.sat?['gibs']:[]),...[...Spots.on].filter(k=>Feeds.src['p_'+k]).map(k=>'p_'+k),'geo'])];
 },
 async country(){
  await statesReady;const h=S.home;if(h==='Canada'){
   const d=await provinces(),[t,u]=PM[S.pm],f=v=>u==='$'?'$'+nf(v):v.toFixed(1)+'%',ls=Object.keys(PROV).map(n=>[n,d[n]]).filter(r=>r[1][S.pm]!=null).sort((a,b)=>b[1][S.pm]-a[1][S.pm]);
   const old=[el('optgroup',{label:'Newest, from Statistics Canada'},Object.entries(PM).map(([k,v])=>el('option',{value:'p:'+k},v[0])))];if(S.rm||Time.on){const v=await Region.view(h,old);if(v)return[el('h2',{},'Canada, by province'),...v,sources(['regions','geo'])]}const kinds=await Region.kinds(h),sel=kinds?Region.chooser(kinds,old):'';
   await paintStates();const when={jobless:d.Canada.jd,gdp:d.Canada.gd,cpi:d.Canada.cd,grow:d.Canada.pd}[S.pm];
   return[el('h2',{},'Canada, by province'),H('Colour provinces by',ONE),sel,legend(S.provCuts,LIGHT,f),U(`All of Canada: ${f(d.Canada[S.pm])}, ${S.pm==='gdp'?when+', current dollars':month(when)}`),H('Highest first'),
    rows(ls.map(([n,x])=>row(n,f(x[S.pm]),{spark:S.pm==='jobless'?x.js:null,on:()=>pick({kind:'state',name:n,country:h})}))),
    S.pm==='jobless'&&P('Lines show two years. Small provinces have small samples, so a one-month jump there means little.','note'),
    act('Canada against the world',()=>pick({kind:'country',name:h}),'open'),sources(['statcan','alertsCA','alertsUS','geo'])];
  }
  if(h==='United States of America'&&(S.rm||Time.on)){const v=await Region.view(h,[el('option',{value:'u:'},'Jobs by industry')]);if(v)return[el('h2',{},'United States, by state'),...v,sources(['regions','geo'])]}
  if(h==='United States of America'){const kinds=await Region.kinds(h);
   await paintStates();const ls=[...S.usRows].sort((a,b)=>b[1]-a[1]);
   return[el('h2',{},'United States, by state'),H('Colour states by',ONE),kinds&&Region.chooser(kinds,[el('option',{value:'p:'+(S.pm||'')},'Jobs by industry')]),el('div',{style:'height:8px'}),industry(),legend(S.usCuts,LIGHT,v=>(v*1000).toFixed(v<.01?1:0)),U('Jobs per 1,000, 2024'),P('Counted over the 377 industries tracked.','note'),H('Highest'),
    rows(ls.slice(0,12).map(([n,v])=>row(n,(v*1000).toFixed(1),{sub:nf(US.states[n][S.ind][0])+' jobs',on:()=>pick({kind:'state',name:n,country:h})}))),
    act('The US against the world',()=>pick({kind:'country',name:h}),'open'),sources(['qcew','bls','alertsUS','geo'])];
  }
  if(!h)return[el('h2',{},'Open water'),U('No country here. Drag to land, or search.')];
  const [rv,c]=await Promise.all([Region.view(h).catch(()=>null),CARD.country({name:h,inline:1})]);
  return[c[0]||c[1],...(rv||[U('No figures by region yet.')]),...c.slice(2,-1),...await around().catch(()=>[]),sources(['regions','fresh','wdi','geo',...[...Spots.on].map(k=>'p_'+k)].filter(k=>Feeds.src[k]))];
 },
 async sky(){
  const s=S.homeState,al=(LIVE.alerts||[]).filter(a=>ON.alerts),near=visibleTowns(9);
  if(ON.planes&&!Reel.area&&!Reel.areas.length)await Reel.load();
  const p=Reel.on?Reel.now().filter(a=>map.getBounds().contains([a.lon,a.lat])):[],hi=[...p].sort((a,b)=>b.alt-a.alt);
  return[el('h2',{},s?s.name:S.home||'Open water'),P('Planes sit at their real height. Right-drag to tilt.','note'),...(s&&s.country!=='United States of America'?await Region.card(s.name,s.country):[]),
   H('Flights'),!ON.planes?U('Planes are switched off.'):Reel.on?P(`A recording, not live: ${Reel.span()}.`):down('planes')?U('The flight recording did not load.'):U('None recorded here. These places have one:'),
   ON.planes&&!Reel.on&&rows(Reel.areas.map(a=>row(a.name,nf(a.planes)+' aircraft',{on:()=>fly([a.lon,a.lat],260)}))),
   ON.planes&&Reel.on&&rows(row('In view',nf(p.length),{sub:'At '+Reel.time(Reel.t)})),p.length>0&&rows(hi.slice(0,6).map(a=>row(a.flight||a.id.toUpperCase(),nf(a.alt)+' ft',{sub:[a.type,nf(a.kmh)+' km/h'].filter(Boolean).join(', '),on:()=>pick({kind:'plane',a})}))),
   al.length&&H('Weather alerts'),al.length&&rows(row('Canada and the US',nf(al.length))),
   s?.country==='United States of America'&&S.coRows&&[H('Colour counties by',ONE),industry(),H('Most jobs'),rows([...S.coRows].sort((a,b)=>(b[2]||0)-(a[2]||0)).slice(0,6).map(r=>row(r[0],nf(r[2])+' jobs'))),P('Darker is a bigger share of local jobs. Grey is none, or hidden to protect single employers.','note')],
   near.length>0&&H('Go down to'),near.length>0&&rows(near.map(c=>row(c[2],'',{on:()=>fly([c[0],c[1]],42)}))),...await around().catch(()=>[]),
   sources([Reel.area?.key==='world'?'skyfi':'planes','regions','radar','alertsCA','alertsUS',...(s?.country==='United States of America'?['qcew']:[]),'geo'])];
 },
 async city(){
  const c=map.getCenter(),TO=inToronto(),n=TO?['','','Toronto']:nearCity([c.lng,c.lat],60),out=[el('h2',{},n?n[2]:S.homeState?.name||'Between towns')];
  if(TO&&Hoods&&ON.hoods&&S.am&&window.Atlas?.ix)out.push(...Atlas.metric());
  else if(TO&&Hoods&&ON.hoods){
   const y=S.crimeYear,a=cityTotal(y),ys=Array.from({length:12},(_,i)=>2014+i),t=ys.map(cityTotal),pk=ys[t.indexOf(Math.max(...t))],k=S.crime,rk=Hoods.features.map(f=>f.properties).sort((p,q)=>q[k+'_RATE_'+y]-p[k+'_RATE_'+y]);
   const sel=Atlas.chooser();
   
   const ch=Math.round((a/Math.max(...t)-1)*100),top3=rk.slice(0,3).reduce((s,p)=>s+p[k+'_'+y],0)/a*100;
   out.push(P(y===pk?`${CR[k]} peaked in ${y}, with ${nf(a)} reported across Toronto.`:`${CR[k]}: ${nf(a)} reported in ${y}, ${Math.abs(ch)}% below the ${pk} peak of ${nf(Math.max(...t))}.`,'lead'),H('Colour the map by',ONE),sel,
    legend(S.hoodCuts,LIGHT,v=>nf(v)),U('Reports per 100,000 residents, '+y),H('Highest'),
    rows(rk.slice(0,6).map((p,i)=>row(`${i+1}. ${p.AREA_NAME}`,nf(p[k+'_RATE_'+y]),{sub:nf(p[k+'_'+y])+' reported',spark:ys.map(z=>p[k+'_RATE_'+z]),on:()=>pick({kind:'hood',p})}))),
    rk[0][k+'_'+y]<6?P('A handful of cases each. One incident moves a neighbourhood many places, so this does not rank danger.','note'):P(`The top three hold ${top3.toFixed(0)}% of the city's total. Rates run high where few people live or many visit. That is not the same as risk to residents.`,'note'));
  }
  if(TO&&Hoods&&ON.hoods&&!S.am)out.push(csv('toronto-'+slug(CR[S.crime]),['neighbourhood','id','residents 2025',...Array.from({length:12},(_,i)=>[`reports ${2014+i}`,`rate per 100k ${2014+i}`]).flat()],()=>Hoods.features.map(f=>f.properties).map(p=>[p.AREA_NAME,p.HOOD_ID,p.POPULATION_2025,...Array.from({length:12},(_,i)=>[p[S.crime+'_'+(2014+i)],p[S.crime+'_RATE_'+(2014+i)]]).flat()])));
  if(TO)out.push(...Atlas.list(),...Atlas.figures(),H('Look inside a building'),el('button',{class:'go',on:()=>openBuilding([-79.37437,43.64236])},'1 Yonge St, the old Toronto Star building',el('small',{},'What the city has on file for it')),P('At street height you can click any building.','note'));
  else out.push(el('button',{class:'go',on:()=>{const c=n&&FALL[n[2]]||[map.getCenter().lng,map.getCenter().lat,0];fly([c[0],c[1]],1.5,{bearing:c[2]})}},'Go down to the street'));
  if(TO){const v=LIVE.ttc,m=v.filter(x=>x.kmh>0),live=[];
   if(ON.ttc&&v.length){const sc=v.filter(x=>/^[35]\d\d$/.test(x.route));live.push(row('TTC vehicles reporting',nf(v.length),{sub:`${sc.length} streetcars, ${v.length-sc.length} buses. ${m.length} moving.`}))}
   if(0){const e=LIVE.bikes.filter(b=>!b.n).length;live.push(row('Shared bikes free',nf(LIVE.bikes.reduce((a,b)=>a+b.n,0)),{sub:`${e} of ${nf(LIVE.bikes.length)} stations are empty`}))}
   if(ON.calls&&LIVE.calls.length)live.push(row('Police calls listed',nf(LIVE.calls.length),{sub:'Click a blue square for details'}));
   if(live.length)out.push(H('Live'),rows(live))}
  if(ON.bikes&&LIVE.bikes.length){const e=LIVE.bikes.filter(b=>!b.n).length;out.push(H('Bike share'),rows(row('Bikes free now',nf(LIVE.bikes.reduce((a,b)=>a+b.n,0)),{sub:`${e} of ${nf(LIVE.bikes.length)} stations are empty`})))}
  const LDN=n?.[2]==='London'&&S.home==='United Kingdom',tube=LDN&&await Feeds.tube().catch(()=>null);
  if(tube){const bad=tube.filter(l=>l.bad);out.push(H('The Tube now'),bad.length?rows(bad.map(l=>row(l.name,'',{sub:l.status}))):U('Good service on every line'),bad.length&&U(`Good service on the other ${tube.length-bad.length}`))}
  const [w,q,e]=await Promise.all([Feeds.weather(c.lat,c.lng).catch(()=>null),Feeds.air(c.lat,c.lng).catch(()=>null),economy(n?.[2]).catch(()=>null)]);
  if(w)out.push(H('Air and weather'),rows(...sky2(w,q)));
  if(e)out.push(H('Money'),rows(e));
  if(!w)out.push(U('Weather is not answering right now'));
  if(!TO&&!e&&n){const k=await Feeds.wiki(n[2]).catch(()=>null);if(k?.type==='standard'&&k.coordinates&&Math.hypot(k.coordinates.lat-n[1],k.coordinates.lon-n[0])<.6)out.push(H('About'),P(k.extract))}
  if(!TO){const hs=S.homeState;if(hs){const r=await Region.card(hs.name,hs.country);if(r.length)out.push(H('Around it: '+hs.name),...r.slice(1))}out.push(...await around().catch(()=>[]))}
  out.push(sources([...(TO?['atlas','hoods','ttc','bikes','calls']:[]),...(e?['statcan']:[]),...(LDN?['tube']:[]),...(!TO&&LIVE.bikes.length?['citybikes']:[]),'weather','air','regions','planes','osm']));return out;
 },
 async street(){
  const c=map.getCenter(),poi=pois(),w=LIVE.wiki,[wx,q,cf]=await Promise.all([Feeds.weather(c.lat,c.lng).catch(()=>null),Feeds.air(c.lat,c.lng).catch(()=>null),inToronto()?Atlas.street(c):[]]);
  const hood=Hoods&&map.queryRenderedFeatures(mid(),{layers:['hood-fill']})[0]?.properties;
  return[el('h2',{},hood?.AREA_NAME||nearCity([c.lng,c.lat],25)?.[2]||'Street level'),P('Click any building. Right-drag to look around.','note'),
   hood&&act('All about this neighbourhood',()=>pick({kind:'hood',p:hood}),'open'),...cf,
   w.length&&H('Landmarks here'),w.length&&rows(w.slice(0,9).map(x=>row(x.title,'',{img:x.img,sub:cap(x.desc),on:()=>pick({kind:'wiki',w:x})}))),
   poi.length&&H('On these streets'),poi.length&&rows(poi.map(([k,n])=>row(k,nf(n)))),poi.length&&U('Mapped in this view'),
   wx&&H('Right now'),wx&&rows(...sky2(wx,q)),sources(['wiki','osm','weather','air',...(inToronto()?['atlas','ttc','bikes','calls']:[])])];
 }
};
const WC=c=>c===0?'Clear':c<3?'Partly cloudy':c===3?'Overcast':c<50?'Fog':c<58?'Drizzle':c<68?'Rain':c<78?'Snow':c<83?'Showers':c<87?'Snow showers':'Thunderstorm';
const AQ=a=>a<=50?'Good':a<=100?'Moderate':a<=150?'Unhealthy for sensitive groups':a<=200?'Unhealthy':'Very unhealthy';
const sky2=(w,q)=>[row(WC(w.current.weather_code),Math.round(w.current.temperature_2m)+'°C',{sub:`Feels like ${Math.round(w.current.apparent_temperature)}°, wind ${Math.round(w.current.wind_speed_10m)} km/h`}),q?.current?.us_aqi!=null&&row('Air quality index',Math.round(q.current.us_aqi),{sub:`${AQ(q.current.us_aqi)}. Fine particles ${q.current.pm2_5.toFixed(1)} µg/m³`}),row('Local time',new Date().toLocaleTimeString('en-CA',{timeZone:w.timezone,hour:'numeric',minute:'2-digit'}))];
const month=d=>new Date(d+'T12:00').toLocaleDateString('en-CA',{month:'long',year:'numeric'});
/* city -> [labour, prices, rent] member numbers in the StatCan tables */
const CMA={Toronto:[26,16,125],Montréal:[17,13,46],Montreal:[17,13,46],Vancouver:[52,27,184],Calgary:[44,25,146],Edmonton:[46,24,148],Ottawa:[19,15,105],Winnipeg:[38,19,134],Hamilton:[27,0,85],Halifax:[6,8,10],London:[32,0,96],Kitchener:[29,0,92],Windsor:[33,0,128],Regina:[40,21,140],Saskatoon:[41,22,141],Victoria:[53,28,186],Peterborough:[24,0,110],Oshawa:[25,0,104],Québec:[13,12,48]};
async function economy(n){
 if(!CMA[n]||S.home!=='Canada')return null;const [u,c,r]=CMA[n];
 const [a,b,d]=await Feeds.statcan([[14100459,[u,5,1,1],25],[18100004,[c||2,2],13],[34100133,[r,3,3],6]]),L=x=>x.at(-1);
 return[a.length&&row('Unemployment',L(a)[1].toFixed(1)+'%',{sub:month(L(a)[0])+', three-month average, metro area',spark:a.map(x=>x[1])}),
  d.length&&row('Average rent, two bedrooms','$'+nf(L(d)[1]),{sub:`${L(d)[0].slice(0,4)}, purpose-built rentals, metro area`,spark:d.map(x=>x[1])}),
  c&&b.length>12&&row('Prices over a year',((L(b)[1]/b[0][1]-1)*100).toFixed(1)+'%',{sub:month(L(b)[0])})];
}
function industry(){
 const sel=el('select',{'aria-label':'Industry','data-k':'ind'},Object.entries(US.titles).sort((a,b)=>a[1].localeCompare(b[1])).map(([k,t])=>el('option',{value:k},t)));sel.value=S.ind;
 sel.onchange=()=>{S.ind=sel.value;S.force=1;paintStates().then(paintLocal).then(refresh)};return sel;
}
const NICE={cafe:'Cafés',restaurant:'Restaurants',fast_food:'Fast food',bar:'Bars',beer:'Pubs',shop:'Shops',grocery:'Groceries',school:'Schools',college:'Colleges',hospital:'Clinics and hospitals',bank:'Banks',place_of_worship:'Places of worship',library:'Libraries',lodging:'Hotels',bus:'Transit stops',art_gallery:'Galleries',museum:'Museums',theatre:'Theatres',pharmacy:'Pharmacies',clothing_store:'Clothing shops',bakery:'Bakeries',railway:'Stations'};
function pois(){
 try{const b=map.getBounds(),seen=new Set(),n={};for(const f of map.querySourceFeatures('osm',{sourceLayer:'poi'})){const c=f.geometry.coordinates,k=NICE[f.properties.class];if(!k||!b.contains(c))continue;const id=k+(f.properties.name||'')+c[0].toFixed(4)+c[1].toFixed(4);if(seen.has(id))continue;seen.add(id);n[k]=(n[k]||0)+1}return Object.entries(n).sort((a,b)=>b[1]-a[1]).slice(0,8)}catch{return[]}
}

const MONEY=['NY.GDP.PCAP.CD','NY.GDP.MKTP.CD','NY.GDP.MKTP.KD.ZG','FP.CPI.TOTL.ZG','SL.UEM.TOTL.ZS','NE.TRD.GNFS.ZS','BN.CAB.XOKA.GD.ZS','BX.KLT.DINV.WD.GD.ZS','FI.RES.TOTL.CD','CM.MKT.LCAP.GD.ZS','DT.DOD.DECT.CD','SP.POP.TOTL'];
const SHORT={'NY.GDP.PCAP.CD':'GDP per person','NY.GDP.MKTP.CD':'GDP','NY.GDP.MKTP.KD.ZG':'Economic growth','FP.CPI.TOTL.ZG':'Inflation','SL.UEM.TOTL.ZS':'Unemployment','NE.TRD.GNFS.ZS':'Trade, share of GDP','BN.CAB.XOKA.GD.ZS':'Current account, share of GDP','BX.KLT.DINV.WD.GD.ZS':'Foreign investment in, share of GDP','FI.RES.TOTL.CD':'Reserves, with gold','CM.MKT.LCAP.GD.ZS':'Stock market, share of GDP','DT.DOD.DECT.CD':'External debt','SP.POP.TOTL':'Population'};
const CUR={CA:'CAD',GB:'GBP',JP:'JPY',CN:'CNY',IN:'INR',MX:'MXN',BR:'BRL',AU:'AUD',CH:'CHF',SE:'SEK',NO:'NOK',DK:'DKK',PL:'PLN',TR:'TRY',ZA:'ZAR',KR:'KRW',RU:'RUB',NG:'NGN',EG:'EGP',KE:'KES',AR:'ARS',CL:'CLP',CO:'COP',PE:'PEN',ID:'IDR',MY:'MYR',TH:'THB',PH:'PHP',VN:'VND',PK:'PKR',BD:'BDT',IL:'ILS',SA:'SAR',AE:'AED',NZ:'NZD',SG:'SGD',HK:'HKD',UA:'UAH',CZ:'CZK',HU:'HUF',RO:'RON',IR:'IRR',IQ:'IQD',ET:'ETB',GH:'GHS',MA:'MAD',DZ:'DZD',KZ:'KZT',...Object.fromEntries('AT BE CY DE EE ES FI FR GR HR IE IT LT LU LV MT NL PT SI SK'.split(' ').map(c=>[c,'EUR']))};
function crafts(ok){const E=Space.B.Earth.p,l=Object.keys(Space.craft).map(n=>[n,Space.craftAt(n,Clock.now())]).filter(x=>x[1]).map(([n,p])=>[n,near5(p,E)]).filter(x=>ok(x[1])).sort((a,b)=>b[1]-a[1]);return l.length?[H('Spacecraft out there'),rows(l.map(([n,d])=>row(n,dist(d),{sub:'Signal takes '+light(d),on:()=>pick({kind:'craft',name:n},false)})))]:null}
const span=d=>d<2?nf(d*24,1)+' hours':d<800?nf(d,d<20?1:0)+' days':nf(d/365.25,d<8e3?1:0)+' years';
const there=(n,km)=>Space.focus===n?el('button',{class:'go',on:()=>{S.pick=null;Space.to(S.b.id==='stars'?2.4e14:7e8,{focus:'auto'})}},'Leave'):el('button',{class:'go',on:()=>Space.to(km,{focus:n})},'Go there');
/* ---- buildings ---- */
const CITY='https://raw.githubusercontent.com/foreandr/foreandr.github.io/city-data/';
async function cityFile(g,at){
 const ring=(g.type==='Polygon'?[g.coordinates]:g.coordinates),pts=ring.flatMap(p=>p[0]),m=1/111320,kx=Math.cos(at[1]*D2R),pd=.0005,xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]),ks=new Set();
 for(const x of [Math.min(...xs)-pd,Math.max(...xs)+pd])for(const y of [Math.min(...ys)-pd,Math.max(...ys)+pd])ks.add(Math.floor((x+80)/.006)+'_'+Math.floor((y-43)/.004));
 const ix=S.cix||(S.cix=await fetch(CITY+'index.json').then(r=>{if(!r.ok)throw Error('city');return r.json()}));Feeds.log.city={ok:true,at:Date.parse(ix.made+'T12:00')};S.cset||=new Set(ix.cells);
 const all=(await Promise.all([...ks].filter(k=>S.cset.has(k)).map(k=>(S.cc||={})[k]||=(S.cix.z?Pack.json(CITY+k+'.bin'):fetch(CITY+k+'.json').then(r=>r.ok?r.json():[])).catch(()=>[])))).flat();
 const d=a=>Math.min(...pts.map(p=>Math.hypot((p[0]-a[1])*kx,p[1]-a[2])))/m;let hit=all.filter(a=>inside([a[1],a[2]],g));
 if(!hit.length){const n=all.map(a=>[d(a),a]).filter(x=>x[0]<22).sort((x,y)=>x[0]-y[0])[0];if(n)hit=[n[1]]}
 const names=new Set(hit.map(a=>a[0]));hit=all.filter(a=>names.has(a[0])&&d(a)<160||hit.includes(a));
 const o={addr:[...names],p:[],a:[],d:[],b:null,n:'',pn:0};for(const a of hit){const r=a[3];o.p.push(...r.p||[]);o.a.push(...r.a||[]);o.d.push(...r.d||[]);o.b||=r.b?.[0];o.n||=r.n||'';o.pn+=r.pn||r.p?.length||0}
 o.p.sort((x,y)=>x[0]<y[0]?1:-1);o.a.sort((x,y)=>x[0]<y[0]?1:-1);return o;
}
/* Map tiles bundle buildings of one height into one shape, so find the one under the pointer: slide each
   outline from the ground up to its roof on screen and see which passes under it. */
/* The map library matches clicks against footprints on the ground and ignores height, so clicking a tower's wall
   would open whatever stands behind it. This follows the line of sight down instead: the first building it meets wins. */
function sight(pt,at){
 const Z=Math.max(2,Math.min(300,height()*1000*.1));let q=[...at],e=1e-5;
 for(let i=0;i<8;i++){const a=Sky.at(q[0],q[1],Z/1000),b=Sky.at(q[0]+e,q[1],Z/1000),c=Sky.at(q[0],q[1]+e,Z/1000);if(!a||!b||!c)return null;
  const A=(b[0]-a[0])/e,B=(c[0]-a[0])/e,C=(b[1]-a[1])/e,D=(c[1]-a[1])/e,det=A*D-B*C,dx=pt[0]-a[0],dy=pt[1]-a[1];if(!det)return null;q[0]+=(D*dx-B*dy)/det;q[1]+=(A*dy-C*dx)/det;if(Math.hypot(dx,dy)<.05)break}
 const vx=(q[0]-at[0])/Z,vy=(q[1]-at[1])/Z,P=z=>[at[0]+vx*z,at[1]+vy*z];if(!Number.isFinite(vx+vy))return null;
 let best=null;
 for(const f of map.querySourceFeatures('osm',{sourceLayer:'building'})){const h=+f.properties.render_height||5,lo=+f.properties.render_min_height||0,end=P(h);if(best&&h<=best.z)continue;
  for(const poly of f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates){
   let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;for(const[x,y]of poly[0]){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y}
   if(Math.max(at[0],end[0])<x0||Math.min(at[0],end[0])>x1||Math.max(at[1],end[1])<y0||Math.min(at[1],end[1])>y1)continue;
   let z=-1;if(inside(end,{type:'Polygon',coordinates:poly}))z=h;
   else for(const r of poly)for(let i=0;i<r.length-1;i++){const[ax,ay]=r[i],ex=r[i+1][0]-ax,ey=r[i+1][1]-ay,d=vx*ey-vy*ex;if(!d)continue;const wx=ax-at[0],wy=ay-at[1],t=(wx*ey-wy*ex)/d,u=(wx*vy-wy*vx)/d;if(u>=0&&u<=1&&t>=lo&&t<=h&&t>z)z=t}
   if(z>=0&&(!best||z>best.z))best={z,n:{geometry:{type:'Polygon',coordinates:poly},properties:f.properties}}}}
 return best&&best.n;
}
function pickBuilding(n,at){
 const h=+n.properties.render_height||0,all=n.geometry.type==='Polygon'?[n.geometry.coordinates]:n.geometry.coordinates;let g=null;
 const mean=r=>{let A=0,x=0,y=0;const[ox,oy]=r[0];for(let k=0;k<r.length-1;k++){const[x0,y0]=[r[k][0]-ox,r[k][1]-oy],[x1,y1]=[r[k+1][0]-ox,r[k+1][1]-oy],c=x0*y1-x1*y0;A+=c;x+=(x0+x1)*c;y+=(y0+y1)*c}return A?[ox+x/(3*A),oy+y/(3*A)]:r[0]};
 g||=all.find(p=>inside(at,{type:'Polygon',coordinates:p}))||all.map(p=>{const m=mean(p[0]);return[Math.hypot((m[0]-at[0])*.72,m[1]-at[1]),p]}).sort((x,y)=>x[0]-y[0])[0][1];
 const G={type:'Polygon',coordinates:g},c=mean(g[0]);S.lit=1;map.getSource('picked').setData({type:'Feature',properties:{h:(h||5)+1,b:+n.properties.render_min_height||0},geometry:{type:'Polygon',coordinates:g.map(r=>r.map(q=>[c[0]+(q[0]-c[0])*1.03,c[1]+(q[1]-c[1])*1.03]))}});
 /* a tower on a podium is mapped as separate pieces: report the tallest one standing on this outline */
 let top=h;try{for(const f of map.querySourceFeatures('osm',{sourceLayer:'building'})){const r=+f.properties.render_height||0;if(r<=top)continue;for(const p of f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates)if(inside(mean(p[0]),G)){top=r;break}}}catch{}
 pick({kind:'bldg',g:G,h:top,at:inside(c,G)?c:g[0][0],key:c.map(v=>v.toFixed(5)).join()});
}
/* Some addresses have city records but no mapped outline, so a small square around the point stands in. */
const square=(at,m)=>{const y=m/111320,x=y/Math.cos(at[1]*D2R);return{type:'Polygon',coordinates:[[[at[0]-x,at[1]-y],[at[0]+x,at[1]-y],[at[0]+x,at[1]+y],[at[0]-x,at[1]+y],[at[0]-x,at[1]-y]]]}};
const pickSpot=(at,m,bare)=>{S.lit=1;if(!bare)map.getSource('picked').setData({type:'Feature',properties:{h:1,b:0},geometry:square(at,Math.min(m,9))});pick({kind:'bldg',g:square(at,m),h:0,at,bare,key:at.map(v=>v.toFixed(5)).join()})};
async function openBuilding(at){await fly(at,.75,{ms:2600});for(let i=0;i<14;i++){const p=map.project(at),n=map.queryRenderedFeatures([[p.x-8,p.y-8],[p.x+8,p.y+8]],{layers:['build','build-flat']}).find(f=>inside(at,f.geometry));if(n)return pickBuilding(n,at);await new Promise(r=>setTimeout(r,250))}pickSpot(at,20)}
const APP={OZ:'Rezoning',SA:'Site plan',CD:'Condominium plan',SB:'Subdivision plan',PL:'Part lot control'};
/* Shops, offices and door numbers the map has inside an outline */
function within(g){const out={at:[],no:[]};for(const[k,l]of[['at','poi'],['no','housenumber']])try{for(const f of map.querySourceFeatures('osm',{sourceLayer:l}))if(f.geometry.type==='Point'&&inside(f.geometry.coordinates,g)){const p=f.properties;if(k==='no')out.no.push(p.housenumber);else if(p.name&&!out.at.some(q=>q[0]===p.name))out.at.push([p.name,cap(String(p.subclass||p.class||'').replace(/_/g,' '))])}}catch{}out.no=[...new Set(out.no)];return out}
/* A cafe on the ground floor isn't the building's name, but a museum or a theatre is */
const WHOLE=/museum|gallery|theatre|worship|church|cathedral|mosque|synagogue|temple|universit|college|hospital|library|stadium|hotel|station|town.?hall|courthouse|school|arts.?cent|attraction|castle|monument|embassy|cinema|palace|parliament/i;
const CARD={
 async bldg(o){
  const inn=within(o.g),TO=inToronto(),[osm,cf]=await Promise.all([Feeds.osmAt(o.at[1],o.at[0]).catch(()=>null),TO?cityFile(o.g,o.at).catch(()=>null):null]),x=osm?.extratags||{},ad=osm?.address||{},street=[ad.house_number,ad.road].filter(Boolean).join(' '),tenant=osm?.name&&(['shop','craft'].includes(osm.category)||osm.category==='amenity'&&!WHOLE.test(osm.type)||osm.category==='leisure'&&!WHOLE.test(osm.type))?osm.name:'',big1=inn.at.find(q=>/museum|theatre|worship|universit|hospital|stadium|palace|town.?hall/i.test(q[1]))?.[0],name=(tenant?'':osm?.name)||big1||cf?.n||cf?.addr[0]||(inn.no.length===1&&ad.road?inn.no[0]+' '+ad.road:street)||(ad.road?'Building on '+ad.road:'This building');
  const near=LIVE.calls.filter(c=>Math.hypot((c.lon-o.at[0])*.72,c.lat-o.at[1])*111320<300),b=cf?.b,wiki=x.wikipedia?.startsWith('en:')&&await Feeds.wiki(x.wikipedia.slice(3)).catch(()=>null),cost=cf?cf.p.reduce((s,p)=>s+p[4],0):0,bad=cf?cf.d.filter(d=>d[1][0][1]!=='Pass'):[];
  const facts=[o.h>5&&row('Height',nf(o.h)+' m',{sub:'As mapped, about '+Math.round(o.h/3.4)+' storeys'}),(b?.[0]||x.start_date)&&row('Built',b?.[0]||x.start_date),x.architect&&row('Architect',x.architect),b&&row('Apartments',nf(+b[2]||0),{sub:`${b[1]} storeys, ${b[3].toLowerCase()} rental`}),b?.[7]&&row('City inspection score',b[7]+' / 100',{sub:'RentSafeTO, '+when(b[6]+'T12:00',1)}),b?.[4]&&row('Sprinklers',cap(b[4].toLowerCase()))].filter(Boolean);
  if(o.bare)return[back(),el('h2',{},'No building here'),P('The map has no building outlined at this spot.'+(osm?.display_name?' The closest thing on it is '+osm.display_name.split(', ').slice(0,3).join(', ')+'.':'')),sources(['nominatim','osm'])];
  return[back(),el('h2',{},name),P([name!==street&&street,cf&&cf.addr.length>1?`${cf.addr.length} addresses`:'',ad.city||ad.town].filter(Boolean).join(', '),'sub'),wiki?.extract&&P(wiki.extract),facts.length&&rows(facts),
   tenant&&!inn.at.some(q=>q[0]===tenant)&&(inn.at.unshift([tenant,cap(osm.type.replace(/_/g,' '))]),0),inn.at.length&&H('In this building'),inn.at.length&&rows(inn.at.slice(0,S.allin?99:8).map(q=>row(q[0],q[1]))),more('in',8,inn.at.length),
   cf?.a.length&&H('What is planned here'),cf?.a.length&&rows(cf.a.slice(0,5).map(p=>row(APP[p[1]]||'Application',p[3],{sub:`${when(p[0]+'T12:00',1)}. ${p[2]}`}))),
   cf?.p.length&&H(`Building permits since ${S.cix.since}`),cf?.p.length&&P(`${nf(cf.pn)} on file${cost?`. The ${cf.p.length} newest declare $${big(cost)} of work`:''}.`),cf?.p.length&&rows(cf.p.slice(0,S.allp?99:4).map(p=>row(p[1],p[4]?'$'+big(p[4]):'',{sub:`${when(p[0]+'T12:00',1)}, ${p[3].toLowerCase()}. ${p[2]}`}))),cf&&more('p',4,cf.p.length),
   cf?.d.length&&H('Food inspections'),cf?.d.length&&P(bad.length?`${bad.length} of ${cf.d.length} did not pass outright last time.`:`All ${cf.d.length} passed their last inspection.`),cf?.d.length&&rows([...cf.d].sort((p,q)=>(q[1][0][1]!=='Pass')-(p[1][0][1]!=='Pass')).slice(0,S.alld?99:6).map(d=>row(d[0],d[1][0][1],{sub:`${when(d[1][0][0]+'T12:00',1)}, ${d[1][0][2]} infraction${d[1][0][2]===1?'':'s'}${d[1][0][3]?`, ${d[1][0][3]} crucial`:''}`}))),cf&&more('d',6,cf.d.length),
   ON.calls&&near.length&&H('Police calls within 300 m'),ON.calls&&near.length&&rows(near.slice(0,5).map(s=>row(cap(s.what.toLowerCase()),ago(s.t)))),
   TO&&(!cf?P('The city records did not load. Try again in a minute.'):!cf.addr.length&&P('No permits, applications, rental registration or food inspections on file here. Permits on private houses are left out on purpose.','note')),
   !TO&&!facts.length&&!inn.at.length&&!osm?.name&&P('The address is all anyone has mapped for this one. Names come from OpenStreetMap volunteers.'),!TO&&P('City records like permits and inspections are only wired up for Toronto so far.','note'),
   ...(TO?await Atlas.building(o):[]),
   cf?.addr.length&&csv('toronto-'+slug(cf.addr[0]),['record','date','type','status','declared cost','details'],()=>[...cf.a.map(p=>['application',p[0],APP[p[1]]||p[1],p[3],'',p[2]]),...cf.p.map(p=>['permit '+p[5],p[0],p[1],p[3],p[4]||'',p[2]]),...cf.d.flatMap(d=>d[1].map(v=>['food inspection',v[0],d[0],v[1],'',v[2]+' infractions, '+v[3]+' crucial']))]),
   sources([...(TO?['city','atlas','calls']:[]),'nominatim','osm'])];
 },
 body({name}){const b=Space.B[name],t=Clock.now();Space.update(t);const E=Space.B.Earth.p,d=near5(b.p,E),s=near5(b.p,[0,0,0]);let sky='';if(name!=='Earth')try{const q=Astronomy.Equator(name,new Date(t),new Astronomy.Observer(43.65,-79.38,76),true,true);sky=Astronomy.Constellation(q.ra,q.dec).name}catch{}
  return[back(),el('h2',{},name),rows(name!=='Earth'&&row('From Earth',dist(d),{sub:'Light takes '+light(d)}),name!=='Sun'&&row('From the Sun',dist(s)),row('Width',nf(b.r*2)+' km',{sub:name==='Earth'?'':(b.r/6371>=1?nf(b.r/6371,1)+' times Earth':nf(b.r/6371*100)+'% of Earth')}),sky&&row('In the sky',sky,{sub:'The constellation it is in front of'})),el('p'),name==='Earth'?el('button',{class:'go',on:()=>{S.pick=null;fly([Space.under().lng,20],45000)}},'Go home'):there(name,b.r*(name==='Saturn'?16:9)),sources(['ae','hyg'])]},
 craft({name}){const p=Space.craftAt(name,Clock.now()),E=Space.B.Earth.p;if(!p)return[back(),el('h2',{},name),P('NASA has not published its position for this date.'),sources(['horizons'])];const q=Space.craftAt(name,Clock.now()-864e5),d=near5(p,E);
  return[back(),el('h2',{},name),rows(row('From Earth',dist(d),{sub:nf(d)+' km'}),row('Signal takes',light(d),{sub:'One way'}),row('From the Sun',dist(near5(p,[0,0,0]))),q&&row('Speed',nf(near5(p,q)/24)+' km/h',{sub:'Relative to the Sun, over the past day'})),name==="Musk's Tesla"&&P('The car SpaceX launched in 2018. Nobody is tracking it, so this is where its last known path says it should be.','note'),el('p'),there(name,d>3e9?3e9:3e7),sources(['horizons'])]},
 rock({r}){const p=Space.rockAt(r,Clock.now());return[back(),el('h2',{},r[0]||'Asteroid'),rows(r[9]&&row('Width',nf(r[9])+' km'),row('From Earth',dist(near5(p,Space.B.Earth.p))),row('One trip around the Sun',nf(r[2]**1.5,1)+' years')),sources(['jpl'])]},
 star({s}){const d=Math.hypot(s[0],s[1],s[2]),k=10**((4.85-s.M)/2.5),y=new Date().getFullYear()-Math.round(d);const here=Space.focus===s.id||Space.world(Space.focus)?.s===s;return[back(),el('h2',{},s.title),here?el('button',{class:'go',on:()=>{S.pick=null;Space.to(1.2e14,{focus:s.id})}},'Back out to the stars'):el('button',{class:'go',on:()=>Space.go(s)},'Jump there'),s.sys?H(s.sys.length===1?'Its planet':'Its '+s.sys.length+' planets'):P('Nobody has found planets here yet. That does not mean there are none.'),s.sys&&rows(s.sys.map(p=>row(p[0],Space.kind(p)[0],{sub:`A year lasts ${span(p[2])}`,on:()=>pick({kind:'xp',s,p},false)}))),H('The star'),rows(row('Distance',nf(d,1)+' light years'),row('Its light left in',y>0?y:Math.abs(y)+' BC'),row('Real brightness',k>=1?nf(k,k<10?1:0)+'× the Sun':'1/'+nf(1/k)+' of the Sun'),s[6]&&row('Type',s[6],{sub:s[4]<.3?'Hot and blue-white':s[4]<.8?'White to yellow, like the Sun':s[4]<1.4?'Orange':'Cool and red'}),row('From Earth',s[3]<=6.5?'Visible':'Too faint to see',{sub:s[3]<=6.5?'With the naked eye, in a dark sky':'You need a telescope'})),here&&H('Jump on to'),here&&rows(Space.around(Space.spot(s.id),6,true).map(([q,d])=>row(q.title,d.toFixed(1)+' ly',{sub:`${q.sys.length} known planet${q.sys.length>1?'s':''}`,on:()=>Space.go(q)}))),sources(['hyg','exo'])]},
 xp({s,p}){const w=Space.width(p),id=s.id+'|'+p[0],here=Space.focus===id,L=Math.sqrt(s.L),wet=p[1]>L*.95&&p[1]<L*1.67;
  return[back(s.title,()=>pick({kind:'star',s},false)),el('h2',{},s.title+' '+p[0]),P(Space.kind(p)[0]+(wet?', at a distance where water could be liquid':''),'lead'),el('button',{class:'go',on:()=>here?Space.to(Space.wide(s),{focus:s.id}):Space.focus===s.id||Space.world(Space.focus)?.s===s?Space.to(w*5,{focus:id}):Space.go(s)},here?'Back to the whole system':'Go there'),rows(row('Width',nf(w*2)+' km',{sub:p[4]?nf(w/6371,1)+' times Earth':'Estimated from its mass'}),p[5]&&row('Mass',nf(p[5],p[5]<10?1:0)+'× Earth'),row('One year',span(p[2])),row('From its star',nf(p[1],p[1]<1?3:1)+' AU',{sub:'Earth is 1 AU from the Sun'}),p[6]&&row('Temperature',nf(p[6]-273)+' °C',{sub:'Worked out from its star\'s light, without an atmosphere'}),row('Found',String(p[7]),{sub:p[8]})),P('The size, distance and year are measured. Nobody has seen its surface, so the colours are a guess, and so are where it is on its orbit and which way the orbit tilts.','note'),sources(['exo'])]},
 async country({name,inline}){
  const c=Clist.find(x=>x.name===name),head=[!inline&&back('All countries'),el('h2',{},name)];
  if(!c?.iso)return[...head,U('No figures'),P('The World Bank publishes nothing separate for this place. That is a gap in the source, not a zero.'),sources(['wdi'])];
  const ds=await Promise.all(MONEY.map(m=>Feeds.wdi(m))),[fx,pr,nat,rd]=await Promise.all([Feeds.fx().catch(()=>null),Feeds.press().catch(()=>null),Feeds.nation(c.iso).catch(()=>null),Feeds.reads(c.iso).catch(()=>null)]);Feeds.log.wdi={ok:true,saved:1};
  const l=MONEY.map((m,i)=>{const r=ds[i].v[c.iso];if(!r)return;let j=r.length-1;while(j>=0&&r[j]==null)j--;if(j<0)return;const all=Object.entries(ds[i].v).filter(([k])=>C[k]).map(([,v])=>v[j]).filter(v=>v!=null),rank=all.filter(v=>v>r[j]).length+1,y=ds[i].years[j];
   return row(SHORT[m],fmt(r[j],title(m)),{sub:`${y}. ${ord(rank)} highest of ${all.length}`,spark:r.slice(-25),pressed:S.metric===m,on:()=>{S.metric=m;S.year=y;paintWorld().then(refresh)}})}).filter(Boolean);
  const cur=CUR[c.iso],arts=[];for(const p of pr?.posts||[])for(const t of p.citations)if(t.market===c.iso&&arts.length<40&&/^https?:/.test(t.url))arts.push([t,p]);arts.sort((a,b)=>b[0].seenAt-a[0].seenAt);
  return[...head,cur&&fx?.[cur]?P(`1 US dollar buys ${fx[cur]>=100?nf(fx[cur]):fx[cur].toFixed(2)} ${cur} today.`):null,...latest(nat),H(inline?'The whole country, by year':'By year',ONE),rows(l),P('Lines run up to 25 years. Ranks compare the same year.','note'),...allOf(nat),
   rd?.length&&H('Most read on Wikipedia'),rd?.length&&rows(rd.map(a=>el('li',{},el('a',{class:'row',href:`https://${a.project}.org/wiki/${encodeURIComponent(a.article)}`,target:'_blank',rel:'noopener'},el('span',{class:'n'},a.article.replace(/_/g,' '),el('small',{},a.project.split('.')[0]+'.wikipedia')),el('b',{},big(a.views_ceil)))))),
   arts.length&&H('What its press is quoting from X'),arts.length&&rows(arts.slice(0,4).map(([t,p])=>el('li',{},el('a',{class:'row',href:t.url,target:'_blank',rel:'noopener'},el('span',{class:'n'},t.title,el('small',{},`${t.domain}, citing @${p.author}`)))))),
   !inline&&el('button',{class:'go',on:()=>{S.pick=null;fly(c.at,Math.min(5600,Math.max(900,Math.sqrt(c.area)*130)))}},'Go down to its regions'),sources(['fresh','wdi','fx','press','reads'])];
 },
 async state({name,country}){
  const st=Slist.find(s=>s.name===name&&s.country===country),head=[back(country),el('h2',{},name),P(st?.kind||'','sub')],down=el('button',{class:'go',on:()=>{S.pick=null;fly(st.at,Math.min(560,Math.max(120,Math.sqrt(st.area)*45)))}},'Go down to the sky over it');
  if(country==='Canada'&&PROV[name]){const d=(await provinces()),x=d[name],q=d.Canada,f=v=>v?.toFixed(1)+'%';
   return[...head,rows(row('Unemployment',f(x.jobless),{sub:`${month(x.jd)}. Canada ${f(q.jobless)}`,spark:x.js}),x.gdp&&row('Output per person','$'+nf(x.gdp),{sub:`${x.gd}. Canada $${nf(q.gdp)}`}),row('Prices over a year',f(x.cpi),{sub:`${month(x.cd)}. Canada ${f(q.cpi)}`}),row('Population',nf(x.pop),{sub:`${month(x.pd)}. ${x.grow>=0?'Up':'Down'} ${Math.abs(x.grow).toFixed(1)}% in a year`,spark:x.ps})),el('p'),down,sources(['statcan'])]}
  if(country==='United States of America'){
   US||=await Feeds.data('us/states.json');const r=US.states[name];if(r){
    const fips={Alabama:'01',Alaska:'02',Arizona:'04',Arkansas:'05',California:'06',Colorado:'08',Connecticut:'09',Delaware:'10','District of Columbia':'11',Florida:'12',Georgia:'13',Hawaii:'15',Idaho:'16',Illinois:'17',Indiana:'18',Iowa:'19',Kansas:'20',Kentucky:'21',Louisiana:'22',Maine:'23',Maryland:'24',Massachusetts:'25',Michigan:'26',Minnesota:'27',Mississippi:'28',Missouri:'29',Montana:'30',Nebraska:'31',Nevada:'32','New Hampshire':'33','New Jersey':'34','New Mexico':'35','New York':'36','North Carolina':'37','North Dakota':'38',Ohio:'39',Oklahoma:'40',Oregon:'41',Pennsylvania:'42','Rhode Island':'44','South Carolina':'45','South Dakota':'46',Tennessee:'47',Texas:'48',Utah:'49',Vermont:'50',Virginia:'51',Washington:'53','West Virginia':'54',Wisconsin:'55',Wyoming:'56'}[name];
    const u=fips&&await Feeds.bls(fips).catch(()=>null),nat={};let nt=0;for(const s in US.states)for(const k in US.states[s]){const v=US.states[s][k][0]||0;nat[k]=(nat[k]||0)+v;nt+=v}
    const lq=Object.keys(r).filter(k=>r[k][0]>=1000&&nat[k]).map(k=>[k,usShare(r,k)/(nat[k]/nt)]).sort((a,b)=>b[1]-a[1]).slice(0,8);
    return[...head,u&&rows(row('Unemployment',u[0].value+'%',{sub:`${u[0].periodName} ${u[0].year}`,spark:u.filter(x=>/M(0|1[0-2])/.test(x.period)&&+x.value).reverse().map(x=>+x.value)})),H('Does more than the rest of the country',ONE),
     rows(lq.map(([k,v])=>row(US.titles[k],v.toFixed(1)+'×',{sub:nf(r[k][0])+' jobs',pressed:S.ind===k,on:()=>{S.ind=k;paintStates().then(refresh)}}))),P('Share of private jobs here against the national share, 2024. Only industries with 1,000+ jobs here.','note'),down,sources(['qcew','bls'])]}
  }
  const known=await Region.card(name,country);const w=await Feeds.wiki(name).catch(()=>null),ok=w&&w.type==='standard'&&w.coordinates&&Math.abs(w.coordinates.lat-st.at[1])<6;
  return[...head,ok?P(w.extract):!known.length&&P('Nobody publishes figures for this region that we can find.'),...known,ok&&link('Read more on Wikipedia',w.content_urls.desktop.page),el('p'),down,sources(['regions','wiki','geo'])];
 },
 sat({s}){const i=Sats.geo(s),mins=2*Math.PI/s.rec.no,g=Sats.GROUPS.find(x=>x[0]===s.k);if(!i)return[back(),el('h2',{},s.name),P('Its published orbit is too old to place.')];
  setTimeout(()=>{if(S.pick?.s===s)refresh()},3000);
  return[back(),el('h2',{},s.name),P(g[1],'sub'),rows(row('Height',nf(i.km)+' km'),row('Speed',nf(i.v*3600)+' km/h'),row('One trip around',mins<200?nf(mins)+' min':(mins/60).toFixed(1)+' h'),row('Over',over(i.lon,i.lat))),P(`The line is its next full trip. Orbit data from ${ago(Date.parse(s.epoch+'Z'))}.`,'note'),sources(['sats'])]},
 plane({a}){const k=a.tr,n=Reel.on&&Reel.where(k,Reel.t),L=k.T.length-1,hi=Math.max(...k.AL);
  return[back(),el('h2',{},k.flight||k.id.toUpperCase()),P(k.type?'Aircraft type '+k.type:'','sub'),
   rows(row('In this recording',`${Reel.time(k.T[0])} to ${Reel.time(k.T[L])}`,{sub:Reel.day()}),n?row('Height',nf(n.alt)+' ft',{sub:`${nf(n.alt*.3048)} m at ${Reel.time(Reel.t)}`,spark:k.AL}):row('Height','',{sub:'Out of range at '+Reel.time(Reel.t)}),n&&row('Speed',nf(n.kmh)+' km/h',{sub:'Worked out from its last two positions'}),row('Highest seen',nf(hi)+' ft')),
   !n&&el('button',{class:'go',on:()=>{Reel.t=k.T[0]+1;S.force=1;refresh()}},'Jump to when it shows up'),
   n&&el('button',{class:'go',on:()=>fly([n.lon,n.lat],Math.max(18,n.alt*.0003048*2.2),{pitch:55,bearing:n.trk})},'Go to it'),
   P('The line behind it is every position recorded so far.','note'),sources(['planes'])]},
 quake({q}){return[back(),el('h2',{},'Magnitude '+q.m.toFixed(1)),P(q.place,'sub'),rows(row('When',ago(q.t)),row('Depth',nf(q.km)+' km')),link('USGS event page',q.url),sources(['quakes'])]},
 event({e}){return[back(),el('h2',{},e.title),P(e.kind,'sub'),rows(row('Last update',ago(e.t)),e.mag&&row(e.cat==='severeStorms'?'Wind':'Size',e.mag+' '+e.unit)),e.url&&link('Source report',e.url),sources(['events'])]},
 hood({p}){const ys=Array.from({length:12},(_,i)=>2014+i),city=k=>Hoods.features.reduce((a,f)=>a+(f.properties[k+'_2025']||0),0)/Hoods.features.reduce((a,f)=>a+f.properties.POPULATION_2025,0)*1e5;
  return[back('All neighbourhoods'),el('h2',{},p.AREA_NAME),P(`${nf(p.POPULATION_2025)} residents. Neighbourhood ${p.HOOD_ID}.`,'sub'),H('Crime reports, 2025',ONE),rows(Feeds.KINDS.map(k=>row(CR[k],nf(p[k+'_2025']),{sub:`${nf(p[k+'_RATE_2025'])} per 100k, city ${nf(city(k))}`,spark:ys.map(y=>p[k+'_'+y]),pressed:!S.am&&S.crime===k,on:()=>{S.crime=k;S.am=null;hoods().then(refresh)}}))),P('Pick any figure to colour the whole map by it. Lines run 2014 to 2025.','note'),...Atlas.hood(p),sources(['hoods','atlas'])]},
 ttc({v}){const n=LIVE.ttc.find(x=>x.id===v.id)||v;return[back(),el('h2',{},'Route '+n.route),P('Vehicle '+n.id,'sub'),rows(row('Speed',nf(n.kmh)+' km/h'),row('Last report',ago(n.at)),row('On this route now',LIVE.ttc.filter(x=>x.route===n.route).length)),sources(['ttc'])]},
 bike({s}){return[back(),el('h2',{},s.name),rows(row('Bikes free',s.n),row('Empty docks',s.docks)),sources(['bikes'])]},
 call({s}){return[back(),el('h2',{},cap(s.what.toLowerCase())),P(s.where.split(' - ').map(x=>x.toLowerCase().replace(/\b\w/g,m=>m.toUpperCase())).join(' at '),'sub'),rows(row('Reported',ago(s.t))),P('This is what the caller reported. It has not been confirmed.','note'),sources(['calls'])]},
 async wiki({w}){const d=await Feeds.wiki(w.title);return[back(),el('h2',{},w.title),P(cap(w.desc),'sub'),d.thumbnail&&el('img',{src:d.thumbnail.source,alt:w.title,style:'width:100%;border-radius:6px;margin-bottom:12px'}),P(d.extract),link('Read more on Wikipedia',d.content_urls.desktop.page),sources(['wiki'])]}
};
/* oil, food, the air: one line each for the whole world */
function globe(d){const g=d?.world;if(!g)return[];const f=(x,u)=>u==='$'?'$'+nf(x,x<100?2:0):nf(x,x<10?2:x<1000?1:0),when=(y,m,n)=>{const t=y*12+m-1+n-1;return new Date(Math.floor(t/12),t%12,15).toLocaleDateString('en-CA',{month:'short',year:'numeric'})};return[H('World prices and climate'),rows(Object.values(g).map(([n,u,y,m,v])=>{const a=v.at(-13),x=v.at(-1),c=a&&!/temperature/i.test(n)?(x/a-1)*100:null;return row(n,f(x,u),{sub:when(y,m,v.length)+(c==null?'':`, ${c>0?'+':'−'}${nf(Math.abs(c),Math.abs(c)<10?1:0)}% a year`),spark:v})}))]}
/* one country: its newest monthly figures, then everything the World Bank has on it */
const useMetric=(m,y)=>{S.metric=m;S.year=y??null;S.force=1;paintWorld().then(()=>{Time.sync();refresh()})};
function latest(d){if(!d)return[];const l=Object.keys(d.ix.m).filter(k=>d.s[k]).map(k=>{const m=d.ix.m[k],[y,mo,v]=d.s[k],i=v.findLastIndex(x=>x!=null),t=y*12+mo-1+i*m.m,x=v[i],when=m.m===12?String(Math.floor(t/12)):new Date(Math.floor(t/12),t%12,15).toLocaleDateString('en-CA',{month:'short',year:'numeric'});
  return row(m.n,m.u==='$'?fmt(x,'US$'):m.u==='%'?x.toFixed(1)+'%':nf(x,Math.abs(x)<10?2:Math.abs(x)<1000?1:0),{sub:when,spark:v,pressed:S.metric==='F.'+k,on:()=>useMetric('F.'+k)})});return l.length?[H('Newest figures',ONE),rows(l)]:[]}
function allOf(d){if(!d?.w.length||!wdiIndex.length)return[];const by=new Map(wdiIndex.map(x=>[x[0],x])),l=d.w.map(w=>[by.get(d.ix.codes[w[0]]),...w.slice(1)]).filter(x=>x[0]),g={};for(const x of l)(g[x[0][2]]||=[]).push(x);
 const line=([x,y,v,r,n])=>row(x[1].replace(/ \((% of [^)]*|%|current US\$|US\$)\)/,(m,u)=>/^% of/.test(u)?', '+u:''),fmt(v,x[1]),{sub:`${y}. ${r>n/2?ord(n-r+1)+' lowest':ord(r)+' highest'} of ${n}`,pressed:S.metric===x[0],on:()=>useMetric(x[0],y)});
 const f=el('input',{type:'search',class:'find',placeholder:`Find one of ${nf(l.length)}`,'aria-label':'Find a figure for this country','data-k':'natq',autocomplete:'off'}),box=el('div');f.value=S.natq||'';
 const fill=()=>{const q=(S.natq||'').toLowerCase().split(/\s+/).filter(Boolean);if(q.length){const m=l.filter(x=>q.every(w=>x[0][1].toLowerCase().includes(w)));return box.replaceChildren(m.length?rows(m.slice(0,60).map(line)):U('Nothing by that name'))}
  box.replaceChildren(...Object.keys(g).sort().map(k=>{const t=el('details',{class:'files',...(S['nt'+k]?{open:''}:{})},el('summary',{},k,el('small',{},g[k].length))),put=()=>{if(t.children.length<2)t.append(rows(g[k].map(line)))};if(S['nt'+k])put();t.ontoggle=()=>{S['nt'+k]=t.open;if(t.open)put()};return t}))};
 f.oninput=()=>{S.natq=f.value;fill()};fill();return[H('Everything on file',ONE),f,box]}
const ord=n=>n+(n%100>10&&n%100<14?'th':['th','st','nd','rd'][n%10]||'th');

/* ---- where am I ---- */
const mid=()=>map.project(map.getCenter());
function nearCity([x,y],km){let b=null,bs=1/0;for(const c of Places){if(Math.abs(c[1]-y)>12)continue;const d=Math.hypot((c[0]-x)*Math.cos(y*D2R),c[1]-y)*111;if(d<km){const s=d+c[3]*km/40;if(s<bs){bs=s;b=c}}}return b}
function visibleTowns(n){const r=[];for(const c of Places){const p=Sky.at(c[0],c[1]);if(p&&p[0]>LEFT()+10&&p[0]<innerWidth-RIGHT()-10&&p[1]>40&&p[1]<innerHeight*(wide()?1:.5)-20)r.push(c);if(r.length>=n)break}return r}
const inside=(pt,g)=>{let ok=false;for(const poly of g.type==='Polygon'?[g.coordinates]:g.coordinates){let i=false;for(const r of poly)for(let a=0,b=r.length-1;a<r.length;b=a++){const[x1,y1]=r[a],[x2,y2]=r[b];if((y1>pt[1])!==(y2>pt[1])&&pt[0]<(x2-x1)*(pt[1]-y1)/(y2-y1)+x1)i=!i}if(i)ok=true}return ok};
function over(x,y){const n=CF.find(f=>{const b=boxed(f);return x>=b[0]&&x<=b[2]&&y>=b[1]&&y<=b[3]&&inside([x,y],f.geometry)})?.properties.name;return n?n:x<-70&&y<60&&y>-60||x>150?'the Pacific':x<20&&y>-60&&y<66?'the Atlantic or nearby seas':y<=-60?'the Southern Ocean':y>=66?'the Arctic':'the Indian Ocean or nearby seas'}
let CF=[];
const shown=(pt,l)=>{try{const p=map.project(pt),e=map.getCanvas();return p.x<0||p.y<0||p.x>e.clientWidth||p.y>e.clientHeight?null:map.queryRenderedFeatures(p,{layers:[l]})[0]?.properties}catch{return null}};
const boxed=f=>{if(f.box)return f.box;const b=[180,90,-180,-90];for(const y of f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates)for(const[u,v]of y[0]){b[0]=Math.min(b[0],u);b[1]=Math.min(b[1],v);b[2]=Math.max(b[2],u);b[3]=Math.max(b[3],v)}return f.box=b};
const landAt=pt=>{const n=map.getZoom()>3.3&&shown(pt,'land')?.name;return n||CF.find(f=>{const b=boxed(f);return pt[0]>=b[0]&&pt[0]<=b[2]&&pt[1]>=b[1]&&pt[1]<=b[3]&&inside(pt,f.geometry)})?.properties.name||null};
function locate(){
 const c=map.getCenter(),pt=[c.lng,c.lat],z=map.getZoom();const here=S.home&&CF.some(f=>{if(f.properties.name!==S.home)return false;const b=boxed(f);return pt[0]>=b[0]-.3&&pt[0]<=b[2]+.3&&pt[1]>=b[1]-.3&&pt[1]<=b[3]+.3});let h=z>9.6&&here?S.home:landAt(pt);
 if(!h&&S.b.id==='country'){const n={},m=mid(),r=Math.min(innerWidth,innerHeight)*.3;for(let i=0;i<24;i++){const t=i*Math.PI/6,k=i<12?r:r*.5,u=map.unproject([m.x+k*Math.cos(t),m.y+k*Math.sin(t)]),q=landAt([u.lng,u.lat]);if(q)n[q]=(n[q]||0)+1}h=Object.entries(n).sort((x,y)=>y[1]-x[1])[0]?.[0]||null}
 const v=h&&Slist.length&&z>3.3&&shown(pt,'state-hit'),s=v?Slist.find(q=>q.name===v.name&&q.country===v.country):null;
 if(h!==S.home){S.home=h;paintStates()}S.homeState=s||null;if(s&&S.km<900)loadLocal();
}

/* ---- picking ---- */
function pick(o,go=true){
 S.pick=o;S.force=1;
 if(o.kind==='country'){const c=Clist.find(x=>x.name===o.name);if(go&&c&&S.b.id!=='country')fly(c.at,Math.min(16000,Math.max(6600,Math.sqrt(c.area)*430)))}
 if(o.kind==='quake'&&go)fly(o.q.at,Math.max(6000,S.km));
 if(o.kind==='event'&&go)fly(o.e.at,6500);
 render();deskFor();$('#panel').classList.remove('shut');
}
map.on('click',e=>{
 const o=Sky.near(e.point.x,e.point.y,innerWidth<820?10:5);
 if(o){if(o.kind==='town'){S.pick=null;fly([o.c[0],o.c[1]],42)}else pick(o,false);return}
 const at=['city','street'].includes(S.b.id)&&Atlas.at(e.point);if(at)return pick(at,false);
 const q=l=>map.getLayer(l)&&map.queryRenderedFeatures(e.point,{layers:[l]})[0]?.properties;
 const b=S.b.id;
 if(b==='street'||b==='city'&&map.getZoom()>=14){const at=[e.lngLat.lng,e.lngLat.lat],n=sight([e.point.x,e.point.y],at);if(n)pickBuilding(n,at);else if(b==='street')pickSpot(at,14,!inToronto());if(n||b==='street')return}
 if(b==='city'){const h=ON.hoods&&q('hood-fill');if(h)pick({kind:'hood',p:h})}
 else if(b==='country'||b==='sky'){const f=q('state-hit');if(f)pick({kind:'state',name:f.name,country:f.country})}
 else if(b==='world'||b==='orbit'){const c=q(map.getZoom()<3.3?'land-far':'land');if(c)pick({kind:'country',name:c.name},b==='orbit')}
});
const tip=$('#tip');
const hover=e=>{
 const o=Sky.near(e.point.x,e.point.y);let a='',b='',o2;
 if(o)[a,b]={sat:()=>[o.s.name,Sats.GROUPS.find(x=>x[0]===o.s.k)[1]],plane:()=>[o.a.flight||o.a.id.toUpperCase(),nf(o.a.alt)+' ft at '+Reel.time(Reel.t)],quake:()=>['Magnitude '+o.q.m.toFixed(1),o.q.place],event:()=>[o.e.title,o.e.kind],ttc:()=>['Route '+o.v.route,nf(o.v.kmh)+' km/h'],bike:()=>[o.s.name,o.s.n+' bikes'],call:()=>[cap(o.s.what.toLowerCase()),ago(o.s.t)],wiki:()=>[o.w.title,cap(o.w.desc)],town:()=>[o.c[2],'Click to go down'],body:()=>[o.name,''],craft:()=>[o.name,'Spacecraft'],star:()=>[o.s.title,nf(Math.hypot(o.s[0],o.s[1],o.s[2]),1)+' light years away'],xp:()=>[o.s.title+' '+o.p[0],Space.kind(o.p)[0]],spot:()=>Spots.say(o.k,o.i),rock:()=>[o.r[0]||'Asteroid',o.r[9]?o.r[9]+' km across':'']}[o.kind]();
 else if(!Space.on){const q=l=>map.getLayer(l)&&map.queryRenderedFeatures(e.point,{layers:[l]})[0]?.properties,id=S.b.id;
  if(id==='world'){const c=q(map.getZoom()<3.3?'land-far':'land');if(c){a=c.name;const d=S.metric&&W0;if(d&&c.iso)b=fmt(d.v[c.iso]?.[d.years.indexOf(S.year)],title(S.metric))}}
  else if(id==='country'){const s=q('state-hit');if(s){a=s.name;b=s.country==='Canada'&&provData?.[s.name]?.[S.pm]!=null?PM[S.pm][0]+' '+(PM[S.pm][1]==='$'?'$'+nf(provData[s.name][S.pm]):provData[s.name][S.pm].toFixed(1)+'%'):s.kind}}
  else if(id==='sky'){const s=q('local-fill');if(s){a=s.name;b=s.kind}}
  else if((id==='city'||id==='street')&&(o2=Atlas.at(e.point))){a=o2.kind==='tree'?cap(o2.n):o2.r[2];b=o2.kind==='tree'?'Street tree':o2.r[3]}
  else if(id==='city'&&ON.hoods){const h=q('hood-fill');if(h&&S.am&&Atlas.ix)[a,b]=Atlas.label(h);else if(h){a=h.AREA_NAME;b=`${CR[S.crime]}: ${nf(h[S.crime+'_RATE_'+S.crimeYear])} per 100,000`}}}
 document.body.style.cursor=map.getCanvas().style.cursor=o||a?'pointer':'';
 tip.hidden=!a;if(a){tip.replaceChildren(a,b?el('small',{},b):'');tip.style.left=Math.min(e.point.x+14,innerWidth-RIGHT()-280)+'px';tip.style.top=e.point.y+14+'px'}
};
map.on('mousemove',hover);
map.on('mouseout',()=>tip.hidden=true);
let W0=null;const pw=paintWorld;paintWorld=async()=>W0=await pw();

/* ---- layers bar ---- */
function bar(){
 const TO=inToronto(),b=S.b.id,flat=!Space.on&&['world','country','sky','orbit'].includes(b),chip=([k,n,c])=>el('button',{role:'checkbox','aria-checked':String(!!ON[k]),'data-k':'l:'+k,on:e=>{if(k==='bikes')S.bikeSet=1;ON[k]=ON[k]?0:1;e.currentTarget.setAttribute('aria-checked',String(!!ON[k]));S.force=1;redraw();feeds().then(refresh)}},mark(c),n),L=LAYERS[b].filter(l=>(!l[3]||TO)&&!(TO&&b==='city'&&l[0][1]===':')),live=L.filter(l=>l[0][1]!==':'),put=L.filter(l=>l[0][1]===':');
 const pic=flat&&(()=>{const x=el('select',{'aria-label':'Satellite picture','data-on':S.sat?1:null,'data-k':'sat'},GIBS.map(([v,t])=>el('option',{value:v},t)));x.value=S.sat;x.onchange=()=>{skyPic(x.value);bar()};return x})();
 const foc=layersBox.contains(document.activeElement)&&document.activeElement.dataset.k;
 layersBox.replaceChildren(...[H('Show on the map',ANY),el('div',{class:'stack'},live.map(chip),TO&&b==='street'&&window.Atlas?Atlas.chips():null,put.map(chip)),pic&&H('Satellite picture',ONE),pic].filter(Boolean));
 if(foc)layersBox.querySelector(`[data-k="${CSS.escape(foc)}"]`)?.focus({preventScroll:true});
}
/* Provinces are the heaviest file here, so they wait until you are low enough to see them. */
let loadStates=()=>{};
/* ---- one number drives the page ---- */
let was='';
let zWas=9;
function onMove(){
 if(!Space.on){const z=map.getZoom();if((z<-1.9||height()>EXIT)&&z<zWas&&window.ready){zWas=z;return Space.enter()}zWas=z}
 const km=S.km=Space.on?Space.H:height(),b=Space.on&&Space.focus!=='auto'?Space.home():band(km);
 document.body.classList.toggle('day',!Space.on&&map.getZoom()>6.2);
 $('#credit').textContent=(Space.on?'Dots are enlarged, distances are real':km>6000||S.sat?'Imagery NASA':km<70?'© OpenStreetMap contributors, OpenFreeMap':'');
 if(km<22000)loadStates();
 if(b!==S.b||!was){S.b=b;was=b.id;if(S.pick&&!((S.pick.kind==='country'&&['world','orbit','country'].includes(b.id))||['plane','sat','body','craft','star','rock','xp'].includes(S.pick.kind)&&(Space.on||S.pick.kind==='plane'||S.pick.kind==='sat')||['bldg','atlas','tree'].includes(S.pick.kind)&&['street','city'].includes(b.id)||S.pick.kind==='spot'))S.pick=null;
  bar();if(!map.isMoving())settle()}
}
let sT=0;const settle=()=>{clearTimeout(sT);sT=setTimeout(()=>{if(!Space.on)locate();bar();feeds();refresh();Time.sync();deskFor();if(!Space.on&&['country','sky'].includes(S.b.id)&&S.home&&(S.rm||!PAINTED[S.home]))(S.rm?Region.paint():Region.start()).then(refresh).catch(()=>{});Atlas.settle(!Space.on&&inToronto()&&['city','street'].includes(S.b.id));const c=Space.on?Space.under():map.getCenter();history.replaceState(null,'','#'+[c.lat.toFixed(4),c.lng.toFixed(4),(S.km||1).toPrecision(3)].join(','))},160)};
map.on('move',onMove);map.on('move',redraw);map.on('resize',redraw);map.on('moveend',()=>{if(S.auto)return;settle();if(timers.bikes&&S.bikeAt){const c=map.getCenter();if(Math.hypot(c.lng-S.bikeAt[0],c.lat-S.bikeAt[1])>.2)getBikes()}});
addEventListener('feed',refresh);

/* ---- the ride down ---- */
let riding=false;
const FALL={Toronto:[-79.3815,43.6475,-18],'New York':[-74.0095,40.7085,28],Chicago:[-87.6300,41.8810,0],London:[-0.0815,51.5135,20],Paris:[2.2375,48.8915,-40],Frankfurt:[8.6720,50.1120,10],Dubai:[55.2744,25.1972,30],'Hong Kong':[114.1580,22.2830,-150],Tokyo:[139.6925,35.6895,20],Singapore:[103.8515,1.2830,-30],'São Paulo':[-46.6560,-23.5610,30],Sydney:[151.2080,-33.8640,0]};
async function descend(name='Toronto'){
 const [x,y,turn]=FALL[name],T=[x,y];S.pick=null;ON.stations=1;riding=true;const mine=S.ride=(S.ride||0)+1,go=()=>riding&&mine===S.ride;
 const cancel=()=>{riding=false};for(const ev of ['mousedown','wheel','touchstart'])addEventListener(ev,cancel,{once:true,passive:true});
 for(const [km,c,ms,wait,b] of [[14000,[x-4,Math.max(-55,Math.min(55,y))],3000,3600,0],[2600,[x-3,y+2],3200,3600,0],[230,T,3400,3800,0],[44,[x,y+.03],3400,4200,0],[1.5,T,4400,0,turn]]){if(!go())break;await fly(c,km,{ms,bearing:b});if(wait)await new Promise(r=>setTimeout(r,wait))}
 if(mine===S.ride)riding=false;
}

/* ---- search ---- */
async function spaceTo(kind,x){const n=kind==='star'?x[5]:x;Space.load();if(kind==='star'&&Space.on&&Space.H>1e12)return Space.go(x);await rise(kind==='star'?2.4e14:n==='Moon'?1.7e6:kind==='craft'||['Uranus','Neptune','Pluto','Saturn','Jupiter'].includes(n)?2.2e10:7e8);kind==='star'?Space.go(x):pick({kind,name:x},false)}
const q=$('#q'),hits=$('#hits');let qT=0;
q.oninput=()=>{clearTimeout(qT);const v=q.value.trim();if(v.length<2){hits.hidden=true;return}qT=setTimeout(async()=>{
 const n=v.toLowerCase(),a=Clist.filter(c=>c.name.toLowerCase().includes(n)).slice(0,3).map(c=>[c.name,'Country',()=>pick({kind:'country',name:c.name})]);
 const s=Slist.filter(c=>c.name.toLowerCase().startsWith(n)).slice(0,2).map(c=>[c.name,`${c.kind}, ${c.country}`,()=>{fly(c.at,Math.min(3000,Math.max(300,Math.sqrt(c.area)*150)));}]);
 const r=await Feeds.find(v).catch(()=>[]);if(q.value.trim()!==v)return;
 const d=[...['Sun','Moon','Mercury','Venus','Mars','Jupiter','Saturn','Uranus','Neptune','Pluto'].filter(b=>b.toLowerCase().startsWith(n)).map(b=>[b,'Solar system',()=>spaceTo('body',b)]),...Object.keys(Space.craft).filter(b=>b.toLowerCase().includes(n)).slice(0,2).map(b=>[b,'Spacecraft',()=>spaceTo('craft',b)]),...Space.stars.filter(x=>x[5]?.toLowerCase().startsWith(n)||x.host?.toLowerCase().startsWith(n)).sort((a,b)=>a.title.length-b.title.length).slice(0,3).map(x=>[x.title,x.sys?`Star, ${x.sys.length} known planet${x.sys.length>1?'s':''}`:'Star',()=>spaceTo('star',x)]),
  ...Atlas.find(n),...Object.entries(CR).filter(([,t])=>t.toLowerCase().includes(n)).map(([k,t])=>[t,'Toronto, by neighbourhood',()=>{S.crime=k;S.am=null;hoods();fly([-79.385,43.7],42)}]),...(/^(rent|hous|apart)/.test(n)?[['Average rent','Toronto, in Money',()=>fly([-79.385,43.7],42)]]:[]),...Object.entries(PM).filter(([,t])=>t[0].toLowerCase().includes(n)).map(([k,t])=>[t[0],'Canada, by province',()=>{S.pm=k;fly([-92,56],3900);paintStates()}]),...wdiIndex.filter(x=>x[1].toLowerCase().includes(n)).slice(0,3).map(x=>[x[1],'World, by country',()=>{S.metric=x[0];S.year=null;fly([-30,25],13000).then(refresh)}])].slice(0,7);
 const l=[...d,...a,...s,...r.map(x=>[x.name,[x.admin1,x.country].filter(Boolean).join(', '),()=>fly([x.longitude,x.latitude],/^PPLX/.test(x.feature_code)?3:42)])].slice(0,9);
 hits.replaceChildren(...l.map(([t,u,go])=>el('li',{},el('button',{type:'button',on:()=>{hits.hidden=true;q.value=t;S.pick=null;go()}},t,el('small',{},u)))));hits.hidden=!l.length},250)};
$('#search').onsubmit=async e=>{e.preventDefault();const v=q.value.trim();if(/^\d+\s+\S/.test(v)){const near=S.b.id==='street'||S.b.id==='city',r=await Feeds.address(v,near&&!inToronto()?map.getCenter():{lat:43.7,lng:-79.38}).catch(()=>[]);if(r[0]){hits.hidden=true;return openBuilding([+r[0].lon,+r[0].lat])}}hits.querySelector('button')?.click()};
document.addEventListener('click',e=>{if(!e.target.closest('#search'))hits.hidden=true});
$('#fold').onclick=e=>{const s=$('#panel').classList.toggle('shut');e.target.textContent=s?'Show panel':'Hide panel';e.target.setAttribute('aria-expanded',String(!s))};

/* ---- start ---- */
map.on('load',async()=>{
 const [cj,ix,pl]=await Promise.all([Shapes.load('countries-far'),[],[]]);map.getSource('far').setData(cj);
 CF=cj.features.filter(f=>!f.properties.lake);Clist=CF.map(f=>f.properties).sort((a,b)=>b.area-a.area);for(const c of Clist)if(c.iso)C[c.iso]=c;Feeds.catalogue().then(c=>{Feeds.cat=c;wdiIndex=c.list;refresh()}).catch(()=>{});Feeds.log.geo={ok:true,saved:1};
 const h=location.hash.slice(1).split(',').map(Number);
 const up=h.length===3&&h.every(Number.isFinite)&&h[2]>EXIT;map.jumpTo(up?{center:[h[1],Math.max(-80,Math.min(80,h[0]))],zoom:-1.8,padding:pad()}:h.length===3&&h.every(Number.isFinite)?{center:[h[1],h[0]],zoom:zoomFor(h[2],h[0]),pitch:h[2]<3?52:h[2]<70?28:0,padding:pad()}:{center:[-60,28],zoom:zoomFor(48000,28),padding:pad()});
 if(up){Space.enter();Space.H=Math.min(Space.top,h[2]);Space.el=h[0]*D2R}
 onMove();requestAnimationFrame(frame);
 loadStates=()=>{loadStates=()=>{};
  const near=map.getSource('countries'),st=map.getSource('states');
  Pack.points('data/places.bin',['n','n','n','t']).then(([x,y,z,n])=>{Places=n.map((t,i)=>[x[i]/1000,y[i]/1000,t,z[i]/10]);redraw();refresh()});
  S.fresh=1;map.on('idle',()=>{if(S.fresh&&Slist.length&&map.isSourceLoaded('countries')&&map.isSourceLoaded('states')){S.fresh=0;settle()}});
  Shapes.load('countries').then(c=>near.setData(c));
  Shapes.load('states').then(c=>{st.setData(c);Slist=c.features.map(f=>f.properties).sort((a,b)=>b.area-a.area);ready2();locate();refresh()})};
 setTimeout(()=>(window.requestIdleCallback||setTimeout)(()=>loadStates()),12000); // fetched and cut up off the main thread, before you need it
 if(height()<9000)loadStates();
 paintWorld().catch(()=>{});window.ready=true;Time.sync();if(!S.desk)desk(0);startDesk();
});
map.on('error',()=>{});
Object.assign(window,{map,S,ON,LIVE,Sats,Feeds,fly,pick});
