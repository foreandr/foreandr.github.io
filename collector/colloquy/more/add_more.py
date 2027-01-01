"""Finds the host and the guests for channels in SRC (list files), keeps real guest shows, and adds them to data/channels.
python add_shows.py read SRC CANDS      can be stopped and rerun
python add_shows.py add CANDS"""
import collections,glob,json,os,re,sys,time
import graph,ner,build_people as B,build_map as M
WORK='/tmp/n/shows';os.makedirs(WORK,exist_ok=True)
sys.path.insert(0,'/home/claude/foreandr.github.io/collector/colloquy')
import title_policy as TP
MUST={x['h'].lower():x for x in json.load(open('/tmp/n/must.json'))}
min_of=lambda d:MUST.get(d['handle'].lower(),{}).get('min',B.LONG)
longs=lambda d:[v for v in d['videos'] if (v['duration'] or 0)>=min_of(d) and (d['handle'].lower() not in MUST or TP.eligible_title(d['handle'].lower(),v['title'] or ''))]
CAP=r"(?:[A-ZÀ-Ý][\w'’.\-]*)"
MAY=re.compile(rf"\b(?:with|w/|ft\.?|feat\.?|featuring|guests?|interview\w*|speaks?|talks?|dr\.?|prof\.?|rep\.?|sen\.?)\b|\b{B.ROLE}\b|\b{B.VERB}|\b[Ee]p(?:isode)?\b|/",re.I)
HOSTED=re.compile(r"(?:hosted(?: weekly| every week)? by|\b[Hh]osts?:?,?|\bI'?m|\bI am|[Mm]y name is)\s+(?:(?:me|your|the|host|comedian|author|former|entrepreneur|journalist|coach|[Dd]r\.?|[Pp]rof\.?|best-?selling|award-winning|renowned|and|,)\s*,?\s*){0,4}((?:[A-Z][\w'’.\-]+ ){1,2}[A-Z][\w'’\-]+)(?![\w'’\-])(?!\s*(?:and\b|&|,\s*(?:and\s+)?[A-Z]))")
CRIME=re.compile(r"true crime|murder|cold case|homicide|serial killer|missing persons|unsolved|crime stories|wrongful conviction",re.I)
DROP=re.compile(r'^(QVC|HSN|Liberty Vault|L\. Ron|Current Affairs Updated|Lets Read|Hasanabi Productions|Expired Lee|The Pokepreet|El Posscass|Ring of Fire Pro|Spanish United|GLOBAL SPIRITUAL|N1$|Two SEALs|Annie Elise|Barnard Center.*Scientology|Scientology - Peeling)',re.I)
DROPS=set(json.load(open('/tmp/n/drop.json')))
BRAND={'@democracynow','@doubledownnews','@haymarketbooks','@middleeastmonitor','@realorganicproject','@thedamagereport'}
def maybe(t):
    if B.SKIP.search(t) and not re.search(r'\bw(ith|/)',t,re.I): return False
    return bool(re.search(rf"{CAP}\s+(?:\S+\s+)?{CAP}",t)) and (bool(MAY.search(t)) or any(2<=len(t[a:b].split())<=5 for a,b,_ in B.split_titles(t)))
