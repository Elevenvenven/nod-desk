"""Nod M1 magnetic back for the C1 board. Millimetres, XY viewed from the front.
Positive W is away from the PCB back. No magnets or glue touch the PCB.
"""
from pathlib import Path
import json
import math
import manifold3d as m
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import unary_union
from case import (M,disc,rect,extrude,words,write,holes,assembly_transform,electronics,
                  foot,paper,CARD_WIDTH,CARD_LENGTH,FRONT)

HERE=Path(__file__).resolve().parent
PCB=1.60
PILLAR=9.65
JOIN=11.65
STOP=12.15
SEAT=13.35
PLATE=16.75
WALL=1.05
FILM=.30
DISC_D,DISC_H=15.,3.
POCKET=15.70
MAG=[(11.35,21.3),(88.65,21.3),(37.,54.8),(63.,54.8)]
BOLT=25.
BORE=3.55
NUT_AF=5.90
NUT_HEIGHT=2.40
R=10.0
TAIL=15.98


def hexagon(x,y,flat):
    return Polygon([(x+flat/math.sqrt(3)*math.cos(i*math.pi/3),-y+flat/math.sqrt(3)*math.sin(i*math.pi/3)) for i in range(6)])


def circles(places,r):
    return unary_union([disc(x,y,r) for x,y in places])


def arc(a,b,c,d):
    """Cubic curve joined to the four peripheral standoffs."""
    line=[]
    for j in range(29):
        t=j/28
        x,y=[(1-t)**3*a[i]+3*t*(1-t)**2*b[i]+3*t*t*(1-t)*c[i]+t**3*d[i] for i in [0,1]]
        line.append((x,-y))
    return LineString(line)


def plan():
    # Curved arms keep the bottom 8.5 mm clear across the desk stand.
    l,r,bl,br=holes
    a,b,c,d=MAG
    ribs=[arc(l,(4.5,15),(9,12),a),arc(b,(91,12),(95.5,15),r),
          arc(bl,(4.5,53),(5,59),c),arc(d,(95,59),(95.5,53),br),
          arc(a,(30,22),(37,43),d),arc(b,(70,22),(63,43),c),
          arc(a,(12,39),(14,51),c),arc(b,(88,39),(86,51),d),
          arc(c,(43,57),(57,57),d)]
    bar=unary_union([s.buffer(3.42,quad_segs=8) for s in ribs])
    return unary_union([bar,circles(MAG,R),circles(holes,4.23),rect(36.3,32.5,63.7,42.6,4.9)]).simplify(.008)


def holder():
    bores=circles(holes,BORE/2)
    plate=plan()-bores
    inner=extrude(plate,PILLAR,JOIN)
    # Only these four annular lands contact the board.
    for x,y in holes:
        inner+=extrude(disc(x,y,3.05)-bores,0,PILLAR+.35)
        inner+=extrude(disc(x,y,3.90)-bores,3.55,PILLAR+.24)
    # Locating bosses close the bottom of each pocket. They leave the same
    # 3.55 mm envelope for the disc while increasing the nut floor to 1.70.
    inner+=extrude(circles(MAG,7.25),JOIN-.2,STOP)
    # Outer cup roofs face the steel. Open from the PCB side during assembly.
    outer=extrude(plate,JOIN,JOIN+2.35)
    for x,y in MAG:
        outer+=extrude(disc(x,y,R),JOIN,PLATE)
        outer-=extrude(disc(x,y,POCKET/2),JOIN-.2,PLATE-WALL)
    for x,y in holes:
        outer+=extrude(disc(x,y,4.23)-bores,JOIN,TAIL)
        outer-=extrude(hexagon(x,y,NUT_AF),SEAT,TAIL+.25)
    # Seen when removed from the wall. Text mirrored into the rear view.
    label=words(50,37.6,"NOD / M1",3.05,.52)
    from shapely import affinity
    label=affinity.scale(label,xfact=-1,origin=(50,0))
    outer-=extrude(label,JOIN+1.95,JOIN+2.50)
    return inner,outer


def on_board(obj):
    return obj.mirror((0,0,1)).translate((0,0,-PCB))


