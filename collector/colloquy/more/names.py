"""Finds people's names in a list of video titles. python names.py IN.json.gz OUT.json.gz"""
import gzip,json,re,sys,time
from gliner import GLiNER
import torch
def whole(text, spans):
    out = []
    for a, b in sorted(spans):
        while a < b and not text[a].isalnum(): a += 1
        while a > 0 and (text[a - 1].isalnum() or text[a - 1] in "-'’" and a > 1 and text[a - 2].isalnum()): a -= 1
        while b < len(text) and text[b].isalnum(): b += 1
        if out and a <= out[-1][1] + 1 and not re.search(r"[^\w\s.'’\-]", text[out[-1][1]:a]): out[-1] = (out[-1][0], max(b, out[-1][1]))
        elif a < b: out.append((a, b))
    return out
T=json.load(gzip.open(sys.argv[1],'rt'));m=GLiNER.from_pretrained("urchade/gliner_small-v2.1");run=getattr(m,"inference",None) or m.batch_predict_entities
cpu=open('/proc/cpuinfo').read();fast='amx_bf16' in cpu;o={};t0=time.time();T.sort(key=len);print(len(T),'titles',torch.get_num_threads(),'threads','amx' if fast else '')
for i in range(0,len(T),1024):
    P=T[i:i+1024]
    with torch.autocast("cpu",dtype=torch.bfloat16,enabled=fast): R=run(P,["person"],threshold=.5,batch_size=32)
    for t,r in zip(P,R): o[t]=whole(t,[(e["start"],e["end"]) for e in r])
    print(i+len(P),round(time.time()-t0),flush=True)
with gzip.open(sys.argv[2],'wt') as f: json.dump(o,f,ensure_ascii=False)
