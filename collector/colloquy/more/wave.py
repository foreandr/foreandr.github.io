"""python wave.py N PARTS  titles not yet read -> act/in/*.json.gz"""
import sys,json,glob,gzip,os,random
sys.path.insert(0,'/home/claude/social-graph');os.chdir('/home/claude/social-graph');sys.argv=['x','none']+sys.argv[1:]
src=open('add_more.py').read().split("if sys.argv[1]=='read'")[0];exec(src)
done=set()
for f in glob.glob('/tmp/n/names/*.json.gz'): done|=set(json.load(gzip.open(f,'rt')))
T=set();C={**{x['h'].lower():x for x in json.load(open('/tmp/n/new.json'))},**MUST}
for f in glob.glob('/tmp/n/full/*.json'):
    d=json.load(open(f));mu=d['handle'].lower() in MUST
    if d['videos'] and not os.path.exists('/tmp/n/shows/'+os.path.basename(f)):
        x=C.get(d['handle'].lower(),{});c=d.get('channel') or x.get('c') or d['handle'][1:];about=re.sub(r'\s+',' ',d.get('about') or x.get('d') or '');m=HOSTED.search(about[:900])
        for g in (x.get('host') or '',c,c[:60],m[1] if m else ''):
            if g: T.add(f"{g} hosts the podcast. My name is {g}.")
        T.add(c+' .')
    for v in longs(d)[:1500 if mu else 250]:
        t=v['title'] or ''
        if (maybe(t) or mu and len(t.split())>2) and t not in done: T.add(t)
T=sorted(T-done);random.Random(1).shuffle(T);n=int(sys.argv[3]);os.system('rm -rf /tmp/n/act/in; mkdir -p /tmp/n/act/in')
for i in range(n): json.dump(T[i::n],gzip.open(f'/tmp/n/act/in/{i}.json.gz','wt'),ensure_ascii=False)
print(len(T),'titles',n,'parts')
