/* Every outside source goes through here, so the page can always say where a number came from,
   when it was fetched, and whether it failed. No keys, no server. */
const Feeds=(()=>{
 const log={};
 const src={
  sats:['CelesTrak, orbital elements','https://celestrak.org/','Positions are computed in your browser from published orbits. Expect errors of a few km. Not every object in orbit is published.'],
  kp:['NOAA Space Weather Prediction Center','https://www.swpc.noaa.gov/products/planetary-k-index','Kp runs 0 to 9. Storm conditions start at 5.'],
  launches:['The Space Devs, Launch Library 2','https://thespacedevs.com/llapi','Launch times slip often.'],
  wdi:['World Bank, World Development Indicators','https://data.worldbank.org/','Yearly figures saved with this page. Blank means no figure was reported. Boundaries are current ones.'],
  fx:['ExchangeRate-API','https://www.exchangerate-api.com','Updated daily.'],
  press:['X Posts in the Press, this site','/press/','Counts only articles that cite a post on X, from the publishers this site reads.'],
  quakes:['US Geological Survey','https://earthquake.usgs.gov/earthquakes/feed/','Magnitude 2.5 and up, past 24 hours. Small quakes outside the US are under-reported.'],
  events:['NASA EONET','https://eonet.gsfc.nasa.gov/','Open natural events that NASA tracks. Wildfire coverage is mostly North American.'],
  statcan:['Statistics Canada, Web Data Service','https://www.statcan.gc.ca/en/developers/wds','Tables 14-10-0287, 14-10-0459, 17-10-0009, 18-10-0004, 34-10-0133 and 36-10-0222.'],
  bls:['US Bureau of Labor Statistics','https://www.bls.gov/lau/','Seasonally adjusted. The newest month is preliminary.'],
  qcew:['US Bureau of Labor Statistics, QCEW 2024','https://www.bls.gov/cew/','Private jobs only. Hidden values stay blank. Saved with this page.'],
  alertsCA:['Environment and Climate Change Canada','https://weather.gc.ca/','Alerts marked as ended are left out.'],
  alertsUS:['US National Weather Service','https://www.weather.gov/documentation/services-web-api','Only alerts that come with a drawn area appear on the map.'],
  planes:['adsb.lol volunteers','https://www.adsb.lol/','Only aircraft that broadcast and are heard by a volunteer receiver. Positions are projected forward from the last report.'],
  radar:['RainViewer','https://www.rainviewer.com/','No colour can mean dry, or no radar there.'],
  weather:['Open-Meteo','https://open-meteo.com/','Modelled for the nearest grid cell, not read at a station.'],
  air:['Open-Meteo air quality, from Copernicus','https://open-meteo.com/en/docs/air-quality-api','Modelled at coarse resolution. It will miss one bad street.'],
  aqhi:['Environment and Climate Change Canada, AQHI','https://weather.gc.ca/airquality/','Station readings.'],
  ttc:['Toronto Transit Commission, via UMO IQ','https://www.ttc.ca/','Buses and streetcars that report GPS. No subway.'],
  bikes:['Bike Share Toronto','https://bikesharetoronto.com/','Station counts as the operator reports them.'],
  tube:['Transport for London','https://api.tfl.gov.uk/','Line status as TfL posts it.'],
  citybikes:['CityBikes','https://citybik.es/','Collected from each operator. Some lag by several minutes.'],
  calls:['Toronto Police, public calls for service','https://data.torontopolice.on.ca/','What callers reported, not confirmed crimes. Placed at the nearest intersection. Sensitive calls are withheld by police.'],
  hoods:['Toronto Police, neighbourhood crime rates','https://data.torontopolice.on.ca/','Reported incidents only. Rates use resident population, so downtown areas full of visitors look worse than they are for residents. Small counts swing a lot from year to year.'],
  wiki:['Wikipedia','https://en.wikipedia.org/','Places with an article and coordinates.'],
  osm:['OpenStreetMap, via OpenFreeMap','https://www.openstreetmap.org/copyright','Mapped by volunteers. Gaps are common.'],
  geo:['Natural Earth and national boundary files','https://www.naturalearthdata.com/','Simplified. Not a legal statement on any border.']
 };
 const mark=(k,ok,at)=>{log[k]={ok,at:at||Date.now()};dispatchEvent(new CustomEvent('feed',{detail:k}))};
 async function get(k,u,o={},ms=20000){
  const c=new AbortController(),t=setTimeout(()=>c.abort(),ms);
  try{const r=await fetch(u,{...o,signal:c.signal});if(!r.ok)throw Error(r.status);const j=await r.json();mark(k,true);return j}
  catch(e){mark(k,false);throw e}finally{clearTimeout(t)}
 }
 const memo=new Map();
 const once=(id,ms,fn)=>{const m=memo.get(id);if(m&&Date.now()-m.t<ms)return m.p;const p=fn();memo.set(id,{t:Date.now(),p});p.catch(()=>{const e=memo.get(id);if(e&&e.p===p)e.t=Date.now()-ms+Math.min(ms,9e4)});return p}  /* a failure is remembered for 90 s, so a refusal never turns into a retry loop */;
 const data=u=>once(u,1e12,()=>fetch('data/'+u).then(r=>{if(!r.ok)throw Error(u);return r.json()}));

 /* CelesTrak refuses a second download inside two hours, per network. Keep our own copy. */
 async function sats(group){
  const u='https://celestrak.org/NORAD/elements/gp.php?GROUP='+group+'&FORMAT=json';
  let box=null,old=null;
  try{box=await caches.open('sentience-sats');old=await box.match(u)}catch{}
  const age=old?Date.now()-+old.headers.get('x-at'):1/0;
  if(age<2.2*36e5){mark('sats',true,+old.headers.get('x-at'));return old.json()}
  try{
   const r=await fetch(u);if(!r.ok)throw Error(r.status);const txt=await r.text(),j=JSON.parse(txt);
   try{await box?.put(u,new Response(txt,{headers:{'x-at':String(Date.now())}}))}catch{}
   mark('sats',true);return j;
  }catch(e){
   if(old){mark('sats',true,+old.headers.get('x-at'));return old.json()}
   try{const r=await fetch('https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/sats-'+group+'.json');if(r.ok){const j=await r.json();mark('sats',true,j.at*1000);return j.sats}}catch{}
   mark('sats',false);throw e;
  }
 }
 /* StatCan answers a batch in any order, so match on table and coordinate, never on position. */
 async function statcan(req){
  const body=req.map(([pid,co,n])=>({productId:pid,coordinate:co.concat(Array(10).fill(0)).slice(0,10).join('.'),latestN:n||1}));
  const key='sc'+JSON.stringify(body);
  return once(key,36e5,async()=>{
   const j=await get('statcan','https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
   const by={};for(const x of j)if(x.status==='SUCCESS')by[x.object.productId+'|'+x.object.coordinate]=x.object.vectorDataPoint.filter(p=>p.value!=null).map(p=>[p.refPer.slice(0,10),p.value*10**(p.scalarFactorCode||0)]);
   return body.map(b=>by[b.productId+'|'+b.coordinate]||[]);
  });
 }
 /* Planes: the public feeds block browsers. Use the helper that ships with this page, else the saved snapshot. */
 async function planes(lat,lon,nm){
  const clean=j=>(j.ac||[]).filter(a=>a.lat!=null&&a.alt_baro!=='ground').map(a=>({id:a.hex,flight:(a.flight||'').trim(),type:a.t||'',lat:a.lat,lon:a.lon,alt:(+a.alt_geom||+a.alt_baro||0),gs:+a.gs||0,trk:a.track??a.true_heading??0,at:Date.now()-(a.seen_pos||0)*1000}));
  try{const r=await fetch(`live/planes?lat=${lat.toFixed(2)}&lon=${lon.toFixed(2)}&r=${Math.round(nm)}`);if(!r.ok)throw 0;const j=await r.json();if(j.saved)throw 0;mark('planes',true);return clean(j)}catch{}
  try{const r=await fetch('https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/planes.json');if(!r.ok)throw 0;const j=await r.json();mark('planes',true,j.at*1000);
   return clean(j).map(a=>({...a,at:j.at*1000}))}catch{mark('planes',false);return null}
 }
 const T='https://services.arcgis.com/S9th0jAJ7bqgIRjw/arcgis/rest/services/';
 const KINDS=['AUTOTHEFT','BREAKENTER','THEFTFROMMV','BIKETHEFT','ROBBERY','ASSAULT','SHOOTING','HOMICIDE'];
 return{log,src,data,sats,statcan,planes,KINDS,
  kp:()=>once('kp',9e5,()=>get('kp','https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json')),
  launches:()=>once('ll',18e5,()=>get('launches','https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=8&mode=list').then(j=>j.results)),
  fx:()=>once('fx',36e5,()=>get('fx','https://open.er-api.com/v6/latest/USD').then(j=>j.rates)),
  press:()=>once('press',6e5,()=>get('press','https://raw.githubusercontent.com/foreandr/foreandr.github.io/press-data/feed.json')),
  quakes:()=>once('qk',3e5,()=>get('quakes','https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson').then(j=>j.features)),
  events:()=>once('ev',18e5,()=>get('events','https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=300').then(j=>j.events)),
  bls:f=>once('bls'+f,36e5,()=>get('bls','https://api.bls.gov/publicAPI/v2/timeseries/data/LASST'+f+'0000000000003').then(j=>{const d=j.Results?.series?.[0]?.data;if(!d?.length)throw Error('limit');return d})),
  alerts:()=>once('al',6e5,async()=>{
   const [a,b]=await Promise.allSettled([
    get('alertsCA','https://api.weather.gc.ca/collections/weather-alerts/items?f=json&limit=600&properties=alert_name_en,province,status_en,feature_name_en,alert_type'),
    get('alertsUS','https://api.weather.gov/alerts/active?status=actual&message_type=alert')]);
   const out=[];
   for(const f of a.value?.features||[])if(f.geometry&&f.properties.status_en!=='ended')out.push({type:'Feature',geometry:f.geometry,properties:{what:f.properties.alert_name_en,where:f.properties.feature_name_en,level:f.properties.alert_type,from:'CA'}});
   for(const f of b.value?.features||[])if(f.geometry)out.push({type:'Feature',geometry:f.geometry,properties:{what:f.properties.event,where:f.properties.areaDesc,level:/warning/i.test(f.properties.event)?'warning':/watch/i.test(f.properties.event)?'watch':'statement',from:'US'}});
   return out}),
  radar:()=>once('rv',3e5,()=>get('radar','https://api.rainviewer.com/public/weather-maps.json').then(j=>({url:j.host+j.radar.past.at(-1).path+'/256/{z}/{x}/{y}/2/1_1.png',at:j.radar.past.at(-1).time*1000}))),
  weather:(a,o)=>once('wx'+a.toFixed(1)+o.toFixed(1),6e5,()=>get('weather',`https://api.open-meteo.com/v1/forecast?latitude=${a.toFixed(3)}&longitude=${o.toFixed(3)}&current=temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,cloud_cover&timezone=auto`)),
  air:(a,o)=>once('aq'+a.toFixed(1)+o.toFixed(1),18e5,()=>get('air',`https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${a.toFixed(3)}&longitude=${o.toFixed(3)}&current=pm2_5,us_aqi`)),
  aqhi:()=>once('aqhi',9e5,()=>get('aqhi','https://api.weather.gc.ca/collections/aqhi-observations-realtime/items?f=json&limit=300&latest=true').then(j=>j.features.filter(f=>Date.now()-Date.parse(f.properties.observation_datetime)<4*36e5))),
  ttc:()=>get('ttc','https://retro.umoiq.com/service/publicJSONFeed?command=vehicleLocations&a=ttc&t=0').then(j=>[].concat(j.vehicle||[]).map(v=>({id:v.id,route:v.routeTag,lat:+v.lat,lon:+v.lon,trk:+v.heading,kmh:Math.max(0,+v.speedKmHr||0),at:Date.now()-v.secsSinceReport*1000}))),
  bikes:()=>once('bk',6e4,async()=>{const u='https://tor.publicbikesystem.net/ube/gbfs/v1/en/station_';const [i,s]=await Promise.all([get('bikes',u+'information'),get('bikes',u+'status')]);const m=new Map(s.data.stations.map(x=>[x.station_id,x]));
   return i.data.stations.map(x=>({name:x.name,lat:x.lat,lon:x.lon,n:m.get(x.station_id)?.num_bikes_available??0,docks:m.get(x.station_id)?.num_docks_available??0}))}),
  tube:()=>once('tube',12e4,()=>get('tube','https://api.tfl.gov.uk/Line/Mode/tube/Status').then(j=>j.map(l=>({name:l.name,bad:l.lineStatuses.some(s=>s.statusSeverity!==10),status:[...new Set(l.lineStatuses.map(s=>s.statusSeverityDescription))].join(', ')})))),
  cityBikes:async(a,o)=>{const n=await once('cbn',1e12,()=>get('citybikes','https://api.citybik.es/v2/networks?fields=id,location').then(j=>j.networks));
   const b=n.map(x=>[Math.hypot(x.location.latitude-a,(x.location.longitude-o)*Math.cos(a*Math.PI/180)),x.id]).sort((x,y)=>x[0]-y[0])[0];if(!b||b[0]>.25)return[];
   return once('cb'+b[1],6e4,()=>get('citybikes','https://api.citybik.es/v2/networks/'+b[1]).then(j=>j.network.stations.map(s=>({name:s.name,lat:s.latitude,lon:s.longitude,n:s.free_bikes||0,docks:s.empty_slots??0}))))},
  calls:()=>once('c4s',12e4,()=>get('calls',T+'C4S_Public_NoGO/FeatureServer/0/query?where=1%3D1&outFields=CALL_TYPE,CROSS_STREETS,OCCURRENCE_TIME&outSR=4326&f=json').then(j=>j.features.map(f=>({what:f.attributes.CALL_TYPE,where:f.attributes.CROSS_STREETS,t:f.attributes.OCCURRENCE_TIME,lon:f.geometry.x,lat:f.geometry.y})))),
  hoods:()=>once('hoods',1e12,()=>{const ys=Array.from({length:12},(_,i)=>2014+i),f=['AREA_NAME','HOOD_ID','POPULATION_2025',...KINDS.flatMap(k=>ys.flatMap(y=>[k+'_'+y,k+'_RATE_'+y]))];
   return get('hoods',T+'Neighbourhood_Crime_Rates_Open_Data/FeatureServer/0/query',{method:'POST',body:new URLSearchParams({where:'1=1',outFields:f.join(','),f:'geojson',outSR:4326,geometryPrecision:5,maxAllowableOffset:.00012})},40000)}),
  wikiNear:(a,o,r)=>once('wk'+a.toFixed(3)+o.toFixed(3),6e5,()=>get('wiki',`https://en.wikipedia.org/w/api.php?action=query&generator=geosearch&ggscoord=${a}|${o}&ggsradius=${Math.round(Math.min(1e4,Math.max(200,r)))}&ggslimit=40&prop=coordinates|pageimages|description&piprop=thumbnail&pithumbsize=160&colimit=50&pilimit=50&format=json&origin=*`).then(j=>Object.values(j.query?.pages||{}).filter(p=>p.coordinates).map(p=>({title:p.title,desc:p.description||'',img:p.thumbnail?.source,lat:p.coordinates[0].lat,lon:p.coordinates[0].lon,i:p.index})).sort((x,y)=>x.i-y.i))),
  wiki:t=>once('ws'+t,1e12,()=>get('wiki','https://en.wikipedia.org/api/rest_v1/page/summary/'+encodeURIComponent(t.replace(/ /g,'_')))),
  find:q=>fetch('https://geocoding-api.open-meteo.com/v1/search?count=6&name='+encodeURIComponent(q)).then(r=>r.json()).then(j=>j.results||[])
 };
})();
