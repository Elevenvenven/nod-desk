"""Original millimetre vector paths for Shi Yi's Xiaoxing engraved badge.

No font lookup, bitmap tracing or network access. The four relief depths are
also the painting key for the optional colour transfer. Character © Yi Shi.
"""
from pathlib import Path
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
from shapely.geometry import Point, Polygon, LineString
from shapely.ops import unary_union
from shapely import affinity

HERE=Path(__file__).resolve().parent
from mark import strokes

COLOR={"ink":"#20383a","hair":"#282127","cheek":"#fa8179","gold":"#ffc329","sky":"#168cde"}
DEPTH={"ink":.36,"hair":.43,"cheek":.27,"gold":.20,"sky":.13}
# Positive x right, negative y down in the 3D model.
NAME_CENTER=(62.25,55.62)
BADGE_LEFT=10.60
BADGE_TOP=6.85
BADGE_SCALE=.217


class PolyPen(BasePen):
    """Flatten Bezier curves, preserving the exact end points."""
    def __init__(self):
        super().__init__(None)
        self.pts=[]
    def _moveTo(self,p):self.pts.append(p)
    def _lineTo(self,p):self.pts.append(p)
    def _curveToOne(self,a,b,c):
        d=self.pts[-1]
        for i in range(1,17):
            t=i/16;u=1-t
            self.pts.append(tuple(d[k]*u**3+3*a[k]*u*u*t+3*b[k]*u*t*t+c[k]*t**3 for k in (0,1)))
    def _closePath(self):pass


def figure(path,width=0):
    p=PolyPen()
    parse_path(path,p)
    return LineString(p.pts).buffer(width/2,quad_segs=6) if width else Polygon(p.pts).buffer(0)


def dot(x,y,w,h):
    return affinity.scale(Point(x,y).buffer(1,quad_segs=12),w,h)


def badge():
    # Rounded bob, two shallow breaks in the three tufts of hair, a low
    # side ponytail and a single small fang. The pin is below the right ear.
    outer=figure("M 59 4 C 82 3 103 20 107 42 C 112 59 107 72 100 80 C 98 84 96 86 93 87 C 82 96 70 100 54 100 C 36 100 24 94 17 86 C 10 84 6 77 7 70 C -1 55 2 39 10 26 C 22 8 42 0 59 4 Z")
    face=figure("M 22 51 C 30 57 39 53 43 43 C 47 54 51 58 56 58 C 64 58 70 48 71 42 C 75 53 83 55 90 50 C 89 61 90 70 87 76 C 86 86 72 96 54 96 C 36 96 24 85 23 75 C 21 66 22 57 22 51 Z")
    ear_l=figure("M 13 64 C 7 75 15 82 20 81 C 19 74 16 69 13 64 Z")
    ear_r=figure("M 99 64 C 104 73 100 80 92 81 C 93 75 96 68 99 64 Z")
    tail=figure("M 92 82 C 109 80 120 94 113 107 C 111 104 109 101 108 101 C 105 112 95 117 85 113 C 97 104 79 99 92 82 Z")
    eyes=unary_union([dot(39,65,3.55,4.6),dot(71,65,3.55,4.6),
                      figure("M 32 58 L 43 60.5",2.35),figure("M 66 56.5 C 70 52.5 74 52 77 55",2.4)])
    smile=unary_union([figure("M 50 77 C 55 78.5 60 77.5 64 74.5",2.8),
                       figure("M 58 77 L 61 81 L 64 74.5",2.45)])
    cheeks=unary_union([figure(f"M {x} 72.5 L {x+2.1} 70",2.95) for x in (26.5,32,77,82.5)])
    pin=dot(92,86,11,10.6)
    gold=figure("M 83 85 C 83.5 83 84 82 85 81 L 88 82.2 L 86.6 79 C 87.7 78.2 89 77.7 90.3 77.5 L 92 81 L 92.7 77.4 C 94 77.6 96 78 97.3 79 L 96 82.3 L 99 80.5 C 100.2 81.7 100.9 82.8 101 83.7 C 94 84.7 92 88 91.5 94.6 C 86 94 83.5 91.2 83 87.4 C 84.3 87 85.4 87 86.5 87 L 83 85 Z")
    sky=figure("M 93.7 94.5 C 94.3 88.7 96.8 86.6 101.3 86.2 C 101.1 88.1 100.3 89.7 99.4 90.3 L 97 89.7 L 98.1 92.1 C 96.8 93.3 95 94.2 93.7 94.5 Z")
    # Keep the yellow and blue regions separate from the surrounding dark
    # engraving. A round centre and asymmetric lobes read even at desk scale.
    gold=gold-dot(88,89,2.3,2.3)
    dark=unary_union([outer-face-ear_l-ear_r,tail,pin,eyes,smile])-gold-sky
    raw={"hair":dark,"cheek":cheeks,"gold":gold,"sky":sky}
    for label,shape in raw.items():
        g=affinity.scale(shape,BADGE_SCALE,-BADGE_SCALE,origin=(0,0))
        yield label,affinity.translate(g,BADGE_LEFT,-BADGE_TOP).simplify(.016,preserve_topology=True)


