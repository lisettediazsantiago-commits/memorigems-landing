import json, io, pikepdf
from pikepdf import parse_content_stream, unparse_content_stream
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter
pdfmetrics.registerFont(TTFont('R','/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Regular.ttf'))
pdfmetrics.registerFont(TTFont('B','/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Bold.ttf'))
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
SRC=os.path.join(ROOT,'public/littlegems/')
OUT=os.path.join(ROOT,'public/es/littlegems/hojas-pdf/'); os.makedirs(OUT,exist_ok=True)
os.chdir(os.path.join(ROOT,'scratch-littlegems'))
ORDER=['SpecialPersonGem','FriendshipGem','GrandparentGem','TodaysGem','ForeverGem','FeelingsGem']
ES={'SpecialPersonGem':'AlguienEspecial','FriendshipGem':'Amistad','GrandparentGem':'Abuelos','TodaysGem':'GemitaDeHoy','ForeverGem':'ParaSiempre','FeelingsGem':'Sentimientos'}
calls=json.load(open('calls.json'))
for i,name in enumerate(ORDER):
    pdf=pikepdf.open(SRC+f'LittleGems_{name}.pdf')
    pg=pdf.pages[0]
    ops=parse_content_stream(pg); out=[]; intext=False
    for operands,op in ops:
        o=str(op)
        if o=='BT': intext=True; continue
        if o=='ET': intext=False; continue
        if not intext: out.append((operands,op))
    pg.Contents=pdf.make_stream(unparse_content_stream(out))
    buf=io.BytesIO(); pdf.save(buf)
    ov=io.BytesIO(); c=canvas.Canvas(ov,pagesize=(612,792))
    for text,font,size,cx,cy,anchor,fill in calls[str(i)]:
        sz=size/2; c.setFont(font,sz); g=fill/255; c.setFillColorRGB(g,g,g)
        w=pdfmetrics.stringWidth(text,font,sz)
        # PIL 'm' vertical anchor = middle of ascender/descender; approximate baseline
        asc=pdfmetrics.getAscent(font,sz); dsc=pdfmetrics.getDescent(font,sz)
        by=792-cy/2-(asc+dsc)/2+8
        x=cx/2-w/2 if anchor=='mm' else cx/2
        c.drawString(x,by,text)
    c.save()
    base=PdfReader(io.BytesIO(buf.getvalue())); over=PdfReader(io.BytesIO(ov.getvalue()))
    p=base.pages[0]; p.merge_page(over.pages[0]); w=PdfWriter(); w.add_page(p)
    w.add_metadata({'/Title':f'LittleGems — {ES[name]}','/Lang':'es-PR'})
    with open(OUT+f'LittleGems_{ES[name]}.pdf','wb') as fh: w.write(fh)
print('done')
