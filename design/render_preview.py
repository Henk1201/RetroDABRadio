"""Render a static mockup using the production skin's actual geometry."""
from pathlib import Path
import base64
import html
import sys
import tempfile
import subprocess
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from RetroDABRadio.radio_skin import portable_skin, METER
bg=base64.b64encode((ROOT/"RetroDABRadio/radio_bg_photo.png").read_bytes()).decode()
skin=ET.fromstring(portable_skin())
widgets={x.get("name"):x for x in skin.findall("widget")}
parts=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1920" height="1080" viewBox="0 0 1920 1080">',f'<image width="1920" height="1080" xlink:href="data:image/png;base64,{bg}"/>',
'<defs><linearGradient id="cover" x2="1" y2="1"><stop stop-color="#f8c298"/><stop offset="1" stop-color="#51318e"/></linearGradient><linearGradient id="mot" x2="1" y2="1"><stop stop-color="#365b71"/><stop offset="1" stop-color="#16313c"/></linearGradient></defs>']
def rect(name):
    w=widgets[name]
    return tuple(map(int,w.get("position").split(",")+w.get("size").split(",")))
def t(x,y,txt,size=28,color="#e5f1f3",weight="normal",anchor="start"):
    parts.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(txt)}</text>')
def label(name,lines):
    w=widgets[name]; x,y,_,_=rect(name)
    size=int(w.get("font").split(";")[1]); color=w.get("foregroundColor")
    for j,line in enumerate(lines):
        t(x,y+size+j*(size+2),line,size,color)
def slot(name,fill):
    x,y,w,h=rect(name);parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" />');return x,y,w,h
for key,lines in {
    "key_red":["● Scherm zwart"],"key_green":["● Zoeken"],"key_yellow":["● Pakketten"],"key_blue":["● Zenderlijst"],
    "titolo":["van HUNEN DAB RADIO"],"satellite":["Astra 1 · 19,2° Oost"],"frequency":["11604 MHz V"],"sottotitolo":["WDR NRW"],
    "name":["Voorbeeldradio"],"where":["19.2E 11604V · WDR NRW"],"info":["DAB+ · 88 kbps","HE-AAC stereo · 48000 Hz"],
    "text":["Artiest","Titel van het nummer","Albumnaam"],"traffic":["Verkeer: voorbeeldmelding"],"status":["Luistert naar: Voorbeeldradio"]
}.items(): label(key,lines)
x,y,w,h=slot("station_logo","#edf5f2")
t(x+w/2,y+42,"RADIO",34,"#13262c","bold","middle");t(x+w/2,y+75,"DEMO",30,"#137d80","bold","middle")
x,y,w,h=slot("album","url(#cover)")
parts.append(f'<circle cx="{x+w/2}" cy="{y+h/2-9}" r="69" fill="#222342" opacity=".8"/><circle cx="{x+w/2}" cy="{y+h/2-9}" r="22" fill="#f3b77f"/>')
t(x+w/2,y+h-18,"ALBUMHOES",21,"#ffffff","bold","middle")
x,y,w,h=slot("slide","url(#mot)")
t(x+w/2,y+105,"DAB+",42,"#a3dce2","bold","middle");t(x+w/2,y+145,"Slideshow",25,"#fff","normal","middle")
for i,level in enumerate([8,12,22,17,28,12,25,30,18,8,21,27,15,9,20,13]):
    x=METER["x"]+i*METER["step"]
    parts.append(f'<rect x="{x}" y="{METER["base"]-level}" width="{METER["w"]}" height="{level}" fill="#75bbc7"/>')
x,y,w,h=rect("list")
parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#17252d"/>')
for i,name in enumerate(["Voorbeeldradio","WDR 2","WDR 3","WDR 4","WDR 5","COSMO","1LIVE"]):
    yy=y+50*i
    if i==0:parts.append(f'<rect x="{x}" y="{yy}" width="{w}" height="50" fill="#415e65"/>')
    t(x+15,yy+34,name,29)
t(1850,1051,"VOORBEELDWEERGAVE · GEEN LIVE ONTVANGST",20,"#85969d","normal","end")
parts.append("</svg>")
out=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as td:
    src=Path(td)/"preview.svg";src.write_text("".join(parts))
    subprocess.run(["inkscape",str(src),"--export-type=png","--export-filename="+str(out)],check=True)
