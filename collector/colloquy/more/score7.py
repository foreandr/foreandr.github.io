import sys;sys.path.insert(0,'/home/claude/social-graph')
import json,glob,os,re,graph,ner,build_people as B,importlib.util
src=open('/home/claude/social-graph/reread.py').read().split('def main')[0];ns={};sys.argv=['x'];exec(src,ns);maybe=ns['maybe']
os.chdir('/home/claude/social-graph');C={x['h'][1:].lower():x for x in json.load(open('/tmp/n/new.json'))};S='/tmp/n/score.json';score=json.load(open(S)) if os.path.exists(S) else {}
find=ner.gliner_("urchade/gliner_small-v2.1")()
import time
while True:
    C.update({x['h'][1:].lower():x for x in json.load(open('/tmp/n/new.json'))});todo=[]
    for f in glob.glob('/tmp/n/first/*.json'):
        k=os.path.basename(f)[:-5].lower()
        if k in score or k not in C: continue
        d=json.load(open(f));L=[v for v in d['videos'] if (v['duration'] or 0)>=B.LONG]
        if len(L)<(8 if len(d["videos"])>30 else 6): score[k]=[len(L),0,0];continue
        st=max(1,len(L)/24);ts=[L[int(i*st)]['title'] or '' for i in range(min(24,len(L)))];m=[t for t in ts if maybe(t)]
        if len(m)<.2*len(ts): score[k]=[len(L),0,0];continue
        todo.append((k,ts,m,len(L),re.sub(r'\s[|–—:]\s.*','',d.get('channel') or '')))
    json.dump(score,open(S,'w'));print(len(todo),'to read',flush=True)
    for at in range(0,len(todo),120):
        part=todo[at:at+120];T=sorted([(k,t,c) for k,ts,m,n,c in part for t in m],key=lambda x:len(x[1]));who={}
        for (k,t,c),s in zip(T,find([x[1] for x in T],64)):
            g=graph.clean(ner.tidy([t[a:b] for a,b in B.in_title(t,ner.split(t,sorted(s)),C[k]['host'] or c)]),C[k]['host'] or c,t,'')
            g=[x for x in g if len(x.split())>1]
            if g: who.setdefault(k,[]).append(g)
        for k,ts,m,n,c in part:
            w=who.get(k,[]);score[k]=[n,round(len(w)/len(ts),2),len({x.lower() for g in w for x in g})]
        json.dump(score,open(S,'w'))
    ok=[k for k,(n,r,u) in score.items() if r>=.2 and u>=5];print(len(score),'scored',len(ok),'kept',flush=True)
    if os.path.exists('/tmp/n/first.done') and not todo: break
    time.sleep(20)
