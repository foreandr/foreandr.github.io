import json,glob,os,re,gzip,sys
sys.argv=['x','none'];os.chdir('/home/claude/social-graph');sys.path.insert(0,'.')
exec(open('add_more.py').read().split("if sys.argv[1]=='read'")[0])
N={}
for f in glob.glob('/tmp/n/names/*.json.gz'): N.update(json.load(gzip.open(f,'rt')))
H={'@capturingchristianity':'Cameron Bertuzzi','@thedeenshowtv':'Eddie Redzovic','@coachzahabi':'Firas Zahabi','@thejunkyardlovepodcast':'Jacob Rhines','@pfanderfilms':'Jay Smith','@fallontonight':'Jimmy Fallon','@theblackvault':'John Greenewald Jr.','@backstageconvos':'Lisa Ann','@lasttheory':'Mark Jeffery','@matanevenoff':'Matan Even','@interestingtimesnyt':'Ross Douthat','@firstwefeast':'Sean Evans','@weshuff':'Wesley Huff','@latenightseth':'Seth Meyers','@colbertlateshow':'Stephen Colbert','@thelatelateshow':'James Corden','@officialgrahamnorton':'Graham Norton','@niallferguson5684':'Niall Ferguson','@yuvalnoahharari':'Yuval Noah Harari','@mohammedhijab':'Mohammed Hijab','@mickwest':'Mick West','@annacramling':'Anna Cramling','@asrarrashidofficial':'Asrar Rashid','@kylebosman':'Kyle Bosman','@magnuscarlsen':'Magnus Carlsen','@themagnuscarlsen':'Magnus Carlsen','@dr.aliataie':'Ali Ataie','@bloggingtheology':'Paul Williams','@closertotruthtv':'Robert Lawrence Kuhn'}
OWN={'@coachzahabi':r'zahabi','@kindafunnygames':r'gregway','@mohammedhijab':r'hijab','@asrarrashidofficial':r'asrar rashid','@theblackvault':r'greenewald','@interestingtimesnyt':r'douthat','@weshuff':r'huff'}
LATE={'@latenightseth','@colbertlateshow','@thelatelateshow'};JUNK=re.compile(r"^(world number|my gm mom|class of|product manager|mcgill cares|hiwaraat|oxdeg|the vab|stanford legal|american veteran|full show)|\bbot$",re.I)
GAMES={'@themagnuscarlsen':r'interview|podcast|\btalks?\b|conversation|joins','@undertaker':r'^(?!.*\bvs\b)'}
taken={};F={}
for f in glob.glob('data/channels/*.json'): d=json.load(open(f));F[f]=d;taken[M.plain_key(d['host'])]=f
new={a[2].lower() for a in json.load(open('/tmp/n/added.json'))};brands=set(json.load(open('data/brands.json')));ch=0
for f,d in F.items():
    h=d['handle'].lower()
    if h not in new: continue
    b=json.dumps(d)
    for v in d['videos']:
        t=v['title'];p=[x for x in v['people'] if not JUNK.search(x) and not (h in OWN and re.search(OWN[h],x,re.I))]
        if h in GAMES and not re.search(GAMES[h],t,re.I): p=[]
        if h in LATE:
            s=[tuple(x) for x in N.get(t,[])]
            if s and min(s)[0]==0 and ' ' in t[:min(s)[1]]:
                s=sorted(s);g=[s[0]]
                for x in s[1:]:
                    if re.fullmatch(r"\s*(,|and|&|, and|, &)\s*",t[g[-1][1]:x[0]]): g.append(x)
                p=[t[a:b] for a,b in g if not re.search(r'seth|colbert|corden',t[a:b],re.I)]
            elif re.search(r'\bwith\b.*\b(in|from)\b',t): p=p[:0] if not re.search(r'\|',t) else p
        v['people']=p
    o=H.get(h)
    if o and d['host']!=o:
        k=M.plain_key(o)
        if k not in taken:
            brands.discard(d['host']);d['host']=o;taken[k]=1;os.remove(f);f='data/channels/'+o+'.json'
        else: print('two shows, kept as its own name:',o,d['host'])
    if json.dumps(d)!=b: json.dump(d,open(f,'w'),ensure_ascii=False);ch+=1
json.dump(sorted(brands),open('data/brands.json','w'),ensure_ascii=False);print(ch,'changed',len(glob.glob('data/channels/*.json')))
