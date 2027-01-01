"""Ranks channels found by the searches -> new.json (same fields as before)"""
import json,re,glob,os,collections
R='/home/claude/foreandr.github.io/collector/colloquy/'
live={s['handle'].lower() for s in json.load(open(R+'../../graph/data/meta.json'))['shows'] if s.get('handle')}
mine={json.load(open(f))['handle'].lower() for f in glob.glob('/home/claude/social-graph/data/channels/*.json')}
S={k.lower().lstrip('@') for f in('score.json','score3.json') for k in json.load(open('/tmp/ch/'+f))}
BAD=re.compile(r"[\u0370-\u03ff\u0400-\u04ff\u0590-\u06ff\u0900-\u0dff\u0e00-\u0e7f\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
CLIP=re.compile(r"\b(clips?|shorts|highlights|topic|fan ?page|fans?|karaoke|lyrics|vevo|archives?|compilations?|trailers?|uncut|reupload|supercuts?|best of)\b",re.I)
NEWS=re.compile(r"\bnews ?(18|24|live|tv|max|nation)|\bnews$|^(cnn|cnbc|cbs|nbc|abc|fox|msnbc|ms now|bbc|sky|itv|pbs|c-span|wion|ndtv|euronews|reuters|associated press|bloomberg|today|variety|entertainment tonight|access hollywood|e! |extra|tmz|ufc|nfl|nba|nhl|mlb|wwe|espn|daily mail|the sun)\b|audiobook|sermon|tarot|learn (english|chinese)|español|français|deutsch|baptist church|city council",re.I)
POD=re.compile(r"podcast|\bshow\b|\bpod\b|talks?\b|conversation|\bradio\b|hosted|\bhost\b|interview|guests?\b|episodes?|lecture|debate|university|institute",re.I)
C={}
def put(c,h,s,d,g=None):
    if not c or not str(h).startswith('@') or h.lower() in live|mine or BAD.search(c) or CLIP.search(c) or NEWS.search(c): return
    if h.lower().lstrip('@') in S and not g: return
    e=C.setdefault(h.lower(),{'host':'','h':h,'c':c,'s':s or 0,'d':d or '','left':0,'g':set(),'t':0});e['s']=max(e['s'],s or 0);e['d']=e['d'] or d or ''
    if g: e['g'].add(g)
    else: e['t']+=1
for l in open('/tmp/n/g.jsonl'):
    q=json.loads(l)
    for c,h,i,t,d in q['r']:
        if h and (d or 0)>=1200 and q['n'].split()[-1].lower() in (t or '').lower(): put(c,h,0,'',q['n'])
for f in('t','a'):
    if os.path.exists(f'/tmp/n/{f}.jsonl'):
        for l in open(f'/tmp/n/{f}.jsonl'):
            for c,h,s,d in json.loads(l)['r']:
                if (s or 0)>=300: put(c,h,s,d)
L=[]
for k,e in C.items():
    n=len(e['g']);p=bool(POD.search(e['c']+' '+e['d']))
    if n<1 and not p: continue
    if k.lstrip('@') in S and n<3: continue            # judged before: only look again with fresh evidence
    L.append({**e,'g':n,'r':min(n,12)*3+p*2+min(e['t'],5)+min(4,len(str(e['s'])))})
L.sort(key=lambda e:-e['r']);json.dump(L,open('/tmp/n/new.json','w'),ensure_ascii=False)
print(len(L),'candidates',sum(e['g']>1 for e in L),'with 2+ known guests',sum(e['g']==1 for e in L),'with 1',[e['c'] for e in L[:15]])
