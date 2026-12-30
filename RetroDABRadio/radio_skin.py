"""Original van HUNEN radio layout, shared by native and portable receivers.

All geometry uses a 1920x1080 canvas. The cabinet occupies (60,140,1110,740).
Its blank glass display spans roughly (91,418)-(1138,819).
The station logo sits above the square album art, with a meter below.
The optional broadcast slide and radio text flank that column.
"""
from .layout import scaled, xy

PANEL = "#17252d"
TEXT = "#e5f1f3"
ACCENT = "#9cdae3"
MUTED = "#bfd0d4"
GOLD = "#f3d09b"
ART = (500, 539, 230, 230)
LOGO = (480, 430, 270, 100)
SLIDE = (790, 539, 230, 230)
NATIVE_ART = ART
NATIVE_LOGO = LOGO
CABINET_DISPLAY = (91, 418, 1047, 401)
PORTABLE_LIST = (1220, 598, 610, 385)
NATIVE_LIST = (1220, 438, 610, 545)
# Full-HD logical coordinates for the portable real-PCM meter.
METER = dict(x=477, step=18, w=12, base=804, h=30, full_hd=True)


def box_size(rect):
    return xy(rect[2], rect[3])


def _geo(rect):
    x,y,w,h=rect
    return 'position="%d,%d" size="%d,%d"' % (x,y,w,h)


def _label(name,rect,font=30,color=TEXT,bg=PANEL):
    return ('<widget name="%s" %s font="Regular;%d" foregroundColor="%s" '
            'backgroundColor="%s" transparent="1" zPosition="2" />') % (
                name,_geo(rect),font,color,bg)


def _pix(name,rect):
    return '<widget name="%s" %s zPosition="3" alphatest="on" />' % (name,_geo(rect))


def _list(rect):
    return ('<widget name="list" %s font="Regular;30" itemHeight="50" scrollbarMode="showOnDemand" '
            'backgroundColor="%s" foregroundColor="%s" backgroundColorSelected="#415e65" '
            'foregroundColorSelected="#ffffff" zPosition="2" />') % (_geo(rect),PANEL,TEXT)


def _keys(native):
    names=('redlabel','greenlabel','yellowlabel','bluelabel') if native else (
        'key_red','key_green','key_yellow','key_blue')
    return [
        _label(names[0],(60,28,410,62),31,"#ff7777","#101010"),
        _label(names[1],(485,28,310,62),31,"#65ec76","#101010"),
        _label(names[2],(810,28,340,62),31,"#ffe45c","#101010"),
        _label(names[3],(1165,28,695,62),31,"#71bfff","#101010"),
    ]


def _start(name):
    return [
        '<screen name="%s" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#101010" title="van HUNEN DAB Radio">' % name,
        '<widget name="background" position="0,0" size="1920,1080" zPosition="-1" />',
    ]


def portable_skin(nbar=16):
    parts=_start("VanHunenPortableRadio")+_keys(False)
    parts += [
        _label("titolo",(1220,162,610,52),36,ACCENT),
        _label("satellite",(1220,237,610,42),32,MUTED),
        _label("frequency",(1220,280,610,42),30,MUTED),
        _label("sottotitolo",(1220,324,610,43),29,GOLD),
        _label("name",(1220,370,610,54),38,TEXT),
        _label("where",(1220,430,610,58),24,MUTED),
        _label("info",(1220,490,610,104),24,TEXT),
        _list(PORTABLE_LIST),
        _pix("album",ART),
        _pix("station_logo",LOGO),
        _pix("slide",SLIDE),
        _label("text",(124,539,330,230),29,TEXT,"#080808"),
        _label("traffic",(84,903,1060,46),26,"#ffe45c"),
        _label("status",(84,952,1060,48),27,TEXT),
    ]
    for i in range(nbar):
        x=METER["x"]+i*METER["step"]
        parts.append('<widget name="vu%d" position="%d,%d" size="%d,2" backgroundColor="#75bbc7" zPosition="2" />'%(i,x,METER["base"]-2,METER["w"]))
    return scaled("".join(parts+["</screen>"]))


def native_skin():
    parts=_start("RetroDABRadio")+_keys(True)
    parts += [
        _label("header",(1220,162,610,52),36,ACCENT),
        _label("satellite",(1220,237,610,42),32,MUTED),
        _label("frequency",(1220,280,610,42),30,MUTED),
        _label("package",(1220,324,610,43),29,GOLD),
        _label("station",(1220,370,610,58),38,TEXT),
        _list(NATIVE_LIST),
        _pix("art",NATIVE_ART),
        _pix("station_logo",NATIVE_LOGO),
        _label("info",(124,539,330,230),28,TEXT,"#080808"),
    ]
    return scaled("".join(parts+["</screen>"]))
