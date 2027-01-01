"""First 60 videos, then up to 600 for the ones worth it. python list3.py SRC OUT END THREADS"""
import json,sys,os,time,re,concurrent.futures as cf,yt_dlp
src,out,end,nw=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]);os.makedirs(out,exist_ok=True)
L=[x for x in json.load(open(src)) if not os.path.exists(f"{out}/{x['h'][1:]}.json")];left=len(L);L=L[:500];stop=[];n=[0];t0=time.time();print(len(L),'to list',flush=True)
q=type('Q',(),{k:staticmethod(lambda *a:None) for k in('debug','info','warning','error')})
def go(x):
    f=f"{out}/{x['h'][1:]}.json"
    if stop: return
    for t in range(2):
        try:
            y=yt_dlp.YoutubeDL({'socket_timeout':20,'extract_flat':True,'quiet':True,'no_warnings':True,'playlistend':end,'logger':q,'extractor_args':{'youtubetab':{'approximate_date':['']}}})
            i=y.extract_info('https://www.youtube.com/'+x['h']+'/videos',download=False)
            v=[{k:e.get(k) for k in('id','title','duration','view_count','timestamp')} for e in i['entries']]
            json.dump({'channel':i['channel'],'handle':x['h'],'about':(i.get('description') or '')[:1500],'subs':i.get('channel_follower_count') or x['s'],'videos':v},open(f+'.t','w'));os.rename(f+'.t',f);n[0]+=1
            if n[0]%200==0: print(n[0],round(time.time()-t0),flush=True)
            time.sleep(.25);return
        except Exception as e:
            s=str(e)
            if 'not a bot' in s or '429' in s or '403' in s: stop.append(1);print('BLOCKED',s[:120],flush=True);return
            if 'does not have a' in s or '404' in s: json.dump({'handle':x['h'],'videos':[]},open(f,'w'));return
            time.sleep(4)
with cf.ThreadPoolExecutor(nw) as ex: list(ex.map(go,L))
print('BLOCKED end' if stop else 'LISTED' if left<=500 else 'part',n,left,flush=True)
