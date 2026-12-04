"""1) misura l'altezza di ogni nota (due metodi) 2) la corregge leggermente con un ricampionamento 3) riscrive la libreria"""
import glob, os, re, sys, shutil, csv, wave, numpy as np
from scipy.signal import resample
from pitch2 import load, estimate, SR
SRC, DST = sys.argv[1], sys.argv[2]
def yin_c(x, midi, sustained):
    m=x.mean(axis=1); i0=int(np.argmax(np.abs(m)>0.05*np.abs(m).max()))+int((0.35 if sustained else 0.12)*SR)
    fe=440*2**((midi-69)/12); seg=m[i0:i0+int(0.25*SR)]
    if len(seg)<int(.12*SR): seg=m[max(0,len(m)-int(.25*SR)):]
    f,q=yin(seg,fe/1.5,fe*1.5); return 1200*np.log2(f/fe), q
def measure(x, midi, sustained, inst):
    cp,sd=estimate(x,midi,sustained,inst); how='armoniche'
    if cp is None: return 0.0,'silenzio',0,0
    if sd>=30:                                   # armoniche in disaccordo (basso one shot): conta l'energia delle prime due
        cp,sd=estimate(x,midi,sustained,inst,kmax=2); how='armoniche 1-2'
    if sd>=30 or abs(cp)>100: return 0.0,'incerto',cp,sd
    return cp,how,cp,sd
def write(p, a):
    os.makedirs(os.path.dirname(p),exist_ok=True)
    w=wave.open(p,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(np.clip(np.round(a*32767),-32768,32767).astype(np.int16).tobytes()); w.close()
rows=[]; MAXC=50
for p in sorted(glob.glob(SRC+'/*/*/*.wav')):
    parts=p.split('/'); kind=parts[-3]; inst=parts[-2]; name=os.path.basename(p)
    midi=int(re.search(r' (\d{3}) ',name).group(1)); sus='ustain' in kind
    x=load(p); c,how,cp,cy=measure(x,midi,sus,inst)
    cc=float(np.clip(c,-MAXC,MAXC)); apply=abs(cc)>=3.0
    y=x
    if apply:
        r=2**(cc/1200); n2=int(round(len(x)*r))              # più lungo = più grave: se suona alto (cc>0) allungo
        y=np.stack([resample(x[:,k],n2) for k in range(2)],axis=1)
        pk0,pk1=np.abs(x).max(),np.abs(y).max()
        if pk1>0: y*=pk0/pk1
    write(os.path.join(DST,kind,inst,name),y)
    rows.append((inst,kind,midi,name,round(cp if cp is not None else 0,1),round(cy,1),how,round(cc if apply else 0,1)))
for pdir in ('Percussioni',):
    if os.path.isdir(SRC+'/'+pdir): shutil.copytree(SRC+'/'+pdir, DST+'/'+pdir, dirs_exist_ok=True)
with open(DST+'/correzioni_altezza.csv','w',encoding='utf-8-sig') as f:
    wr=csv.writer(f,delimiter=';'); wr.writerow(['Strumento','Tipo','MIDI','File','Misura armoniche (cent)','Misura YIN (cent)','Metodo usato','Correzione applicata (cent)']); wr.writerows(rows)
inc=[r for r in rows if r[6]=='incerto']; big=[r for r in rows if abs(r[7])>=30]
print('note:',len(rows),' corrette:',sum(1 for r in rows if r[7]!=0),' incerte:',len(inc),' correzioni >=30c:',len(big))
for r in inc+big: print(r)

# --- Basso One Shot: le note 42-53 hanno armoniche in disaccordo (campione di partenza stonato di ~50 cent). Le rifaccio dal Sustain (intonato)
# dandogli l'inviluppo di un One Shot sano (note 54-58), così il timbro resta quello "pizzicato" ma l'altezza è giusta.
def envelope(x, win=441):
    m=np.abs(x).mean(axis=1); n=len(m)//win; e=np.array([m[i*win:(i+1)*win].max() for i in range(n)]); return e
ref=[]
for mi in range(54,59):
    x=load(f"{DST}/One Shot/Bass/Bass {mi:03d} {['Do','Do#','Re','Re#','Mi','Fa','Fa#','Sol','Sol#','La','La#','Si'][mi%12]}{mi//12-1}.wav")
    e=envelope(x); e=e/e.max(); ref.append(np.interp(np.linspace(0,len(e)-1,100),np.arange(len(e)),e))
ref=np.mean(ref,axis=0)
fixed=[]
for r in rows:
    if r[0]=='Bass' and r[1]=='One Shot' and (r[6]=='incerto' or abs(r[4])>=45):
        mi=r[2]; name=r[3]; s=load(f"{DST}/Sustain/Bass/{name}"); n=len(s)
        env_ref=np.interp(np.linspace(0,1,n),np.linspace(0,1,100),ref)
        es=envelope(s); es=np.interp(np.linspace(0,len(es)-1,n),np.arange(len(es)),es); es=np.maximum(es,es.max()*.2)
        y=s*(env_ref/es)[:,None]; y[:int(.003*SR)]*=np.linspace(0,1,int(.003*SR))[:,None]
        y*=(10**(-3/20))/np.abs(y).max(); write(f"{DST}/One Shot/Bass/{name}",y); fixed.append(mi)
print('Basso One Shot rifatto dal Sustain:',fixed)