def brand(c): return re.sub(r"[/\\:*?\"<>]|[^\w\s.,&'’!()-]","",re.split(r"\s[|–—]\s",c)[0]).strip(" .-")[:60]
def read(src,cands):
    C={**{x['h'].lower():x for x in json.load(open(cands))},**MUST};slow=ner.gliner_("urchade/gliner_small-v2.1")();t0=time.time()
    import gzip
    N={}
    for f in glob.glob('/tmp/n/names/*.json.gz'): N.update(json.load(gzip.open(f,'rt')))
    def find(T,b):
        miss=[t for t in T if t not in N]
        if miss:
            for t,r in zip(miss,slow(miss,b)): N[t]=r
        return [[tuple(x) for x in N[t]] for t in T]
    n=0
    while True:
        fs=[f for f in sorted(glob.glob(src+'/*.json'),key=os.path.getmtime) if not os.path.exists(WORK+'/'+os.path.basename(f))][:10]
        if not fs: break
        D=[json.load(open(f)) for f in fs]
        for d in D: d['videos']=longs(d)[:1500 if d['handle'].lower() in MUST else 250];hosts=[]
        guess=[]
        for d in D:
            x=C.get(d['handle'].lower(),{});c=d.get('channel') or x.get('c') or d['handle'][1:];about=re.sub(r'\s+',' ',d.get('about') or x.get('d') or '')
            m=HOSTED.search(about[:900]);guess.append([x.get('host') or '',c,m[1] if m else ''])
        T=[f"{g} hosts the podcast. My name is {g}." if g else '.' for a,c,b in guess for g in (a,c[:60],b)];S=find(T,32);sure=lambda i,g:bool(g) and any(q-p>=len(g)-3 and p<3 for p,q in S[i]) and len(g.split())>1 and M.person(g)
        for i,(a,c,b) in enumerate(guess):
            r=[None]
            for k,g in enumerate((a,c[:60],b)):
                p=sure(3*i+k,g)
                if p and not M.CHANNEL_WORDS.search(p[1]): r=[p[1]];break
            if not r[0]:
                inn=[c[p:q] for p,q in find([c+' .'],1)[0]] if c else []
                inn=[M.person(z) for z in inn if len(z.split())>1];inn=[p for p in inn if p]
                if len(inn)==1 and not re.search(r'&|\band\b',c): r=[inn[0][1]]
            hosts.append(r[0])
        todo=[(i,j,v['title'],hosts[i] or guess[i][1]) for i,d in enumerate(D) for j,v in enumerate(d['videos']) if maybe(v['title'] or '') or d['handle'].lower() in MUST and len((v['title'] or '').split())>2]
        todo.sort(key=lambda x:len(x[2]));got={}
        for (i,j,t,h),s in zip(todo,find([x[2] for x in todo],64) if todo else []):
            sp=ner.split(t,sorted(s));slot=TP.candidates_from_format(D[i]['handle'].lower(),t,sp) if D[i]['handle'].lower() in MUST else None
            g=graph.clean(ner.tidy(slot if slot is not None else [t[a:b] for a,b in B.in_title(t,sp,h)]),h,t,'')
            if g: got[i,j]=g
        for i,(f,d) in enumerate(zip(fs,D)):
            V=[{**v,'people':got.get((i,j),[])} for j,v in enumerate(d['videos'])]
            json.dump({'channel':guess[i][1],'handle':d['handle'],'subs':d.get('subs'),'host':hosts[i],'videos':V},open(WORK+'/'+os.path.basename(f),'w'),ensure_ascii=False)
        n+=len(fs);print(n,'channels',len(todo),'titles',round(time.time()-t0),flush=True)
def ABOUT(d):
    try: return json.load(open('/tmp/n/full/'+d['handle'][1:]+'.json')).get('about') or ''
    except OSError: return ''
