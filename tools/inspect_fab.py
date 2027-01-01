"""Cross-check copper/mask from the exported Gerber archive, not the CAD scene.
Also builds 30 px/mm manufacturing previews in the PCB coordinate system.
"""
from pathlib import Path
import io
import json
import tempfile
import warnings
import zipfile
import cairosvg
from PIL import Image
from gerbonara import GerberFile,ExcellonFile
from gerbonara.utils import MM

HERE=Path(__file__).resolve().parents[1]/"hardware"
data=json.loads((HERE/"board.json").read_text(encoding="utf8"))
assert data["rev"]=="C3" and data["name"]=="BL-D1"
TARGET=HERE.parent/"media"
TARGET.mkdir(exist_ok=True)
proof=[]


def emit(label):
    print(label)
    proof.append(label)


def render(objects,x,y,w,h,ppm,flip=False):
    # X right, Y down (and mirror around PCB centre for rear view).
    t='translate(100 0) scale(-1 1)' if flip else ''
    svg=f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w*ppm}" height="{h*ppm}">
    <g transform="{t} translate(-50 -40) scale(1 -1)">{objects}</g></svg>"""
    return cairosvg.svg2png(bytestring=svg.encode())


def check_dark(layer,x,y,w,h):
    objects="".join(str(t) for t in layer.svg_objects(svg_unit=MM,fg="black",bg="white"))
    png=render('<rect x="50" y="-178" width="100" height="138" fill="white"/>'+objects,x-w/2,y-h/2,w,h,200)
    # Raster guard across even-polarity polygons, 5 micrometre sample interval.
    p=Image.open(io.BytesIO(png)).convert("L")
    return sum(p.histogram()[:128])


def process(folder):
    files={p.suffix:p for p in folder.glob("*") if p.suffix!=".drl"}
    layers={e:GerberFile.open(files[e]) for e in [".gtl",".g1",".g2",".gbl",".gto",".gbo",".gts",".gbs",".gtp"]}
    for e in [".gtl",".g1",".g2",".gbl",".gtp",".gts"]:
        w,h=(.86,1.50) if e in (".gtl",".gtp",".gts") else (1.5,1.5)
        n=check_dark(layers[e],4.2,65.6,w,h)
        assert n==0,(e,"Unexpected central copper, paste or mask opening under SHT4x",n)
    emit("PASS U10 die centre clear of top copper, paste and mask openings over 0.86 x 1.50 mm.")
    emit("PASS U10 body 1.50 x 1.50 mm over no inner or bottom copper. Sample spacing 5 um.")
    for e in (".gtl",".g1",".g2",".gbl"):
        n=check_dark(layers[e],27.25,3.0,17.4,5.6)
        assert n==0,(e,"antenna",n)
    emit("PASS all four layers clear over 17.40 x 5.60 mm below the radio antenna.")
    drills=[]
    for f in folder.glob("*.drl"):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",SyntaxWarning)
            d=ExcellonFile.open(f)
        for a in d.objects:
            if a.tool.diameter<.32:continue  # tented or filled on assembled PCB
            if hasattr(a,"x"):
                drills.append(f'<circle cx="{a.x}" cy="{a.y}" r="{a.tool.diameter/2}" fill="#122326"/>')
            else:
                drills.append(f'<path d="M{a.x1} {a.y1} L{a.x2} {a.y2}" stroke="#122326" stroke-width="{a.tool.diameter}" stroke-linecap="round"/>')
    assert len(drills)==37
    for x in [14,38,62,86]:
        drills.append(f'<rect x="{50+x-1.85}" y="-168.15" width="3.7" height="3.3" rx=".5" fill="#122326"/>')
    for side,exts in [("front",[".gtl",".gto",".gts"]),("back",[".gbl",".gbo",".gbs"])]:
        base="#10372e"
        art=f'<rect x="50" y="-178" width="100" height="138" rx="4" fill="{base}"/>'
        for e,color in zip(exts,["#205344","#f7f4e6","#e5bb68"]):
            art+="".join(str(t) for t in layers[e].svg_objects(svg_unit=MM,fg=color,bg=base))
        img=render(art+"".join(drills),0,0,100,138,30,side=="back")
        (TARGET/f"PCB-{side}.png").write_bytes(img)
        proof_image=Image.open(io.BytesIO(img))
        assert proof_image.size==(3000,4140)
        if side=="front":
            assert proof_image.getpixel((1017,1989))[:3]==(229,187,104)
    emit("PASS rendered 1:1 board proportions from actual Gerber copper, mask openings, silkscreen and 37 exposed holes/slots.")
    emit("LIMIT Board colours are illustrative. These local tests do not replace factory review.")
    (HERE/"fabrication-check.txt").write_text("\n".join(proof)+"\n",encoding="utf8")


if __name__=="__main__":
    if not __debug__:raise SystemExit("Use python without -O")
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(HERE.parent/"manufacturing/BL-D1-C3-Gerber.zip") as z:
            assert len(z.namelist())==14 and all(Path(f).name==f for f in z.namelist())
            z.extractall(folder)
        process(Path(folder))
