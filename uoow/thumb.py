import sys; sys.argv=['x','none']
import build as B
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
import numpy as np, math
TW,TH=1280,720
def base(t, box):
    src=Image.open(f'th/f_{t}.png').convert('RGB')
    patch=src.crop((60,150,470,205)).resize((410,70)).filter(ImageFilter.GaussianBlur(8))
    src.paste(patch,(60,82))
    im=src.crop(box).resize((TW,TH),Image.LANCZOS)
    im=ImageEnhance.Contrast(im).enhance(1.12); im=ImageEnhance.Color(im).enhance(1.12); im=ImageEnhance.Sharpness(im).enhance(1.3)
    im=im.convert('RGBA')
    # bottom-left dark gradient for text
    g=np.zeros((TH,TW,4),np.uint8); yy,xx=np.mgrid[0:TH,0:TW]
    a=np.clip((yy/TH-0.45)/0.55,0,1)*np.clip(1.25-xx/TW,0,1)*210
    g[...,3]=a.astype(np.uint8); im.alpha_composite(Image.fromarray(g))
    return im
def bars(im, kicker, lines, y_bottom=660, x=40, size=84):
    d=ImageDraw.Draw(im); ft=B.font('eb',size); fk=B.font('b',38)
    hs=size+26; y=y_bottom-hs*len(lines)
    kw=d.textlength(kicker,font=fk)
    d.rectangle([x,y-62,x+kw+34,y-6],fill=B.PET+(235,)); d.text((x+17,y-34),kicker,font=fk,fill=B.TEAL,anchor='lm')
    for i,l in enumerate(lines):
        tw=d.textlength(l,font=ft); yy=y+i*hs
        d.rectangle([x,yy,x+tw+40,yy+hs-6],fill=B.PET+(230,))
        d.text((x+20,yy+(hs-6)/2),l,font=ft,fill=B.WHITE,anchor='lm')
def logo(im):
    lg=B.scale_to_h(B.colorize(B.LOGO_H,B.WHITE),54); im.alpha_composite(lg,(40,30))
def arrow(im, p0, p1, bend=0.35, col=(235,40,52), w=22):
    # quadratic curve with arrowhead
    lay=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    (x0,y0),(x1,y1)=p0,p1; mx,my=(x0+x1)/2,(y0+y1)/2; nx,ny=-(y1-y0),(x1-x0)
    cx,cy=mx+nx*bend,my+ny*bend
    pts=[((1-t)**2*x0+2*(1-t)*t*cx+t*t*x1,(1-t)**2*y0+2*(1-t)*t*cy+t*t*y1) for t in [i/60 for i in range(61)]]
    for (a,b) in zip(pts[:-6],pts[1:-5]): d.line([a,b],fill=col,width=w)
    ex,ey=pts[-1]; px,py=pts[-8]; ang=math.atan2(ey-py,ex-px); L=60
    hd=[(ex,ey),(ex-L*math.cos(ang-0.5),ey-L*math.sin(ang-0.5)),(ex-L*math.cos(ang+0.5),ey-L*math.sin(ang+0.5))]
    d.polygon(hd,fill=col)
    sh=lay.copy(); a=np.array(sh); a[...,:3]=0; sh=Image.fromarray(a).filter(ImageFilter.GaussianBlur(6))
    im.alpha_composite(sh,(4,6)); im.alpha_composite(lay)
# A: frame 47 (Neto hands up + Gkay)
a=base('47',(420,110,420+1920,110+1080))
logo(a); bars(a,'BBB 27 JÁ TEM DONA?',['O PLANO','DO NETO'],size=92)
a.convert('RGB').save('thumb_A.jpg',quality=95)
# B: frame 49 (Neto close)
b=base('49',(150,40,150+2133,40+1200))
logo(b); bars(b,'NETO X GKAY',['ELE VAI LIGAR','PRA VOTAR?!'],size=82)
b.convert('RGB').save('thumb_B.jpg',quality=95)
