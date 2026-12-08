"""Spanish LittleGems coloring sheets.
Run from the repo root:  python3 scripts/littlegems-es/render.py && python3 scripts/littlegems-es/mkpdf.py
render.py extracts the six English sheets from public/littlegems/color.html, erases the English
text (not the drawings), sets the Spanish below, and writes i18n/assets/es/tpl0-5.png.
mkpdf.py strips the text from the English vector PDFs and sets the same Spanish, writing
public/es/littlegems/hojas-pdf/. Edit the Spanish in SPEC (render.py), then run both.
Needs: pillow numpy scipy pikepdf pypdf reportlab, and the Comic Relief font."""
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy import ndimage
import os, sys, re as _re, base64
sys.path.insert(0, os.path.dirname(__file__))
from detect import lines_of
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
WORK=os.path.join(ROOT,'scratch-littlegems'); os.makedirs(WORK+'/src',exist_ok=True); os.makedirs(WORK+'/es',exist_ok=True)
_s=open(os.path.join(ROOT,'public/littlegems/color.html')).read()
for _i,_b in enumerate(_re.findall(r"src:'data:image/png;base64,([^']+)'",_s)): open(f'{WORK}/src/tpl{_i}.png','wb').write(base64.b64decode(_b))
os.chdir(WORK)
R='/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Regular.ttf'
B='/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Bold.ttf'
# per sheet: blocks = (line indices, spanish lines, bold, size, [optional x-limit])
SPEC={
0:[([0],["Alguien especial para mí"],1,56),([1,2],["Dibuja o colorea a alguien","que te quiere mucho."],0,50),([3],["¿Qué te encanta de esa persona?"],0,38)],
1:[([0],["Mi gema de la amistad"],1,56),([1,2],["¡Dibújate con tu mejor","amigo o amiga!"],0,50),([3],["Lo que más me gusta de mi amigo o amiga es..."],0,38)],
2:[([0],["Gema de abuelos"],1,56),([1,2],["¡Haz un dibujo tuyo con","tu abuela o tu abuelo!"],0,50),([3],["Algo que te enseñó"],0,38)],
3:[([0],["La gemita de hoy"],1,56),([1,2],["¿Qué fue lo mejor","de hoy?"],0,50),([3],["¿Por qué fue especial?"],0,38)],
4:[([0,1],["Un recuerdo que quiero","guardar para siempre."],1,54),([2,3],["Dibuja tu recuerdo","favorito."],0,48),([4],["¿Qué pasó en ese recuerdo?"],0,38)],
5:[([0],["Gema de los sentimientos"],1,56),([1,2],["Piensa en un sentimiento.","Luego dibuja esa cara."],0,50),([3],None,0,34)],
}
GREY=None
CALLS={}
def render(i):
    L,a=lines_of(i)
    img=Image.fromarray(a).convert('L')
    lab,n=ndimage.label(a<160)
    big=np.zeros_like(a,bool)
    for k,sl in enumerate(ndimage.find_objects(lab),1):
        h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start
        if h>=62 or w>=62: big|= (lab==k)
    big=ndimage.binary_dilation(big,iterations=3)
    arr=np.array(img)
    footer=L[-1]
    # grey of 'LittleGems' in footer
    fy0,fy1,fx0,fx1=footer[:4]
    reg=arr[fy0:fy1,fx0:fx0+150]; g=int(np.median(reg[reg<200])) if (reg<200).any() else 120
    def erase(l):
        y0,y1,x0,x1=l[0]-6,l[1]+6,l[2]-6,l[3]+6
        sub=arr[y0:y1,x0:x1]; m=~big[y0:y1,x0:x1]; sub[m]=255
    for idx,es,bold,size in SPEC[i]:
        for j in idx: erase(L[j])
    erase(footer)
    obst=ndimage.binary_dilation(arr<160,iterations=8)
    img=Image.fromarray(arr); d=ImageDraw.Draw(img)
    def put(text,cx,cy,bold,size,maxw):
        while True:
            f=ImageFont.truetype(B if bold else R,size); w=d.textlength(text,font=f)
            box=(int(cx-w/2)-2,int(cy-size*0.62),int(cx+w/2)+2,int(cy+size*0.62))
            hit=obst[max(box[1],0):box[3],max(box[0],0):box[2]].any()
            if (w<=maxw and not hit) or size<=22: break
            size-=2
        d.text((cx,cy),text,font=f,fill=0,anchor='mm'); CALLS.setdefault(i,[]).append((text,'B' if bold else 'R',size,cx,cy,'mm',0)); return size
    for idx,es,bold,size in SPEC[i]:
        ls=[L[j] for j in idx]
        if es is None:  # sheet 5 two questions side by side
            cy=(ls[0][0]+ls[0][1])/2
            put("¿Qué sentimiento era?",324,cy,0,size,420); put("¿Qué te hizo sentir así?",835,cy,0,size,520); continue
        cx=612 if idx[0] < 3 or (i==4 and idx[0]<4) else sum((l[2]+l[3])/2 for l in ls)/len(ls)
        maxw=1000
        if len(es)==len(ls): ys=[(l[0]+l[1])/2 for l in ls]
        else:
            top=ls[0][0]; step=(ls[0][1]-ls[0][0])*1.25; ys=[top+step*(k+0.5) for k in range(len(es))]
        s=min(put(t,cx,y,bold,size,maxw) for t,y in zip(es,ys)) if False else None
        for t,y in zip(es,ys): put(t,cx,y,bold,size,maxw)
    # footer: grey LittleGems + ' de ' + bold MemoriGems
    cy=(fy0+fy1)/2; fr=ImageFont.truetype(R,34); fb=ImageFont.truetype(B,34)
    parts=[("LittleGems",fr,g),(" de ",fr,0),("MemoriGems",fb,0)]
    tw=sum(d.textlength(t,font=f) for t,f,_ in parts); x=(fx0+fx1)/2-tw/2
    for t,f,c in parts:
        d.text((x,cy),t,font=f,fill=c,anchor='lm'); CALLS.setdefault(i,[]).append((t,'B' if f is fb else 'R',34,x,cy,'lm',c)); x+=d.textlength(t,font=f)
    img.save(f'es/tpl{i}.png',optimize=True)
for i in range(6): render(i)
import json, shutil; json.dump(CALLS,open('calls.json','w'),ensure_ascii=False)
os.makedirs(os.path.join(ROOT,'i18n/assets/es'),exist_ok=True)
for _i in range(6): shutil.copy(f'es/tpl{_i}.png', os.path.join(ROOT,f'i18n/assets/es/tpl{_i}.png'))
ims=[Image.open(f'es/tpl{i}.png').resize((408,528)) for i in range(6)]
c=Image.new('L',(408*3,528*2),255)
for i,im in enumerate(ims): c.paste(im,((i%3)*408,(i//3)*528))
c.save('contact-es.png')