def check(inner,outer):
    # Test worst-size discs (15.1 x 3.1 mm), nominal PCB and fasteners.
    discs=extrude(circles(MAG,7.55),PLATE-WALL-3.1,PLATE-WALL)
    pads=extrude(circles(MAG,9),PLATE,PLATE+FILM)
    nuts=extrude(unary_union([hexagon(x,y,5.55) for x,y in holes]),SEAT,SEAT+NUT_HEIGHT)
    tail=BOLT-PCB-FRONT
    shafts=extrude(circles(holes,1.53),0,tail)
    reference=electronics(with_nuts=False)
    assembled=inner+outer+discs+nuts+pads+shafts
    bodies=assembly_transform(on_board(assembled))
    checks={}
    def pair(name,a,b):
        checks[name]=round(abs((a^b).volume()),6)
    pair("inner_outer",inner,outer)
    pair("inner_magnets",inner,discs)
    pair("outer_magnets",outer,discs)
    pair("outer_nuts",outer,nuts)
    pair("shaft_frame",shafts,inner+outer)
    pair("electronics_frame",reference,on_board(inner+outer))
    pair("outside_contact",inner+outer+nuts+shafts,extrude(rect(-5,-5,105,85),PLATE+.01,PLATE+2))
    pair("stand_with_back",foot(),bodies)
    pair("note_with_back",paper(CARD_WIDTH,.8,CARD_LENGTH),bodies)
    pair("desk_plane",M.cube((220,220,8)).translate((-110,-110,-8)),bodies)
    # A disc must be blocked against both directions once clamped.
    assert (discs.translate((0,0,.45))^outer).volume()>300
    assert (discs.translate((0,0,-1.00))^inner).volume()>300
    # Check the straight-in insertion path with both parts held apart.
    pair("disc_insertion",outer,extrude(circles(MAG,7.55),0,PLATE-WALL))
    pair("nut_insertion",outer,extrude(unary_union([hexagon(x,y,5.55) for x,y in holes]),SEAT,25))
    assert SEAT-JOIN>=1.60
    assert tail>SEAT+NUT_HEIGHT and tail<PLATE
    def clearance_to(shape):
        return min(math.hypot(max(0,shape.distance(Point(x,-y))-7.55),PCB+STOP) for x,y in MAG)
    distances={"closest_magnet_to_antenna_region_mm":round(clearance_to(rect(18,0,36.5,6.7)),2),
               "closest_magnet_to_speaker_region_mm":round(clearance_to(rect(6.7,43.2,22.3,58.8)),2),
               "closest_magnet_to_inductor_region_mm":round(clearance_to(rect(22,31.1,26.6,35.7)),2),
               "screw_tip_recess_mm":round(PLATE-tail,2),
               "table_clearance_mm":round(bodies.bounding_box()[2],3)}
    print(checks,distances)
    assert max(checks.values())<.0001,checks
    assert distances["closest_magnet_to_antenna_region_mm"]>=15
    assert distances["closest_magnet_to_speaker_region_mm"]>=15
    assert distances["table_clearance_mm"]>1.0
    return checks,distances


def build():
    inner,outer=holder()
    checks,distances=check(inner,outer)
    results={"product":"Nod C1","option":"M1","disc_centres_front_xy_mm":MAG,"bolt_centres_front_xy_mm":holes,
             "disc_nominal_mm":[DISC_D,DISC_H],"disc_count":len(MAG),"pocket_mm":[POCKET,round(PLATE-WALL-STOP,2)],
             "roof_mm":WALL,"nut_floor_mm":round(SEAT-JOIN,2),"keeper_height_mm":STOP,
             "split_mm":JOIN,"anti_slip_pad_mm":[18,FILM],"nominal_rear_depth_mm":PLATE,
             "pcb_back_to_steel_mm":PLATE+FILM,"nominal_screw_with_fascia_mm":BOLT,
             "intersection_mm3":checks,"nominal_clearances":distances,
             "inner":write("Nod-M1-keeper.stl",inner.mirror((0,0,1)).translate((0,0,STOP)),HERE),
             "outer":write("Nod-M1-shell.stl",outer.translate((0,0,-JOIN)),HERE),
             "limits":"Nominal geometry only. No load, slip, drop, RF, audio, heat or print testing."}
    (HERE/"M1.json").write_text(json.dumps(results,indent=2)+"\n")
    print(results["inner"],results["outer"])


if __name__=="__main__":
    build()
