"""Nod C3 mechanical parts in mm. Board upper left = 0,0. Front of PCB = z0.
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
assert data["rev"]=="C3"
parts=data["parts"]
holes=[(parts[f"H{i}"]["x"],parts[f"H{i}"]["y"]) for i in range(1,7)]
bar=[(parts[f"D{i}"]["x"],parts[f"D{i}"]["y"]) for i in range(301,313)]
status=[(parts[f"D{i}"]["x"],parts[f"D{i}"]["y"]) for i in range(2,6)]
assert status==[(64,4),(72,4),(80,4),(88,4)]
assert bar[0]==(33.2,67.8) and bar[-1]==(90.4,67.8)

# 74 x 164 mm, uncoated card. The information line remains above the PCB.
CARD_WIDTH=74
CARD_LENGTH=164
CARD_SLOT=1.20
CARD_DEPTH=2.0
CARD_TILT=12.0
CARD_Y=20.0

# The optical screen is a thin adhesive diffuser at the exit plane, not a
# smoked filter below the rim. The stock has a matte, non-adhesive outer face.
SCREEN_CENTER=(62.25,29.05)
SCREEN_WIDTH,SCREEN_HEIGHT=51.,39.
SCREEN_GAUGE=.20
SCREEN_TOL=.25  # Combined edge location error, including cutting and placement.
WINDOW_X,WINDOW_Y=1.075,1.10


def screen_area(dx=0,dy=0):
    x,y=SCREEN_CENTER
    w,h=SCREEN_WIDTH/2+dx,SCREEN_HEIGHT/2+dy
    return rect(x-w,y-h,x+w,y+h)


def screen_geometry():
    return extrude(screen_area(),FRONT,FRONT+SCREEN_GAUGE)


def screen_template():
    # A separate full-size template prevents printing dark outlines on the film.
    w,h=SCREEN_WIDTH,SCREEN_HEIGHT
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm" viewBox="0 0 100 80">
    <g fill="#173a39" font-family="sans-serif" text-anchor="middle">
    <text x="50" y="7" font-size="3.4">NOD C3   /   DIFFUSER   /   1:1</text>
    <text x="50" y="12" font-size="2.3">Print on paper at 100% and measure the 50 mm line.</text>
    <rect x="{50-w/2}" y="{37-h/2}" width="{w}" height="{h}" fill="none" stroke="#173a39" stroke-width=".16"/>
    <text x="50" y="36" font-size="4.1">{w:g} x {h:g} mm</text>
    <text x="50" y="41" font-size="2.6">CUT TO LINE CENTRE</text>
    <text x="50" y="62" font-size="2.5">Use separate adhesive opal PET. Keep all printing off the film.</text>
    <path d="M25 67V71 M25 69H75 M75 67V71" fill="none" stroke="#173a39" stroke-width=".16"/>
    <text x="50" y="75" font-size="2.8">50 mm</text></g></svg>'''
    (HERE/"Nod-diffuser.svg").write_text(svg+"\n",encoding="utf8")


def screen_specs():
    return dict(width_mm=SCREEN_WIDTH,height_mm=SCREEN_HEIGHT,
                top_left_mm=[round(v,2) for v in (SCREEN_CENTER[0]-SCREEN_WIDTH/2,SCREEN_CENTER[1]-SCREEN_HEIGHT/2)],
                film_including_adhesive_mm=SCREEN_GAUGE,thickness_tolerance_mm=.05,
                max_combined_edge_error_mm=SCREEN_TOL,window_mm=[2*WINDOW_X,2*WINDOW_Y],
                nominal_web_mm=[round(3.1-2*w,2) for w in [WINDOW_X,WINDOW_Y]],
                material="Adhesive opal diffuser PET, matte outside. No opaque printing.",
                sample_targets={"haze_min_percent":90,"visible_transmission_min_percent":50,
                                "ambient_lux":[300,500],"range_cm":60,"angles_deg":[-45,-30,0,30,45],
                                "patterns":["single lit pixel","checkerboard","expression"]},
                limits="Aperture and coverage only. Contrast, bleed, brightness and off-axis legibility are unmeasured.")


def paper(w,d,h,offset=0):
    return M.cube((w,d,h)).translate((-w/2,-d/2,0)).rotate((-CARD_TILT,0,0)).translate((0,CARD_Y+offset,CARD_DEPTH))


def foot():
    # Front wells for the nylon screws / small removed parts, two sides.
    body=stand()
    for x in (-30.5,30.5):
        body-=extrude(rect(x-7.0,15.25,x+7.0,22.85,2.6),1.65,4.55)
    # Open ends accommodate wide notes. 0.4–0.8 mm paper, no metal foils.
    body+=extrude(rect(-37.7,-24.75,37.7,-17.25,2.5),3.55,13.5)
    return body-paper(84,CARD_SLOT,16)


# Removable display. Seat the flex before bonding on a nonconductive shim.
# The glass may slide ±0.80 mm in X and ±0.50 in Y at assembly.
EP_X,EP_Y=25.5,93.0
EP_WINDOW=rect(30.0,93.3,85.5,121.9,1.5)
NFC=(13.3,107.4)
TAG_DEPTH=.70
TAG_RADIUS=11.55

def insert_checks(front,base):
    # Check worst panel location and thickness plus backing, and the exposed
    # tail from the right of the closed connector. The tongue IN J2 is excluded.
    glass=block(55.1,107.6,61.0,30.4,2.05,.40)
    flex=block(19.75,107.4,10.45,13.1,1.55,.25)
    tag=extrude(disc(*NFC,11.15),FRONT-TAG_DEPTH,FRONT+.15)
    aa=rect(32.0,94.45,83.55,120.55)
    assert EP_WINDOW.contains(aa)
    e=electronics(False)
    checks={"glass_pcb":(glass,e),"flex_pcb":(flex,e),"display_face":(glass+flex,front),
            "display_stand":(assembly_transform(glass+flex),base),
            "nfc_face":(tag,front),"nfc_electronics":(tag,e),"viewing_axis":(extrude(aa,2.1,9),front)}
    volumes={name:round(abs((a^b).volume()),6) for name,(a,b) in checks.items()}
    assert max(volumes.values())<.0001,volumes
    return volumes

def cover():
    face=rect(0,0,100,138,4)
    # Right-facing and left-facing components share a single removable plate.
    cut=[rect(8.5,129.5,91.5,140),EP_WINDOW,rect(-2,15.95,9.95,30.75,1.6),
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
        slots.append(rect(x-WINDOW_X,y-WINDOW_Y,x+WINDOW_X,y+WINDOW_Y,.25))
    matrix=unary_union(slots)
    assert len(matrix.geoms)==192
    mask=rect(37.05,10.00,87.45,48.10)-matrix
    # 0.90-0.95 mm grid ribs extend to within 0.35 mm of the LED
    # envelope. Require the adhesive sheet to cover every exit with a
    # continuous seating land even at the specified alignment tolerance.
    inward=screen_area(-SCREEN_TOL,-SCREEN_TOL)
    outward=screen_area(SCREEN_TOL,SCREEN_TOL)
    assert inward.contains(matrix.buffer(.80))
    assert outer.contains(outward.buffer(.25)), "screen overlaps a port"
    body=extrude(outer-matrix,SHEET,FRONT)+extrude(mask,1.45,SHEET+.15)+extrude(pillars,0,SHEET+.2)
    # Front pocket presents the antenna to the phone. Ferrite faces the PCB.
    body-=extrude(disc(*NFC,TAG_RADIUS),FRONT-TAG_DEPTH,FRONT+.1)
    body-=extrude(words(13.3,91.5,"TAP",2.55,.45),FRONT-.40,FRONT+.1)
    body-=extrude(words(13.3,123.0,"NFC",2.05,.38),FRONT-.40,FRONT+.1)
    body-=extrude(words(54.5,84.1,"N O D   /   C 3",2.35,.42),FRONT-.40,FRONT+.1)
    # An opaque fence between every pair of coloured lamps. The bridge on
    # the single clear moulding runs above the fence, on the sheltered edge.
    walls=[rect(x-.40,66.40,x+.40,70.92) for x in [30.6+5.2*i for i in range(13)]]
    walls.append(rect(30.27,70.12,93.33,70.92))
    body+=extrude(unary_union(walls),2.30,SHEET+.13)
    # Four light wells. The MIC well has no shared transparent path.
    for x,y in status:
        body+=extrude(disc(x,y,3.67)-disc(x,y,2.87),1.4,SHEET+.12)
    # Isolate the optical module from the neighbouring amber pixels.
    body+=extrude(rect(48.6,9.04,55.4,10.20,.22),1.6,SHEET+.1)
    labels=unary_union([signature(),*[words(*v) for v in [
        (22.8,35.45,"XIAOXING",2.2,.40),(64,7.37,"MIC",1.66,.31),
        (72,7.37,"FREE",1.66,.31),(80,7.37,"FOCUS",1.66,.31),(88,7.37,"CALL",1.66,.31)
    ]]])
    art=[("ink",labels),*badge()]
    for kind,shape in art:
        assert outer.contains(shape) and not shape.intersects(outward),kind
        body-=extrude(shape,FRONT-DEPTH[kind],FRONT+.11)
    export(art,HERE,"C3")
    screen_template()
    return body


def diffuser():
    # SLA in frosted clear. Seat with 0.15 mm tape only on the flat spine.
    bridge=extrude(rect(31.15,64.62,92.45,66.10,.4),4.32,5.40)
    for x,y in bar:
        stem=rect(x-1.86,y-1.95,x+1.86,y+1.95,.70)
        key=rect(x-1.73,y-1.31,x+1.73,y+1.31,.81)
        bridge+=extrude(stem,2.68,5.4)+extrude(key,5.20,7.12)
    return bridge


def lens(x=0,y=0):
    # Optional separate turned/acrylic or resin inserts, four identical.
    return (extrude(disc(x,y,1.46),1.62,7.08)+extrude(disc(x,y,2.60),4.35,5.40))


def block(x,y,w,h,z,lo=0):
    return extrude(rect(x-w/2,y-h/2,x+w/2,y+h/2),lo,z)


def electronics(with_nuts=True):
    # Modelling envelopes with manufacturing margin, not vendor STEP.
    blocks=[extrude(rect(0,0,100,138,4),-1.6,0)]
    for ref,p in parts.items():
        if not p.get("lcsc"):continue
        if ref in ("D313","D314","D315","D316"):w,h,z=6.1,3.,.75
        elif ref in ("D6","D7","D8"):w,h,z=4.,1.9,1.7
        elif ref[0]=="D" and int(ref[1:])>=301:w,h,z=3.02,3.76,2.22
        elif ref[0]=="D" and int(ref[1:])>=101:w,h,z=1.1,1.9,1.1
        elif ref in ("D2","D3","D4","D5"):w,h,z=1.95,1.06,1.15
        elif ref[0] in "RC":
            w,h,z=(3.6,1.94,2.1) if "1206" in p["fp"] else (2.30,1.6,1.65) if "0805" in p["fp"] else (1.95,1.16,1.02)
            if p["rot"]%180:w,h=h,w
        else:
            w,h,z={
                "J2":(6.8,16.4,2.25),"L2":(6.3,6.3,4.7),"U12":(3.1,2.6,1.15),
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
    checks=insert_checks(front,base)
    def pair(name,a,b):
        checks[name]=round(abs((a^b).volume()),6)
    for name,part in [("fascia",front),("bar",rail),("indicators",lenses)]:
        pair("pcb_vs_"+name,full,part)
        pair("plug_vs_"+name,plug,part)
        pair(name+"_vs_stand",assembly_transform(part),base)
    pair("fascia_vs_bar",front,rail)
    pair("fascia_vs_screen",front,screen_geometry())
    pair("fascia_vs_indicators",front,lenses)
    pair("pcb_vs_stand",assembly_transform(full),base)
    pair("card_vs_stand",note,base)
    pair("card_vs_assembly",note,assembly_transform(full+front))
    assert max(checks.values())<.0001,checks
    return checks


if __name__=="__main__":
    base,front,rail=foot(),cover(),diffuser()
    report={"revision":"C3","name":"石佚  ·  YI SHI","mechanical_controls":0,"screen":screen_specs(),
            "epd":{"top_left_mm":[EP_X,EP_Y],"size_mm":[59.2,29.2,1],"nominal_shim_mm":.65,"window_mm":[30,93.3,85.5,121.9]},
            "nfc":{"centre_mm":NFC,"radius_mm":TAG_RADIUS,"depth_mm":TAG_DEPTH,"label_diameter_mm":22},
            "nominal_intersections_mm3":inspect(base,front,rail),
            "tilt_deg":TILT,"slot_mm":SLOT,"pcb_mm":1.60,"accessories":{"frosted_bar":1,"optional_indicator_lens":4},
            "card_mm":[CARD_WIDTH,CARD_LENGTH,.8],"card_tilt_deg":CARD_TILT,"card_gap_mm":CARD_SLOT,"card_y_mm":CARD_Y,
            "stand":write("Nod-stand.stl",base,HERE),
            "fascia":write("Nod-fascia.stl",front.rotate((180,0,0)).translate((0,0,FRONT)),HERE),
            "bar":write("Nod-bar.stl",rail.translate((0,0,-2.68)),HERE),
            "indicator":write("Nod-lens.stl",lens().translate((0,0,-1.62)),HERE)}
    (HERE/"dimensions.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(report)
