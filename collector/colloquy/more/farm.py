import json,glob,collections,re,os
os.chdir('/home/claude/social-graph');A=json.load(open('/tmp/n/added.json'));hs={a[2].lower():a for a in A}
W=lambda t:frozenset(re.findall(r'[a-z0-9]{3,}',(t or '').lower()))
TALK=re.compile(r"letterman|conan\b|o'brien|\bleno\b|johnny carson|craig ferguson|kimmel|charlie rose|howard stern|stern show|graham norton|\bjre\b|joe rogan|cavett|larry king|arsenio|tonight show|late night|late show|the view|\bellen\b|\boprah|tom snyder|parkinson|colbert|daily show|seth meyers|60 minutes|opie|lex fridman|tucker|piers morgan|jordan peterson|theo von|mike tyson",re.I)
I=collections.defaultdict(list);S={}
for f in glob.glob('data/channels/*.json')+glob.glob('/tmp/n/shows/*.json'):
    d=json.load(open(f));h=d['handle'].lower();new='/tmp/n/shows/' in f
    if new and h not in hs: continue
    S[h]=(d,new)
    for v in d['videos']:
        for p in v['people']: I[p.lower()].append((h,W(v['title'])))
o=[]
for h,(d,new) in S.items():
    if not new: continue
    V=[v for v in d['videos'] if v['people']];n=c=0
    for v in V:
        w=W(v['title']);name=W(' '.join(v['people']))
        if len(w-name)<4: continue
        n+=1
        for p in v['people']:
            if any(g!=h and len((w&x)-name)>=max(4,.6*len(w-name)) for g,x in I[p.lower()]): c+=1;break
    me=W(d['channel']+' '+(d['host'] or ''));t=sum(bool((m:=TALK.search(v['title'])) and not W(m[0])&me) for v in d['videos'])/max(1,len(d['videos']))
    o.append((round(c/max(n,1),2),round(t,2),h,d['channel'],len(V),d['videos'][0]['title'][:80]))
json.dump(o,open('/tmp/n/farm.json','w'))
print('copies');[print(x) for x in sorted(o,reverse=True) if x[0]>=.2]
print('talk');[print(x) for x in sorted(o,key=lambda x:-x[1]) if x[1]>=.1 and x[0]<.2]
