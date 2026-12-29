import json,re,time,random,collections,urllib.request as R,urllib.parse as P,traceback
q='SELECT ?c {?i p:P2397 ?s. ?s ps:P2397 ?c; pq:P3744 ?n. FILTER(?n>=1000000 && ?n<100000000)}'
rows=json.load(R.urlopen(R.Request('https://query.wikidata.org/sparql?query='+P.quote(q),headers={'User-Agent':'foreandr-youtube-trends/1.0 (https://foreandr.github.io)','Accept':'application/sparql-results+json'}),timeout=90))['results']['bindings']
ids=sorted({r['c']['value'] for r in rows});random.seed(3);random.shuffle(ids);print('channels',len(ids),flush=True)
def trial(name,n,f):
    ok=collections.Counter();t=time.time();first=None
    for x in n:
        try:
            v=f(x);ok['ok' if v else 'empty']+=1;first=first or v
        except Exception as e:ok[re.sub(r'\W+',' ',str(e))[:110]]+=1
    print('##',name,dict(ok),round((time.time()-t)/len(n),2),'s each',flush=True);return first
import yt_dlp
class Q:
    debug=info=warning=error=lambda s,m:None
flat=yt_dlp.YoutubeDL({'quiet':True,'extract_flat':True,'playlistend':30,'logger':Q()})
def f(c):
    e=flat.extract_info(f'https://www.youtube.com/channel/{c}/videos',download=False)['entries'];return list(e)
v=trial('yt-dlp channel list',ids[:40],f)
print(json.dumps(v[0],default=str)[:900] if v else None)
import scrapetube
v2=trial('scrapetube channel list',ids[40:80],lambda c:list(scrapetube.get_channel(c,limit=30,sleep=0)))
if v2:
    print(json.dumps(v2[0])[:300]);print({k:v2[0].get(k) for k in('viewCountText','publishedTimeText','lengthText')})
import innertube
it=innertube.InnerTube('WEB')
def b(c):
    d=json.dumps(it.browse(c,params='EgZ2aWRlb3PyBgQKAjoA'));return d if re.search(r'"(videoId|contentId)"',d) else None
d=trial('innertube browse',ids[80:200],b)
if d:
    k=d.find('lockupViewModel');k=k if k>0 else d.find('videoRenderer');print(k,d[k:k+3500])
vids=[x['id'] for x in (v or [])][:15]
def nx(i):
    d=json.dumps(it.next(i));m=re.search(r'"commentCount": \{"simpleText": "([^"]+)',d) or re.search(r'"contextualInfo": \{"runs": \[\{"text": "([^"]+)',d);l=re.search(r'"accessibilityText": "([^"]*like this video[^"]*)',d);w=re.search(r'"viewCount": \{"simpleText": "([^"]+)',d);dt=re.search(r'"dateText": \{"simpleText": "([^"]+)',d);return (m and m[1],l and l[1],w and w[1],dt and dt[1])
print(trial('innertube watch page numbers',vids,nx),[nx(i) for i in vids[:4]])
full=yt_dlp.YoutubeDL({'quiet':True,'skip_download':True,'ignore_no_formats_error':True,'logger':Q()})
print(trial('yt-dlp full video',vids[:8],lambda i:(lambda x:{k:x.get(k) for k in('view_count','like_count','comment_count','timestamp','categories')})(full.extract_info(i,download=False))))
import concurrent.futures as cf
for w in(4,16):
    t=time.time();o=collections.Counter()
    def g(c):
        try:return 'ok' if b(c) else 'empty'
        except Exception as e:return str(e)[:90]
    with cf.ThreadPoolExecutor(w) as ex:o.update(ex.map(g,ids[200:200+w*50]))
    print('## parallel',w,dict(o),round(time.time()-t,1),'s',flush=True)
