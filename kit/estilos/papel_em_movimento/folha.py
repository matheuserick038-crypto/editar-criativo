import sys,glob
from PIL import Image,ImageDraw
v=sys.argv[1];fs=sorted(glob.glob(f'q/{v}-*.jpg'));c=8;w,h=240,427
S=Image.new('RGB',(c*w,-(-len(fs)//c)*h),'#888')
for i,f in enumerate(fs):
    im=Image.open(f).resize((w-4,h-4));ImageDraw.Draw(im).text((4,4),f[-9:-4],fill='red');S.paste(im,(i%c*w,i//c*h))
S.save(f'q/folha-{v}.jpg',quality=88)