def signature():
    return unary_union([LineString([(x,-y) for x,y in pts]).buffer(w/2,quad_segs=7)
                        for pts,w in strokes(*NAME_CENTER,50)])


def path(g):
    polys=list(g.geoms) if hasattr(g,"geoms") else [g]
    def loop(r):
        return "M"+" L".join(f"{x:.4f} {-y:.4f}" for x,y in list(r.coords)[:-1])+" Z"
    return " ".join(loop(r) for p in polys for r in [p.exterior,*p.interiors])


def svg(items):
    return "".join(f'<path fill="{COLOR[k]}" fill-rule="evenodd" d="{path(g)}"/>' for k,g in items)


def export(items,output=HERE,revision="C2"):
    """Print at 100% from a vector PDF. The PNG renders use tinted resin or paint."""
    import cairosvg
    artwork=svg(items)
    shell='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm" viewBox="0 0 100 80">'
    (output/"Nod-detail.svg").write_text(shell+artwork+"</svg>",encoding="utf8")
    icon=svg(badge())
    (output/"Xiaoxing.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="26mm" height="26mm" viewBox="10.5 6.5 26 26">'+icon+"</svg>",encoding="utf8")
    page=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">']
    def label(x,y,size,text):
        page.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-size="{size}" fill="#173a39">{text}</text>')
    label(18,19,4.6,f"XIAOXING   /   NOD D1 {revision}      •      Yi Shi")
    label(18,27,3,"Optional clear decals. Print at actual size. Cut around the artwork, never across a port.")
    for j in range(2):
        y=36+j*94
        page.append(f'<g transform="translate(22,{y})">{artwork}</g>')
        for x,dy,dx,ey in [(22,y,-4,-4),(122,y,4,-4),(22,y+80,-4,4),(122,y+80,4,4)]:
            page.append(f'<path d="M{x+dx} {dy}H{x}V{dy+ey}" stroke="#778583" stroke-width=".15" fill="none"/>')
        page.append(f'<g transform="translate(131,{y})">{icon}</g>')
        page.append(f'<g transform="translate(131,{y+34})">{icon}</g>')
    label(18,237,3,"Trim each motif separately. Do not cover the microphone, windows, vents or speaker grille.")
    label(18,245,3,"Black and cream are the housing colours. Four-lobed yellow and two-lobed blue leaves mark the pin.")
    page.append('<path d="M20 259V263 M20 261H70 M70 259V263" stroke="#173a39" stroke-width=".22"/>')
    label(74,262,3.2,"50 mm   •   no scaling")
    label(18,279,3,"Original character Dong Xiaoxing © Yi Shi. Personal prototype.")
    page.append("</svg>")
    cairosvg.svg2pdf(bytestring="".join(page).encode(),write_to=str(output/"Nod-transfers.pdf"))
