"""Recreate the two original demonstration illustrations. Optional dependency: Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

folder = Path(__file__).resolve().parent / "raw" / "footage"
folder.mkdir(parents=True,exist_ok=True)
base = Image.new("RGB",(840,300),"#D9CBA5")
d = ImageDraw.Draw(base)
d.ellipse((98,26,149,77),fill="#D37B52")
d.polygon([(0,134),(67,95),(133,114),(248,78),(314,118),(400,82),(489,126),(602,90),(678,118),(760,94),(840,119),(840,197),(0,197)],fill="#92A499")
for i in range(10):
    x = 25+i*45
    y = 143-((i*13)%29)
    d.rectangle((x,y,x+32,165),fill=["#E8CA98","#C38360","#D8AC7C"][i%3])
    d.polygon([(x-3,y),(x+15,y-12),(x+35,y)],fill="#69544F")
    d.rectangle((x+8,y+6,x+13,y+13),fill="#294951")
d.rectangle((0,166,840,300),fill="#517C7C")
for i in range(45):
    x,y=(i*91)%838,173+(i*37)%124
    d.line((x,y,x+10+i%31,y),fill="#7D9C91",width=2)
d.line((525,75,525,222),fill="#2E4342",width=4)
d.polygon([(518,84),(518,201),(450,202)], fill="#B96144")
d.polygon([(531,87),(531,193),(588,194)], fill="#F9E3AD")
d.polygon([(445,207),(597,205),(576,224),(471,228)],fill="#25444C")
for name, region in [("wide",(0,0,840,300)),("close",(392,61,648,239))]:
    page=Image.new("RGB",(540,960),"#18343F")
    a=ImageDraw.Draw(page)
    a.rectangle((34,550,506,752),fill="#E3C895")
    art=base.crop(region).resize((460,190),Image.Resampling.LANCZOS)
    page.paste(art,(40,556))
    page.save(folder / (name+".png"))
