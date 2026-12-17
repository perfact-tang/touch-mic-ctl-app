"""Render the five bars from the Android launcher at desktop icon sizes."""
from pathlib import Path
from PIL import Image, ImageDraw
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
im = Image.new('RGBA',(1080,1080))
draw = ImageDraw.Draw(im)
draw.rounded_rectangle((48,48,1032,1032),radius=235,fill='#171B1E')
for x, half in [(31,4),(42,15),(54,26),(66,15),(77,4)]:
    draw.rounded_rectangle((10*x-32,508-half*10,10*x+32,572+half*10),radius=32,fill='#BDF784')
im.resize((256,256),Image.Resampling.LANCZOS).save(out/'touchmic.png')
im.save(out/'touchmic.ico',sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
folder=out/'TouchMic.iconset'
folder.mkdir(exist_ok=True)
for n in (16,32,128,256,512):
    for scale in (1,2):
        im.resize((n*scale,n*scale),Image.Resampling.LANCZOS).save(
            folder/('icon_%dx%d%s.png' % (n,n,'@2x' if scale==2 else '')))
