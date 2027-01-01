"""python hunt7.py KIND OUT THREADS   g: who has long videos with these guests   t: shows on a topic   a: shows on Apple's charts"""
import json,sys,re,time,threading,urllib.parse,concurrent.futures as cf,yt_dlp
kind,OUT,nw=sys.argv[1],sys.argv[2],int(sys.argv[3]);lock=threading.Lock();stop=[];n=[0];t0=time.time()
try: done={json.loads(l)['q'] for l in open(OUT)}
except OSError: done=set()
if kind=='g': Q=[(x,x+' interview',40,'EgIYAg%3D%3D') for x in json.load(open('/tmp/n/people.json'))[:int(sys.argv[4])]]
elif kind=='t': Q=[(x,x,120,'EgIQAg%3D%3D') for x in json.load(open('/tmp/n/topics.json'))]
else:
    old={json.loads(l)['n'] for l in open('/tmp/ch/found3.jsonl')}
    Q=[(x,x+('' if re.search('podcast|show|radio',x,re.I) else ' podcast'),4,'EgIQAg%3D%3D') for x in json.load(open('/tmp/ch/charts.json')) if x not in old and not re.search(r'[^\x00-\u024f\u2000-\u206f]',x)]
Q=[q for q in Q if q[1] not in done];left=len(Q);Q=Q[:500];print(kind,len(Q),'to do',flush=True)
class L:
    debug=info=warning=error=lambda s,*a:None
def go(q):
    if stop: return
    for t in range(2):
        try:
            y=yt_dlp.YoutubeDL({'socket_timeout':20,'extract_flat':True,'quiet':True,'no_warnings':True,'playlistend':q[2],'logger':L()})
            r=y.extract_info('https://www.youtube.com/results?search_query='+urllib.parse.quote(q[1])+'&sp='+q[3],download=False)
            if kind=='g': e=[[x.get('channel'),x.get('uploader_id'),x.get('channel_id'),x.get('title'),x.get('duration')] for x in r['entries']]
            else: e=[[x.get('channel') or x.get('title'),x.get('uploader_id') or x.get('url'),x.get('channel_follower_count'),(x.get('description') or '')[:400]] for x in r['entries']]
            with lock:
                open(OUT,'a').write(json.dumps({'k':kind,'n':q[0],'q':q[1],'r':e})+'\n');n[0]+=1
                if n[0]%200==0: print(n[0],round(time.time()-t0),flush=True)
            time.sleep(.2);return
        except Exception as e:
            s=str(e)
            if 'not a bot' in s or '429' in s or '403' in s: stop.append(1);print('BLOCKED',s[:150],flush=True);return
            time.sleep(3)
with cf.ThreadPoolExecutor(nw) as ex: list(ex.map(go,Q))
print("BLOCKED end" if stop else "DONE" if left<=500 else "part",n,flush=True)