def add(cands,dry=False):
    C={**{x['h'].lower():x for x in json.load(open(cands))},**MUST};here={json.load(open(f))['handle'].lower() for f in glob.glob('data/channels/*.json')};taken=set(M.HOSTS);R=[];seen=set()
    brands=set(graph.load(M.HERE/'data'/'brands.json',[]))
    for f in glob.glob(WORK+'/*.json'):
        d=json.load(open(f))
        if d['handle'].lower() in DROPS or d['handle'].lower() in here or DROP.search(d['channel']): continue
        w=collections.Counter(p[0] for v in d['videos'] for n in M.people_in(v['people']) if (p:=M.person(n)) and p[0] not in M.NEVER and (p[0] not in M.TALKED or M.sits_down(n,v['title'],'')))
        x=C.get(d['handle'].lower(),{});h=d['host']
        if h and M.plain_key(h) not in M.plain_key(d['channel']) and M.plain_key(h)!=M.plain_key(x.get('host') or ''):      # taken from the description, so it has to say who hosts
            full=json.load(open('/tmp/n/full/'+os.path.basename(f)));t=re.sub(r'\s+',' ',full.get('about') or x.get('d') or '');m=HOSTED.search(t[:900])
            if not m or M.plain_key(M.HONOR.sub('',m[1]))!=M.plain_key(h): d['host']=None
        if d['handle'].lower() in BRAND or d['handle'].lower() in MUST and not x.get('host') and min_of(d)==600: d['host']=None
        left=x.get('left',0);g=sum(bool(v['people']) for v in d['videos']);names={};per=collections.Counter()
        for v in d['videos']:
            ks=set()
            for n in M.people_in(v['people']):
                p=M.person(n)
                if p: ks.add(p[0]);names[p[0]]=p[1]
            per.update(ks)
        top=per.most_common(1)[0] if per else ('',0)
        own=set(re.findall(r'[a-z]{3,}',(d['channel']+' '+d['handle']+' '+(x.get('d') or '')+' '+ABOUT(d)).lower()));flat=re.sub(r'\W','',(d['channel']+d['handle']).lower())
        itsown=bool(top[0]) and (names[top[0]].lower().split()[-1] in own or re.sub(r'\W','',names[top[0]].lower()) in flat)
        if g>=12 and top[1]>=.35*g and (itsown or d['host'] and M.plain_key(d['host'])==top[0]):                               # someone in a third of the titles is the host
            if not d['host'] and d['handle'].lower() not in BRAND and not (d['handle'].lower() in MUST and min_of(d)==600): d['host']=names[top[0]]
            for v in d['videos']:
                v['people']=[n for n in v['people'] if not ((p:=M.person(n)) and p[0]==top[0])]
            w.pop(top[0],None);g=sum(bool(v['people']) for v in d['videos'])
        if CRIME.search(d['channel']+' '+(x.get('d') or '')):          # a crime story's victim isn't a guest, so only "with Jane Doe" counts there
            for v in d['videos']:
                v['people']=[n for n in v['people'] if re.search(rf"(?:\bwith|\bw/|\bft\.?|\bfeat\.?|\bfeaturing|\bguests?:?|\binterviews?|\bjoined by)\W+(?:\S+\s+){{0,4}}{re.escape(n)}|{re.escape(n)}\W+(?:interview|joins)",v['title'],re.I)]
            w=collections.Counter(p[0] for v in d['videos'] for n in M.people_in(v['people']) if (p:=M.person(n)));g=sum(bool(v['people']) for v in d['videos'])
        # someone in most of a brand's titles is its host, not its guest
        R.append((d,w,g,left))
    out=[];drop=0
    for d,w,g,left in sorted(R,key=lambda r:-(r[0]['subs'] or 0)):
        n=len(d['videos'])
        if d['handle'].lower() in MUST:
            if not w: drop+=1;continue
        elif len(w)<9 or g<.15*n: drop+=1;continue
        ids=frozenset(v['id'] for v in d['videos'][:30])
        name=d['host'] if d['host'] and M.plain_key(d['host']) not in taken and M.plain_key(d['host']) not in M.NEVER else brand(d['channel'])
        k=M.plain_key(name)
        if not k or k in taken: name=(d['channel']+' '+d['handle'])[:0] or re.sub(r'(?<=[a-z])(?=[A-Z])',' ',d['handle'][1:]);k=M.plain_key(name)
        if not k or k in taken: drop+=1;continue
        if name!=d['host']: brands.add(name)
        taken.add(k);out.append((name,{**d,'host':name},len(w),g,left))
    if not dry:
     for name,d,*_ in out: json.dump(d,open(f'data/channels/{name}.json','w'),ensure_ascii=False)
    if not dry: json.dump(sorted(brands),open('data/brands.json','w'),ensure_ascii=False)
    json.dump([[n,d['channel'],d['handle'],d['subs'],w,g,l] for n,d,w,g,l in out],open('/tmp/n/added.json','w'),ensure_ascii=False)
    print(len(out),'added',sum(o[4]>0 for o in out),'left-leaning,',drop,'dropped')
if sys.argv[1]=='read': read(*sys.argv[2:4])
else: add(sys.argv[2],len(sys.argv)>3)
