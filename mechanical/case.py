"""Nod C1 mechanical parts in mm. Board upper left = 0,0. Front of PCB = z0.
Uses local geometry and portrait paths. No network.
"""
from pathlib import Path
import json
import math
import manifold3d as m
from shapely.ops import unary_union

HERE=Path(__file__).resolve().parent
from geometry import (M,FRONT,SHEET,SLOT,TILT,FOOT,disc,rect,extrude,words,stand,
                       assembly_transform,write)
from identity import badge,signature,DEPTH,export

data=json.loads((HERE.parent/"hardware/board.json").read_text(encoding="utf8"))
assert data["rev"]=="C1"
parts=data["parts"]
holes=[(parts[f"H{i}"]["x"],parts[f"H{i}"]["y"]) for i in range(1,5)]
bar=[(parts[f"D{i}"]["x"],parts[f"D{i}"]["y"]) for i in range(301,313)]
status=[(parts[f"D{i}"]["x"],parts[f"D{i}"]["y"]) for i in range(2,6)]
assert status==[(64,4),(72,4),(80,4),(88,4)]
assert bar[0]==(33.2,67.8) and bar[-1]==(90.4,67.8)

# 74 x 106 mm, uncoated card. The information line remains above the PCB.
CARD_WIDTH=74
CARD_LENGTH=106
CARD_SLOT=1.20
CARD_DEPTH=2.0
CARD_TILT=12.0
CARD_Y=17.80


def paper(w,d,h,offset=0):
    return M.cube((w,d,h)).translate((-w/2,-d/2,0)).rotate((-CARD_TILT,0,0)).translate((0,CARD_Y+offset,CARD_DEPTH))


def foot():
    # Front wells for the nylon screws / small removed parts, two sides.
    body=stand()
    for x in (-30.5,30.5):
        body-=extrude(rect(x-7.0,15.25,x+7.0,22.85,2.6),1.65,4.55)
    # Open ends accommodate wide notes. 0.4–0.8 mm paper, no metal foils.
    body+=extrude(rect(-37.7,-22.65,37.7,-14.6,2.5),3.55,13.5)
    return body-paper(84,CARD_SLOT,16)


def cover():
    face=rect(0,0,100,80,4)
    # Right-facing and left-facing components share a single removable plate.
    cut=[rect(8.5,71.5,91.5,82),rect(-2,15.95,9.95,30.75,1.6),
         disc(93.5,13,2.9),rect(48.65,1.27,55.35,8.75,1.9)]
    for x,y in status:cut.append(disc(x,y,1.70))
    for x,y in bar:cut.append(rect(x-2.09,y-1.67,x+2.09,y+1.67,1.12))
    # The middle air slot is over the top port of the humidity sensor.
    for x,h in [(2.20,1.9),(4.2,2.85),(6.20,1.9)]:
        cut.append(rect(x-.58,65.6-h,x+.58,65.6+h,.56))
    for row in range(-2,3):
        for col in range(-3,4):
            dx,dy=2.8*(col+.5*(row%2)),2.5*row
            if math.hypot(dx,dy)<6.6:cut.append(disc(14.5+dx,51+dy,.925))
    screw=unary_union([disc(x,y,1.75) for x,y in holes])
    pillars=unary_union([disc(x,y,3.1) for x,y in holes])-screw
    outer=face-unary_union(cut)-screw
    slots=[]
    for i in range(192):
        p=parts[f"D{i+101}"]
        x,y=p["x"],p["y"]
        slots.append(rect(x-1.125,y-1.2,x+1.125,y+1.2,.25))
    matrix=unary_union(slots)
    assert len(matrix.geoms)==192
    mask=rect(37.45,10.45,87.05,47.65)-matrix
    body=extrude(outer-matrix,SHEET,FRONT)+extrude(mask,1.25,SHEET+.15)+extrude(pillars,0,SHEET+.2)
    # An opaque fence between every pair of coloured lamps. The bridge on
    # the single clear moulding runs above the fence, on the sheltered edge.
    walls=[rect(x-.33,66.40,x+.33,70.92) for x in [30.6+5.2*i for i in range(13)]]
    walls.append(rect(30.27,70.12,93.33,70.92))
    body+=extrude(unary_union(walls),2.30,SHEET+.13)
    # Four light wells. The MIC well has no shared transparent path.
    for x,y in status:
        body+=extrude(disc(x,y,3.67)-disc(x,y,2.87),1.4,SHEET+.12)
    # Isolate the optical module from the neighbouring amber pixels.
    body+=extrude(rect(48.6,9.04,55.4,9.82,.22),1.6,SHEET+.1)
    labels=unary_union([signature(),*[words(*v) for v in [
        (22.8,35.45,"XIAOXING",2.2,.40),(64,7.37,"MIC",1.66,.31),
        (72,7.37,"FREE",1.66,.31),(80,7.37,"FOCUS",1.66,.31),(88,7.37,"CALL",1.66,.31)
    ]]])
    art=[("ink",labels),*badge()]
    for kind,shape in art:
        assert outer.contains(shape) and not shape.intersects(matrix),kind
        body-=extrude(shape,FRONT-DEPTH[kind],FRONT+.11)
    export(art,HERE,"C1")
    return body


