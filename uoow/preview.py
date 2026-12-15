import sys; sys.argv=['x','none']
import build as B
from PIL import Image
B.prep_freezes(); B.init_assets()
shots=[('n0',12.0),('n1',52.5),('n3',99.0),('n3',149.0),('n5',224.0),('n5',280.0),('n6',331.5)]
outs=[]
for name,t in shots:
    seg=dict(next(s for s in B.TL if s['name']==name)); a0=seg['a']
    seg['a']=t-1.0; seg['nf']=31; seg['o0']=0
    fr=[]
    B.HEAD[name]; B.render_N(seg, lambda f: fr.append(f))
    outs.append(fr[-1].convert('RGB'))
for name,t in [('c3',37.7)]:
    seg=dict(next(s for s in B.TL if s['name']==name)); seg['a']=t-0.5; seg['nf']=16; fr=[]
    B.render_C(seg, lambda f: fr.append(f)); outs.append(fr[-1].convert('RGB'))
sheet=Image.new('RGB',(960*2,540*4))
for k,im in enumerate(outs): sheet.paste(im.resize((960,540)),((k%2)*960,(k//2)*540))
sheet.save('preview.jpg',quality=85)
