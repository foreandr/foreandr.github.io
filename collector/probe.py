import json,re,time,random,collections,urllib.request as R,urllib.parse as P,traceback
q='SELECT ?c {?i p:P2397 ?s. ?s ps:P2397 ?c; pq:P3744 ?n. FILTER(?n>=1000000 && ?n<100000000)}'
rows=json.load(R.urlopen(R.Request('https://query.wikidata.org/sparql?query='+P.quote(q),headers={'User-Agent':'foreandr-youtube-trends/1.0 (https://foreandr.github.io)','Accept':'application/sparql-results+json'}),timeout=90))['results']['bindings']
ids=sorted({r['c']['value'] for r in rows});random.seed(3);random.shuffle(ids);print('channels',len(ids),flush=True)
import socket;socket.setdefaulttimeout(15)
def trial(name,n,f):
    ok=collections.Counter();t=time.time();first=None
    for x in n:
        try:
            v=f(x);ok['ok' if v else 'empty']+=1;first=first or v
        except Exception as e:ok[re.sub(r'\W+',' ',str(e))[:110]]+=1
    print('##',name,dict(ok),round((time.time()-t)/len(n),2),'s each',flush=True);return first
import yt_dlp,concurrent.futures as cf
class Q:
    debug=info=warning=error=lambda s,m:None
def make(**k):return yt_dlp.YoutubeDL({'quiet':True,'logger':Q(),'socket_timeout':15,'retries':1,'extractor_retries':0,**k})
flat=make(extract_flat=True,playlistend=30,extractor_args={'youtubetab':{'approximate_date':['']}})
def f(c,y=flat):
    i=y.extract_info(f'https://www.youtube.com/channel/{c}/videos',download=False);return {**{k:i.get(k) for k in('channel','channel_follower_count')},'v':[(x['id'],x['view_count'],x.get('timestamp'),x['title'][:40]) for x in i['entries']]}
r=trial('flat with dates',ids[:15],f);print(int(time.time()),{**r,'v':r['v'][:6]},flush=True)
vids=[]
for c in ids[15:40]:
    try:vids+=[x[0] for x in f(c)['v'][:2]]
    except Exception:pass
full=make(skip_download=True,ignore_no_formats_error=True)
def g(i):
    x=full.extract_info(i,download=False);return {k:x.get(k) for k in('view_count','like_count','comment_count','timestamp','categories','language')}
print(trial('yt-dlp full',vids[:15],g),flush=True)
ie=flat.get_info_extractor('YoutubeTab')
def nx(i):
    d=json.dumps(ie._call_api('next',{'videoId':i},i));o={}
    for n,p in(('comments',r'"contextualInfo": \{"runs": \[\{"text": "([^"]+)'),('comments2',r'"commentCount": \{"simpleText": "([^"]+)'),('comments3',r'"countText": \{[^}]*?"text": "([^"]+)'),('likes',r'along with ([\d,]+) other'),('views',r'"originalViewCount": "(\d+)'),('views2',r'"viewCount": \{"simpleText": "([^"]+)'),('date',r'"dateText": \{"simpleText": "([^"]+)'),('rel',r'"relativeDateText": \{.*?"simpleText": "([^"]+)')):
        m=re.search(p,d);o[n]=m and m[1]
    return o
trial('next endpoint',vids[:30],nx)
for i in vids[:4]:
    try:print(nx(i))
    except Exception as e:print(repr(e)[:200])
sys=__import__('sys');sys.stdout.flush()
k=40
for w in(4,8,16):
    t=time.time();n=w*30
    def h(c):
        y=make(extract_flat=True,playlistend=30,extractor_args={'youtubetab':{'approximate_date':['']}}) if not hasattr(L,'y') else L.y
        L.y=y
        try:return 'ok' if f(c,y)['v'] else 'empty'
        except Exception as e:return re.sub(r'UC\S+|\W+',' ',str(e))[:80]
    import threading;L=threading.local()
    with cf.ThreadPoolExecutor(w) as ex:o=collections.Counter(ex.map(h,ids[k:k+n]))
    k+=n;print('## parallel',w,dict(o),round((time.time()-t)/n,2),'s each',flush=True)
