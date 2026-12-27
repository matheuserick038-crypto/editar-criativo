import subprocess,sys,numpy as np,wave
src,out,alvo=sys.argv[1],sys.argv[2],float(sys.argv[3]); SR=48000
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',src,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,np.float32)
h=480; e=np.array([np.sqrt(np.mean(a[i:i+h]**2)) for i in range(0,len(a)-h,h)]); q=e<0.006
gaps=[];i=0
while i<len(q):
    if q[i]:
        j=i
        while j<len(q) and q[j]: j+=1
        if (j-i)>=20: gaps.append((i,j))
        i=j
    else: i+=1
print('silencios',[(round(x/100,2),round((y-x)/100,2)) for x,y in gaps])
mx=27 # pausa maxima 0.27s
keep=[];p=0;f=int(.008*SR)
for x,y in gaps:
    lim= 5 if x==0 else (mx if y<len(q)-2 else 25)
    if y-x>lim:
        c1=x+lim//2 if x else 0; c2=y-(lim-lim//2) if y<len(q)-2 else len(q)
        if x==0: c1=0;c2=y-lim
        keep.append((p*h,c1*h)); p=c2
keep.append((p*h,len(a)))
o=[]
for s,t in keep:
    k=a[s:t].copy()
    if len(k)<2*f: continue
    k[:f]*=np.linspace(0,1,f);k[-f:]*=np.linspace(1,0,f);o.append(k)
o=np.concatenate(o); d=len(o)/SR; T=max(1,d/alvo); print(src[-12:],'cortado',round(d,2),'tempo',round(T,3))
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-af',f'atempo={T:.4f}',out],input=o.astype(np.float32).tobytes())