def diffuser():
    # SLA in frosted clear. Seat with 0.15 mm tape only on the flat spine.
    bridge=extrude(rect(31.15,64.62,92.45,66.10,.4),4.32,5.40)
    for x,y in bar:
        stem=rect(x-2.05,y-2.02,x+2.05,y+2.02,.70)
        key=rect(x-1.86,y-1.44,x+1.86,y+1.44,.94)
        bridge+=extrude(stem,2.68,5.4)+extrude(key,5.20,7.12)
    return bridge


def lens(x=0,y=0):
    # Optional separate turned/acrylic or resin inserts, four identical.
    return (extrude(disc(x,y,1.46),1.62,7.08)+extrude(disc(x,y,2.60),4.35,5.40))


def block(x,y,w,h,z,lo=0):
    return extrude(rect(x-w/2,y-h/2,x+w/2,y+h/2),lo,z)


def electronics(with_nuts=True):
    # Modelling envelopes with manufacturing margin, not vendor STEP.
    blocks=[extrude(rect(0,0,100,80,4),-1.6,0)]
    for ref,p in parts.items():
        if not p.get("lcsc"):continue
        if ref[0]=="D" and int(ref[1:])>=301:w,h,z=3.02,3.76,2.22
        elif ref[0]=="D" and int(ref[1:])>=101:w,h,z=1.1,1.9,1.1
        elif ref in ("D2","D3","D4","D5"):w,h,z=1.95,1.06,1.15
        elif ref[0] in "RC":
            w,h,z=(3.6,1.94,2.1) if "1206" in p["fp"] else (2.30,1.6,1.65) if "0805" in p["fp"] else (1.95,1.16,1.02)
            if p["rot"]%180:w,h=h,w
        else:
            w,h,z={
                "J1":(8.8,9.6,3.8),"U3":(18.5,25.9,3.75),"SP1":(15.6,15.6,4.5),
                "MK1":(4.2,3.2,1.4),"L1":(4.55,4.55,3.5),"U4":(6.2,6.2,1.2),
                "U8":(5.25,5.25,1.2),"U9":(2.25,4.25,1.4),"U10":(1.8,1.8,1),
                "U11":(5.2,6.4,2.1),"U5":(3.25,3.25,1.4)
            }.get(ref,(3.45,3.25,2.1))
        blocks.append(block(p["x"],p["y"],w,h,z))
    if with_nuts:
        for x,y in holes:
            blocks.append(extrude(disc(x,y,3.15),-5.2,-1.6))
    return M.batch_boolean(blocks,m.OpType.Add)


def inspect(base,front,rail):
    full=electronics()
    lenses=M.batch_boolean([lens(x,y) for x,y in status],m.OpType.Add)
    note=paper(CARD_WIDTH,.80,CARD_LENGTH)
    # 13.8 x 8.6 mm cable boot, no contact with the edge of the face.
    plug=block(-10.3,23.36,19.6,13.8,5.84,-2.76)
    checks={}
    def pair(name,a,b):
        checks[name]=round(abs((a^b).volume()),6)
    for name,part in [("fascia",front),("bar",rail),("indicators",lenses)]:
        pair("pcb_vs_"+name,full,part)
        pair("plug_vs_"+name,plug,part)
        pair(name+"_vs_stand",assembly_transform(part),base)
    pair("fascia_vs_bar",front,rail)
    pair("fascia_vs_indicators",front,lenses)
    pair("pcb_vs_stand",assembly_transform(full),base)
    pair("card_vs_stand",note,base)
    pair("card_vs_assembly",note,assembly_transform(full+front))
    assert max(checks.values())<.0001,checks
    return checks


if __name__=="__main__":
    base,front,rail=foot(),cover(),diffuser()
    report={"revision":"C1","name":"石佚  ·  YI SHI","mechanical_controls":0,
            "nominal_intersections_mm3":inspect(base,front,rail),
            "tilt_deg":TILT,"slot_mm":SLOT,"pcb_mm":1.60,"accessories":{"frosted_bar":1,"optional_indicator_lens":4},
            "card_mm":[CARD_WIDTH,CARD_LENGTH,.8],"card_tilt_deg":CARD_TILT,"card_gap_mm":CARD_SLOT,
            "stand":write("Nod-stand.stl",base,HERE),
            "fascia":write("Nod-fascia.stl",front.rotate((180,0,0)).translate((0,0,FRONT)),HERE),
            "bar":write("Nod-bar.stl",rail.translate((0,0,-2.68)),HERE),
            "indicator":write("Nod-lens.stl",lens().translate((0,0,-1.62)),HERE)}
    (HERE/"dimensions.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(report)
