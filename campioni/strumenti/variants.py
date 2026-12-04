import glob, os, re, sys, wave, numpy as np
SR=44100; ROOT=sys.argv[1]
Q=60/90                                   # un quarto di foglio = 1 battito a 90 bpm (tempo di partenza dell'app) = 0,667 s
VAR=[("3-4 di quarto di foglio",.75),("1-2 di quarto di foglio",.5),("1-4 di quarto di foglio",.25)]
def load(p):
    w=wave.open(p); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float)/32768
    return a.reshape(-1,2)
def write(p,a):
    os.makedirs(os.path.dirname(p),exist_ok=True); w=wave.open(p,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(np.clip(np.round(a*32767),-32768,32767).astype(np.int16).tobytes()); w.close()
def cut(x, L, kind, inst):
    n=int(round(L*SR)); y=x[:n].copy()
    if len(y)<n: y=np.vstack([y,np.zeros((n-len(y),2))])
    # coda: dissolvenza a coseno rialzato, lunga il 45% della nota (almeno 40 ms): la nota "si chiude" invece di tagliarsi
    f=max(int((.25 if inst in ('Guitar','Piano') else .45)*n),int(.03*SR)); f=min(f,n-int(.01*SR))
    g=np.ones(n); t=np.linspace(0,1,f); g[n-f:]=0.5*(1+np.cos(np.pi*t))**1.2
    # in più, per i suoni che già decadono (piano, chitarra, basso pizzicato) la coda parte da un livello più basso: nessun "bump"
    y=y*g[:,None]; y[:int(.002*SR)]*=np.linspace(0,1,int(.002*SR))[:,None]
    # la nota accorciata non deve suonare più debole delle altre: riporto il picco a quello dell'originale
    pk0=np.abs(x[:n]).max(); pk1=np.abs(y).max()
    if pk1>0: y*=min(pk0/pk1,1.15)
    return y
cnt=0
for p in sorted(glob.glob(ROOT+'/One Shot/*/*.wav')+glob.glob(ROOT+'/Sustain/*/*.wav')):
    kind=p.split('/')[-3]; inst=p.split('/')[-2]; x=load(p)
    for name,fr in VAR:
        write(f"{ROOT}/{name}/{kind}/{inst}/{os.path.basename(p)}", cut(x,Q*fr,kind,inst)); cnt+=1
print(cnt,'file generati in',len(VAR),'cartelle; durate:',[round(Q*f,3) for _,f in VAR])
