"""full lists for the must-adds, then for every kept channel, best first. Small parts so memory is handed back."""
import json,os,time,sys,concurrent.futures as cf,yt_dlp
C={x['h'][1:].lower():x for x in json.load(open('new.json'))};S=json.load(open('score.json'));M=json.load(open('must.json'))
K=sorted([C[k] for k,(n,r,u) in S.items() if r>=.2 and u>=5 and k in C],key=lambda x:-x['r'])
mh={x['h'].lower() for x in M};L=[x for x in M+[k for k in K if k['h'].lower() not in mh] if not os.path.exists(f"full/{x['h'][1:]}.json")]
left=len(L);L=L[:150];stop=[];n=[0]
class Q: debug=info=warning=error=lambda s,*a:None
def go(x):
    f=f"full/{x['h'][1:]}.json"
    if stop: return
    for t in range(2):
        try:
            d=x.get('deep')
            subs=x['s']
            try: subs=json.load(open(f"first/{x['h'][1:]}.json")).get('subs') or subs
            except OSError: pass
            i=None;v=[]
            for tab in ['videos','streams'] if d or x['r']>=20 else ['videos']:
                y=yt_dlp.YoutubeDL({'socket_timeout':20,'extract_flat':True,'quiet':True,'no_warnings':True,'playlistend':1500 if d else 240 if subs>=50000 or x["g"]>=4 else 120,'logger':Q(),'extractor_args':{'youtubetab':{'approximate_date':['']}}})
                try: j=y.extract_info('https://www.youtube.com/'+x['h']+'/'+tab,download=False)
                except Exception as e:
                    if 'does not have a' in str(e): continue
                    raise
                i=i or j;v+=[{k:e.get(k) for k in('id','title','duration','view_count','timestamp')} for e in j['entries']]
            if not i: raise IOError('does not have a')
            json.dump({'channel':i['channel'],'handle':x['h'],'about':(i.get('description') or '')[:1500],'subs':i.get('channel_follower_count') or subs,'videos':v},open(f+'.t','w'));os.rename(f+'.t',f);n[0]+=1;time.sleep(.3);return
        except Exception as e:
            s=str(e)
            if 'not a bot' in s or '429' in s or '403' in s: stop.append(1);print('BLOCKED',s[:120],flush=True);return
            if 'does not have a' in s or '404' in s or 'does not exist' in s: json.dump({'handle':x['h'],'videos':[]},open(f,'w'));return
            time.sleep(4)
with cf.ThreadPoolExecutor(int(sys.argv[1])) as ex: list(ex.map(go,L))
if not left: time.sleep(30)
print('BLOCKED end' if stop else 'LISTED' if not left and os.path.exists('first.done') else 'part',n,left,flush=True)
