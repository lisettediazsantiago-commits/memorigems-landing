from PIL import Image
import numpy as np
from scipy import ndimage
def lines_of(i, tol=90):
    a=np.array(Image.open(f'src/tpl{i}.png').convert('L'))
    lab,n=ndimage.label(a<160)
    comps=[]
    for sl in ndimage.find_objects(lab):
        h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start
        if h<62 and w<62 and h*w>12: comps.append([sl[0].start,sl[0].stop,sl[1].start,sl[1].stop,1])
    comps.sort()
    changed=True; L=comps
    while changed:
        changed=False; out=[]
        for c in L:
            for o in out:
                ov=min(c[1],o[1])-max(c[0],o[0])
                if ov>0.5*min(c[1]-c[0],o[1]-o[0]) and c[2]<o[3]+tol and c[3]>o[2]-tol:
                    o[0]=min(o[0],c[0]);o[1]=max(o[1],c[1]);o[2]=min(o[2],c[2]);o[3]=max(o[3],c[3]);o[4]+=c[4];changed=True;break
            else: out.append(c[:])
        L=out
    return sorted([l for l in L if l[4]>=5]), a
if __name__=="__main__":
    for i in range(6):
        L,_=lines_of(i); print(i); [print('   ',l) for l in L]
