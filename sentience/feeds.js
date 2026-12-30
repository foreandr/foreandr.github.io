/* Every outside source goes through here, so the page can always say where a number came from,
   when it was fetched, and whether it failed. No keys, no server. */
const Feeds=(()=>{
 const log={};
 const src={
  sats:['CelesTrak, orbital elements','https://celestrak.org/','Orbits are saved once a day. Your browser works out where each satellite is at the time on the clock. Expect errors of a few km, more as you move away from now. Not every object in orbit is published.'],
  ae:['Astronomy Engine','https://github.com/cosinekitty/astronomy','Computes the Sun, Moon and planets in your browser. Accurate to about one arcminute.'],
  horizons:['NASA JPL Horizons','https://ssd.jpl.nasa.gov/horizons/','Spacecraft positions, saved once a day at weekly steps and joined with a smooth curve.'],
  cad:['NASA JPL close approaches','https://cneos.jpl.nasa.gov/ca/','Known asteroids passing within 20 Moon distances in the next 60 days. New ones are found all the time.'],
  jpl:['NASA JPL Small-Body Database','https://ssd.jpl.nasa.gov/tools/sbdb_query.html','The 3,200 brightest, on simple orbits. Fine for a map, not for pointing a telescope.'],
  exo:['NASA Exoplanet Archive','https://exoplanetarchive.ipac.caltech.edu/','Confirmed planets of other stars. Copied on 29 December 2026.'],
  hyg:['HYG star catalogue','https://github.com/astronexus/HYG-Database','Distances to far stars can be off by a lot. CC BY-SA.'],
  city:['City of Toronto Open Data','https://open.toronto.ca/','Permits, development applications, rental registrations and food inspections, joined by address once a week. Some records sit on the wrong address. Names of people are left out.'],
  nominatim:['OpenStreetMap Nominatim','https://nominatim.org/','Names and addresses, mapped by volunteers.'],
  kp:['NOAA Space Weather Prediction Center','https://www.swpc.noaa.gov/products/planetary-k-index','Kp runs 0 to 9. Storm conditions start at 5.'],
  launches:['The Space Devs, Launch Library 2','https://thespacedevs.com/llapi','Launch times slip often.'],
  wdi:['World Bank, World Development Indicators','https://data.worldbank.org/','Yearly figures saved with this page. Blank means no figure was reported. Boundaries are current ones.'],
  fx:['ExchangeRate-API','https://www.exchangerate-api.com','Updated daily.'],
  press:['Provenance, this site','/press/','Counts only articles that cite a post on X, from the publishers this site reads.'],
  quakes:['US Geological Survey','https://earthquake.usgs.gov/earthquakes/feed/','Magnitude 2.5 and up, past 24 hours. Small quakes outside the US are under-reported.'],
  events:['NASA EONET','https://eonet.gsfc.nasa.gov/','Open natural events that NASA tracks. Wildfire coverage is mostly North American.'],
  statcan:['Statistics Canada, Web Data Service','https://www.statcan.gc.ca/en/developers/wds','Tables 14-10-0287, 14-10-0459, 17-10-0009, 18-10-0004, 34-10-0133 and 36-10-0222.'],
  bls:['US Bureau of Labor Statistics','https://www.bls.gov/lau/','Seasonally adjusted. The newest month is preliminary.'],
  qcew:['US Bureau of Labor Statistics, QCEW 2024','https://www.bls.gov/cew/','Private jobs only. Hidden values stay blank. Saved with this page.'],
  alertsCA:['Environment and Climate Change Canada','https://weather.gc.ca/','Alerts marked as ended are left out.'],
  alertsUS:['US National Weather Service','https://www.weather.gov/documentation/services-web-api','Only alerts that come with a drawn area appear on the map.'],
  planes:['adsb.lol volunteers','https://www.adsb.lol/','Only aircraft that broadcast and are heard by a volunteer receiver. Recorded every minute or two, then replayed. Between two reports the plane is drawn in a straight line. Data under the Open Database License.'],
  radar:['RainViewer','https://www.rainviewer.com/','No colour can mean dry, or no radar there.'],
  weather:['Open-Meteo','https://open-meteo.com/','Modelled for the nearest grid cell, not read at a station.'],
  air:['Open-Meteo air quality, from Copernicus','https://open-meteo.com/en/docs/air-quality-api','Modelled at coarse resolution. It will miss one bad street.'],
  aqhi:['Environment and Climate Change Canada, AQHI','https://weather.gc.ca/airquality/','Station readings.'],
  ttc:['Toronto Transit Commission, via UMO IQ','https://www.ttc.ca/','Buses and streetcars that report GPS. No subway.'],
  bikes:['Bike Share Toronto','https://bikesharetoronto.com/','Station counts as the operator reports them.'],
  tube:['Transport for London','https://api.tfl.gov.uk/','Line status as TfL posts it.'],
  citybikes:['CityBikes','https://citybik.es/','Collected from each operator. Some lag by several minutes.'],
  calls:['Toronto Police, public calls for service','https://data.torontopolice.on.ca/','What callers reported, not confirmed crimes. Placed at the nearest intersection. Sensitive calls are withheld by police.'],
  hoods:['Toronto Police, neighbourhood crime rates','https://data.torontopolice.on.ca/','Yearly figures to 2025, saved December 2026. Reported incidents only. Rates use resident population, so downtown areas full of visitors look worse than they are for residents. Small counts swing a lot from year to year.'],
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

 /* Orbits are saved once a day by the job in the repository. CelesTrak refuses a second download
    from one network inside two hours, so visitors only ask it when the saved copy is missing. */
 async function sats(group){
  try{const n='n',[id,ep,mm,ec,inc,ra,ap,ma,bs,name,info]=await Pack.points('https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/sats-'+group+'.bin',[n,n,n,n,n,n,n,n,n,'t','t']),at=+info[0];
   if(Date.now()/1000-at<6*86400){mark('sats',true,at*1000);return name.map((t,i)=>({OBJECT_NAME:info[1]+t,NORAD_CAT_ID:id[i],EPOCH:new Date(ep[i]*6e4).toISOString().slice(0,-1),MEAN_MOTION:mm[i]/1e6,ECCENTRICITY:ec[i]/1e6,INCLINATION:inc[i]/100,RA_OF_ASC_NODE:ra[i]/100,ARG_OF_PERICENTER:ap[i]/100,MEAN_ANOMALY:ma[i]/100,BSTAR:bs[i]/1e6,MEAN_MOTION_DOT:0,MEAN_MOTION_DDOT:0}))}}catch{}
  try{const r=await fetch('https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/sats-'+group+'.json');if(!r.ok)throw 0;const j=await r.json();
   if(Date.now()/1000-j.at<6*86400){mark('sats',true,j.at*1000);return j.rows.map(v=>Object.fromEntries(j.fields.map((k,i)=>[k,v[i]])))}}catch{}
  return get('sats','https://celestrak.org/NORAD/elements/gp.php?GROUP='+group+'&FORMAT=json',{},40000);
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
 /* Planes are recorded once a day by a job in the repository, then replayed. */
 const SKY='https://raw.githubusercontent.com/foreandr/foreandr.github.io/sky-data/';
 const planeAreas=()=>once('pa',6e5,()=>get('planes',SKY+'index.json').then(j=>j.areas));
 const planeReel=a=>once('pr'+a.key+a.start,1e12,()=>get('planes',SKY+a.key+'.json?s='+a.start,{},40000).then(j=>({...a,start:j.start,end:j.end,tracks:j.ac.map(([id,flight,type,d])=>{
  const n=d.length/4,T=[],LA=[],LO=[],AL=[];let t=0,x=0,y=0,z=0;for(let i=0;i<n;i++){t+=d[i*4];x+=d[i*4+1];y+=d[i*4+2];z+=d[i*4+3];T.push(t);LA.push(x/1e4);LO.push(y/1e4);AL.push(z*25)}return{id,flight,type,T,LA,LO,AL}})})));
 const T='https://services.arcgis.com/S9th0jAJ7bqgIRjw/arcgis/rest/services/';
 const KINDS=['AUTOTHEFT','BREAKENTER','THEFTFROMMV','BIKETHEFT','ROBBERY','ASSAULT','SHOOTING','HOMICIDE'];
 return{log,src,data,sats,statcan,planeAreas,planeReel,KINDS,
  kp:()=>once('kp',9e5,()=>get('kp','https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json')),
  space:()=>once('space',36e5,()=>get('horizons',SKY+'space.json')),
  address:(q,c)=>get('nominatim',`https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&q=${encodeURIComponent(q)}&viewbox=${c.lng-.4},${c.lat+.3},${c.lng+.4},${c.lat-.3}&accept-language=en`),
  osmAt:(a,o)=>once('nm'+a.toFixed(5)+o.toFixed(5),1e12,()=>get('nominatim',`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${a}&lon=${o}&zoom=18&addressdetails=1&extratags=1&accept-language=en`)),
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
  hoods:()=>data('toronto.json').then(j=>{log.hoods={ok:true,saved:1};return j}),
  wikiNear:(a,o,r)=>once('wk'+a.toFixed(3)+o.toFixed(3),6e5,()=>get('wiki',`https://en.wikipedia.org/w/api.php?action=query&generator=geosearch&ggscoord=${a}|${o}&ggsradius=${Math.round(Math.min(1e4,Math.max(200,r)))}&ggslimit=40&prop=coordinates|pageimages|description&piprop=thumbnail&pithumbsize=160&colimit=50&pilimit=50&format=json&origin=*`).then(j=>Object.values(j.query?.pages||{}).filter(p=>p.coordinates).map(p=>({title:p.title,desc:p.description||'',img:p.thumbnail?.source,lat:p.coordinates[0].lat,lon:p.coordinates[0].lon,i:p.index})).sort((x,y)=>x.i-y.i))),
  wiki:t=>once('ws'+t,1e12,()=>get('wiki','https://en.wikipedia.org/api/rest_v1/page/summary/'+encodeURIComponent(t.replace(/ /g,'_')))),
  find:q=>fetch('https://geocoding-api.open-meteo.com/v1/search?count=6&name='+encodeURIComponent(q)).then(r=>r.json()).then(j=>j.results||[])
 };
})();
