import glob, os, re, sys, wave, numpy as np
SR=44100
def load(p):
    w=wave.open(p); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float)/32768
    return a.reshape(-1,w.getnchannels())
def spec(m,t0,L):
    seg=m[t0:t0+L]*np.hanning(L); N=1<<20
    return np.abs(np.fft.rfft(seg,N))+1e-12, np.fft.rfftfreq(N,1/SR)
def estimate(x, midi, sustained, inst, kmax=None):
    """centesimi di scostamento dell'altezza percepita rispetto alla nota (A=440). Ritorna (cents, affidabilita)"""
    m=x.mean(axis=1); pk=np.max(np.abs(m))
    if pk<1e-5: return None,0
    i0=int(np.argmax(np.abs(m)>0.05*pk)); t0=i0+int(min(0.30 if sustained else 0.05, 0.2*(len(m)-i0)/SR)*SR)
    L=min(int(0.5*SR),len(m)-t0)
    S,f=spec(m,t0,L); df=f[1]; fexp=440*2**((midi-69)/12)
    # 1) grossolana: pettine armonico su ±200 c
    grid=np.arange(-200,200.1,2.0); sc=[]
    for c in grid:
        fc=fexp*2**(c/1200); s=0
        for k in range(1,6):
            fk=fc*k
            if fk>SR/2-200: break
            j=int(round(fk/df)); w=max(2,int(0.01*fk/df)); s+=S[j-w:j+w+1].max()/k**.5
        sc.append(s)
    c0=grid[int(np.argmax(sc))]
    # 2) fine: picchi delle prime armoniche (parabola sul log) vicino a k*f0
    vals=[]; ws=[]
    kmax=kmax or (3 if inst in ('Piano','Guitar') else 5)
    for k in range(1,kmax+1):
        fk=fexp*2**(c0/1200)*k
        if fk>SR/2-300: break
        lo=int(fk*2**(-35/1200)/df); hi=int(fk*2**(35/1200)/df)+1
        j=lo+int(np.argmax(S[lo:hi])); a,b,c_=np.log(S[j-1]),np.log(S[j]),np.log(S[j+1]); d=.5*(a-c_)/(a-2*b+c_)
        fr=(j+d)*df; vals.append(1200*np.log2(fr/(k*fexp))); ws.append(S[j])
    vals=np.array(vals); ws=np.array(ws)/max(ws)
    good=ws>0.05
    c=float(np.sum(vals[good]*ws[good])/np.sum(ws[good])) if good.any() else c0
    return c, float(np.std(vals[good])) if good.sum()>1 else 0
if __name__=='__main__':
    root=sys.argv[1]; thr=float(sys.argv[2]); rows=[]
    for p in sorted(glob.glob(root+'/**/*.wav',recursive=True)):
        if 'Percussioni' in p: continue
        parts=p.split('/'); inst=parts[-2]; kind='/'.join(parts[parts.index(os.path.basename(root))+1:-2]) if os.path.basename(root) in parts else parts[-3]
        midi=int(re.search(r' (\d{3}) ',os.path.basename(p)).group(1))
        c,sd=estimate(load(p),midi,'ustain' in p,inst); rows.append((kind,inst,midi,c,sd))
    import collections; per=collections.defaultdict(list)
    for k,i,m,c,sd in rows: per[(k,i)].append(c)
    for k,v in sorted(per.items()): print(k,'n=%d media %+.1f dev.st %.1f max|c| %.1f'%(len(v),np.mean(v),np.std(v),np.max(np.abs(v))))
    bad=[r for r in rows if abs(r[3])>thr]
    print('oltre %g c: %d su %d'%(thr,len(bad),len(rows)))
    for r in bad: print('  %-12s %-7s %3d %+6.1f c  (sd armoniche %.1f)'%r)
