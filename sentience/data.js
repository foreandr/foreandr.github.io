/* Unpacks the small binary files collector/pack.py writes, and loads what they hold only when it is needed. */
const WORLD='https://raw.githubusercontent.com/foreandr/foreandr.github.io/world-data/';
const NATION=WORLD.replace('world-data','country-data'); // monthly figures from FRED and the IMF, collector/countries.py
const Pack=(()=>{
 const open=async u=>{const r=await fetch(u);if(!r.ok)throw Error(u);return new Uint8Array(await new Response(r.body.pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer())};
 const reader=(b,p=0)=>()=>{let x=0,m=1,c;do{c=b[p++];x+=(c&127)*m;m*=128}while(c>127);return x%2?-(x+1)/2:x/2};
 const word=(b,p,n)=>{let x=0;for(let i=n-1;i>=0;i--)x=x*256+b[p+i];return x};
 async function table(u){const b=await open(u),y0=word(b,0,2),n=word(b,2,2),k=word(b,4,2),go=reader(b,6+3*k),v={},E=[];
  for(let i=0;i<k;i++){const q=6+3*i,e=b[q+2]>127?b[q+2]-256:b[q+2],c=String.fromCharCode(b[q],b[q+1]),row=Array(n).fill(null);let left=go(),t=0,last=0;const m=10**Math.abs(e);
   while(left>0){t+=go();let r=go();left-=2+r;while(r--){last+=go();row[t++]=e<0?last/m:last*m}}v[c]=row}
  return{years:Array.from({length:n},(_,i)=>y0+i),v}}
 async function points(u,kinds){const b=await open(u),k=word(b,0,4),n=word(b,4,4);let p=8+4*k;return Array.from({length:k},(_,i)=>{const l=word(b,8+4*i,4),s=b.subarray(p,p+l);p+=l;if(kinds[i]==='t')return new TextDecoder().decode(s).split('\n');const go=reader(s),o=new Int32Array(n);let a=0;for(let j=0;j<n;j++)o[j]=a+=go();return o})}
  const json=async u=>JSON.parse(new TextDecoder().decode(await open(u)));
 return{open,json,reader,word,table,points};
})();
{const memo=new Map(),keep=(k,f)=>{if(!memo.has(k)){const p=f();memo.set(k,p);p.catch(()=>memo.delete(k))}return memo.get(k)},json=u=>fetch(WORLD+u).then(r=>{if(!r.ok)throw Error(u);return r.json()});
 Feeds.wdi=c=>keep('w'+c,()=>Pack.table((c.startsWith('F.')?NATION:WORLD)+'w/'+c+'.bin').then(d=>{Feeds.log.wdi={ok:true,saved:1};return d},e=>{Feeds.log.wdi={ok:false,at:Date.now()};throw e}));
 Feeds.fresh=()=>keep('fresh',()=>fetch(NATION+'index.json').then(r=>{if(!r.ok)throw Error('fresh');return r.json()}).then(d=>{Feeds.log.fresh={ok:true,at:Date.parse(d.made+'T12:00')};return d}));
 Feeds.catalogue=()=>keep('cat',()=>Promise.all([json('catalogue.json'),Feeds.fresh().catch(()=>null)]).then(([c,f])=>({...c,list:[...(f?.list||[]),...c.list]})));
 /* what a country read on Wikipedia, two days ago */
 Feeds.reads=iso=>keep('v'+iso,()=>{const d=new Date(Date.now()-2*864e5).toISOString().slice(0,10).replace(/-/g,'/');return fetch(`https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/${iso}/all-access/${d}`).then(r=>{if(!r.ok)throw Error('reads');return r.json()}).then(j=>{Feeds.log.reads={ok:true,at:Date.now()};return j.items[0].articles.filter(a=>!/^(Main_Page|[^:]+:|-$|Wikipedia)/.test(a.article)&&!/(^|_)(Main|Principal|Accueil|Hauptseite|Portada)/.test(a.article)).slice(0,8)})});
 Feeds.nation=iso=>keep('n'+iso,()=>Promise.all([Feeds.fresh(),Pack.json(NATION+'c/'+iso+'.bin')]).then(([ix,d])=>({ix,...d})));
 Feeds.regions=()=>keep('reg',()=>json('regions.json').then(d=>{Feeds.log.regions={ok:true,saved:1};return d}));
 Feeds.country=n=>keep('r'+n,()=>json('r/'+n.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')+'.json'));
 Feeds.layers=()=>keep('lay',()=>json('layers.json'));
 Object.assign(Feeds.src,{
  regions:['OECD regional database, The DHS Program and Wikidata','https://data-explorer.oecd.org/','Matched to the map by shape or name. Where a source only covers a larger area, the page says which. Survey years differ by country.'],
  fresh:['FRED, IMF, BIS, WHO and Our World in Data','https://fred.stlouisfed.org/','Monthly figures from the St. Louis Fed, the IMF and the Bank for International Settlements. Rights and corruption scores from V-Dem and Transparency International, conflict deaths from the Uppsala programme, disease counts from WHO, temperatures from Copernicus. Collected twice a week. Newest figures get revised.'],
  reads:['Wikimedia pageviews','https://wikimedia.org/api/rest_v1/','The most opened Wikipedia pages from each country, a day or two behind. Counts are rounded up to protect readers.'],
  skyfi:['adsb.fi, community flight tracking','https://adsb.fi/','An hour over the whole world, recorded once a day. Each aircraft is seen every eight minutes or so and the path between is worked out from its headings and speed. Few receivers over oceans, deserts and some countries.'],
  gibs:['NASA Global Imagery Browse Services','https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api','The newest picture NASA has for each layer, usually yesterday or today. Black gaps are where no satellite passed.'],
  mad:['Maddison Project Database 2023, via Our World in Data','https://ourworldindata.org/grapher/gdp-per-capita-maddison-project-database','Incomes since 1950 with inflation and price differences taken out. Reconstructed by historians, so early years are estimates. CC BY 4.0.']});
}
/* ---- places around the world, drawn from one small file per layer ---- */
const Spots=(()=>{
 const X={sets:{},on:new Set(),meta:{}},INK={power:'#ffd166',airports:'#9fd3ff',volcanoes:'#ff6b57',bigquakes:'#ff9d6b',heritage:'#ff9ec7',ports:'#7fd4c1',minerals:'#c79bff'},FUEL={Solar:'#ffd23f',Wind:'#9be7d8',Hydro:'#4aa8ff',Gas:'#c8b6a6',Coal:'#8d8d95',Oil:'#c27b5a',Nuclear:'#8cff66',Other:'#d0c9b4'};X.INK=INK;X.FUEL=FUEL;
 const G=3; // degrees per grid square
 X.load=async k=>{if(X.sets[k])return X.sets[k];return X.sets[k]=(async()=>{const m=(await Feeds.layers()).find(l=>l.k===k);X.meta[k]=m;const[x,y,z,n,d]=await Pack.points(WORLD+'p/'+k+'.bin',['n','n','n','t','t']),grid=new Map();for(let i=0;i<x.length;i++){const c=Math.floor(x[i]/1000/G)+','+Math.floor(y[i]/1000/G);(grid.get(c)||grid.set(c,[]).get(c)).push(i)}const s={k,m,x,y,z,n,d,grid,ok:1};X.sets[k]=s;Feeds.src['p_'+k]=[m.s,m.l,m.w||m.n];Feeds.log['p_'+k]={ok:true,saved:1};redraw();refresh();return s})().catch(e=>{delete X.sets[k];Feeds.log['p_'+k]={ok:false,at:Date.now()}})};
 const box=()=>{const c=map.getCenter(),r=Math.max(.4,(S.km||1e4)*1.1/111);return[c.lng,c.lat,Math.min(180,r*1.5/Math.max(.15,Math.cos(c.lat*D2R))),Math.min(90,r)]};
 /* everything of one kind near the middle of the view, biggest first */
 X.near=(k,limit=9)=>{const s=X.sets[k];if(!s?.ok)return[];const[a,b,rx,ry]=box(),o=[];for(let i=Math.floor((a-rx)/G);i<=Math.floor((a+rx)/G);i++)for(let j=Math.floor((b-ry)/G);j<=Math.floor((b+ry)/G);j++)for(const q of s.grid.get(((i*G+540)%360-180)/G+','+j)||[]){const p=Sky.at(s.x[q]/1000,s.y[q]/1000);if(p&&Sky.on(p)&&p[0]>LEFT()&&p[0]<innerWidth-RIGHT())o.push(q)}o.sort((p,q)=>s.z[q]-s.z[p]);o.total=o.length;return Object.assign(o.slice(0,limit),{total:o.length})};
 const color=(s,i)=>s.k==='power'?FUEL[s.d[i]]||FUEL.Other:INK[s.k];
 X.draw=(g,km)=>{for(const k of X.on){const s=X.sets[k];if(!s){X.load(k);continue}if(!s.ok)continue;
   const cap=k==='power'?(km>9000?1500:km>3500?600:km>1200?200:0):k==='airports'?(km>3500?3:0):k==='bigquakes'?(km>9000?75:km>4000?68:0):-1e9,[a,b,rx,ry]=box();g.strokeStyle='#06100fcc';g.lineWidth=.8;const all=km>5000;let named=0;
   const one=i=>{if(s.z[i]<cap&&k!=='volcanoes')return;const p=Sky.at(s.x[i]/1000,s.y[i]/1000);if(!Sky.on(p))return;g.fillStyle=color(s,i);const r=k==='power'?Math.max(1.4,Math.min(9,Math.sqrt(s.z[i])/(km>4000?14:7))):k==='bigquakes'?Math.max(1.2,1.75**(s.z[i]/10-5.6)):km>5000?1.9:km>1000?2.8:4;g.beginPath();
    if(k==='volcanoes'){g.moveTo(p[0],p[1]-r-1.6);g.lineTo(p[0]+r+1.2,p[1]+r);g.lineTo(p[0]-r-1.2,p[1]+r)}else if(k==='minerals'){g.moveTo(p[0],p[1]-r-1);g.lineTo(p[0]+r+1,p[1]);g.lineTo(p[0],p[1]+r+1);g.lineTo(p[0]-r-1,p[1])}else if(k==='heritage')g.rect(p[0]-r*.85,p[1]-r*.85,r*1.7,r*1.7);else g.arc(p[0],p[1],r,0,7);g.closePath();g.globalAlpha=k==='bigquakes'?.45:.88;g.fill();g.globalAlpha=1;if(km<3000)g.stroke();
    if(km<(k==='airports'?700:260)&&named<26&&k!=='bigquakes'&&Sky.text(k==='minerals'&&s.d[i]?s.d[i]+(s.n[i]?', '+s.n[i]:''):s.n[i],p[0]+r+5,p[1],{left:1,s:12,...(document.body.classList.contains('day')?{c:'#17302a',halo:'#f6f3e9dd'}:{})}))named++;Sky.spot(p,Math.max(4,r),{kind:'spot',k,i})};
   if(all||rx>170)for(let i=0;i<s.x.length;i++)one(i);else for(let i=Math.floor((a-rx)/G);i<=Math.floor((a+rx)/G);i++)for(let j=Math.floor((b-ry)/G);j<=Math.floor((b+ry)/G);j++)for(const q of s.grid.get(((i*G+540)%360-180)/G+','+j)||[])one(q)}};
 X.say=(k,i)=>{const s=X.sets[k],m=s.m;return[s.n[i]||s.d[i]||m.n,k==='power'?`${s.d[i]}, ${nf(s.z[i])} MW`:k==='airports'?s.d[i]:k==='volcanoes'?(s.z[i]>-99999?'Last erupted '+(s.z[i]<0?-s.z[i]+' BC':s.z[i]):s.d[i]):k==='bigquakes'?`Magnitude ${(s.z[i]/10).toFixed(1)}, ${s.d[i]}`:k==='heritage'?`${s.d[i]}, listed ${s.z[i]}`:s.d[i]]};
 return X;
})();
/* ---- borders: shared stretches stored once, joined back into shapes ---- */
const Shapes=(()=>{const memo={};return{load(n){return memo[n]||=Pack.open('data/'+n+'.bin').then(b=>{
  const W=i=>Pack.word(b,i*4,4),nA=W(0),nF=W(1),L=[W(2),W(3),W(4),W(5)];let p=28;const col=l=>{const r=Pack.reader(b,p);p+=l;return r},len=col(L[0]),dx=col(L[1]),dy=col(L[2]),sh=col(L[3]),meta=JSON.parse(new TextDecoder().decode(b.subarray(p))),arcs=Array(nA);let x=0,y=0;
  for(let i=0;i<nA;i++){const k=len(),a=Array(k);for(let j=0;j<k;j++)a[j]=[(x+=dx())/500,(y+=dy())/500];arcs[i]=a}
  const keys={states:['name','country','kind','at','area']}[n]||['name','iso','lake','at','area'],f=Array(nF);
  for(let i=0;i<nF;i++){const P=Array(sh());for(let q=0;q<P.length;q++){const R=Array(sh());for(let r=0;r<R.length;r++){const o=[];for(let k=sh();k--;){const id=sh(),a=id<0?arcs[~id].slice().reverse():arcs[id];for(let j=o.length?1:0;j<a.length;j++)o.push(a[j])}R[r]=o}P[q]=R}const m=meta[i],props={};keys.forEach((k,j)=>{if(m[j]!=null)props[k]=m[j]});f[i]={type:'Feature',properties:props,geometry:P.length===1?{type:'Polygon',coordinates:P[0]}:{type:'MultiPolygon',coordinates:P}}}
  return{type:'FeatureCollection',features:f}})}}})();
