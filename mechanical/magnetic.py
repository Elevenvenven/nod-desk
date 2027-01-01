"""Nod M3 magnetic back for the C3 board. Millimetres, XY viewed from the front.
Positive W is away from the PCB back. No magnets or glue touch the PCB.
"""
from pathlib import Path
import json
import math
import manifold3d as m
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import unary_union
from case import (M,disc,rect,extrude,words,write,parts,holes,assembly_transform,electronics,
                  foot,paper,CARD_WIDTH,CARD_LENGTH,FRONT)

HERE=Path(__file__).resolve().parent
PCB=1.60
PILLAR=9.25
JOIN=11.25
STOP=13.50
SEAT=12.95
PLATE=18.10
WALL=1.05
FILM=.30
DISC_D,DISC_H=15.,3.
POCKET=15.70
MAG=[(24.5,18.),(75.5,18.),(11.75,55.2),(88.25,55.2),(33.,103.),(67.,103.)]
BOLT=25.
BORE=3.70
NUT_AF=5.90
NUT_HEIGHT=2.40
R=10.0
TAIL=15.98
POINTS={k:(p['x'],p['y']) for k,p in parts.items() if k.startswith('TP')}
assert set(POINTS)=={f"TP{i}" for i in range(1,26)}
PROBE_DIAMETER=2.0
PROBE_LENGTH=22.
PROBE_MARGIN=.65


def tool_volume():
    return extrude(circles(POINTS.values(),PROBE_DIAMETER/2+PROBE_MARGIN),0,PROBE_LENGTH)


def hexagon(x,y,flat):
    return Polygon([(x+flat/math.sqrt(3)*math.cos(i*math.pi/3),-y+flat/math.sqrt(3)*math.sin(i*math.pi/3)) for i in range(6)])


def circles(places,r):
    return unary_union([disc(x,y,r) for x,y in places])


def arc(a,b,c,d):
    """Cubic curve joined to the six peripheral standoffs."""
    line=[]
    for j in range(29):
        t=j/28
        x,y=[(1-t)**3*a[i]+3*t*(1-t)**2*b[i]+3*t*t*(1-t)*c[i]+t**3*d[i] for i in [0,1]]
        line.append((x,-y))
    return LineString(line)


def plan():
    # Keep support arms inboard at the upper corners, outboard at the lower
    # stand edges. Leave the two I2C buses and the audio bank unobstructed.
    l,r,bl,br,ll,rr=holes
    a,b,c,d,e,f=MAG
    ribs=[arc(bl,(4.5,86),(4.5,119),ll),arc(br,(95.5,86),(95.5,119),rr),
          arc(bl,(14,81),(25,97),e),arc(br,(86,81),(75,97),f),
          arc(e,(41,97),(59,97),f),arc(l,(9.5,9.25),(14,10.7),a),arc(b,(86,10.7),(90.5,9.25),r),
          arc(bl,(4.5,64),(5,59),c),arc(d,(95,59),(95.5,64),br),
          arc(a,(23,31),(20,43),c),arc(b,(77,31),(80,43),d),
          arc(a,(38,41),(62,29),d),arc(b,(62,41),(38,29),c)]
    bar=unary_union([s.buffer(3.42,quad_segs=8) for s in ribs])
    frame=unary_union([bar,circles(MAG,R),circles(holes,4.23),rect(36.3,30.2,63.7,40.3,4.9)])
    # Add local rims to the four channels that cross ribs. Join adjacent
    # probe openings so the print has no fragile fins between the pads.
    def slot(start,end):
        return LineString([(x,-y) for x,y in (POINTS[start],POINTS[end])]).buffer(2.05)
    cut=unary_union([slot("TP3","TP4"),slot("TP22","TP23"),
                     disc(*POINTS["TP5"],2.05),disc(*POINTS["TP21"],2.05)])
    return ((frame|cut.buffer(1.35))-cut).simplify(.008)


def holder():
    bores=circles(holes,BORE/2)
    plate=plan()-bores
    inner=extrude(plate,PILLAR,JOIN)
    # Only these six annular lands contact the board.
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
    label=words(50,35.25,"NOD / M3",3.05,.52)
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
    apertures=[(parts[f"D{i}"]["x"],parts[f"D{i}"]["y"]) for i in range(313,317)]
    pair("rear_halo_paths",assembled,extrude(circles(apertures,5),0,22))
    pair("rear_probe_clearance",assembled,tool_volume())
    pair("inner_outer",inner,outer)
    pair("inner_magnets",inner,discs)
    pair("outer_magnets",outer,discs)
    pair("outer_nuts",outer,nuts)
    pair("shaft_frame",shafts,inner+outer)
    pair("electronics_frame",reference,on_board(inner+outer))
    pair("outside_contact",inner+outer+nuts+shafts,extrude(rect(-5,-5,105,143),PLATE+.01,PLATE+2))
    base=foot()
    pair("stand_with_back",base,bodies)
    # Check an extra 0.30 mm shift towards the desk, then the desk slot,
    # not just the ideal pose. The board stays registered to the M3 axes.
    pair("stand_vertical_margin",base,bodies.translate((0,0,-.30)))
    pair("stand_lateral_margin",base,bodies.translate((.30,0,0)))
    pair("note_with_back",paper(CARD_WIDTH,.8,CARD_LENGTH),bodies)
    pair("note_margin",paper(CARD_WIDTH,1.2,CARD_LENGTH,-.40),bodies)
    pair("desk_plane",M.cube((220,220,8)).translate((-110,-110,-8)),bodies)
    # A disc must be blocked against both directions once clamped.
    assert (discs.translate((0,0,.45))^outer).volume()>300
    assert (discs.translate((0,0,-1.00))^inner).volume()>300
    # Check the straight-in insertion path with both parts held apart.
    pair("disc_insertion",outer,extrude(circles(MAG,7.55),0,PLATE-WALL))
    pair("nut_insertion",outer,extrude(unary_union([hexagon(x,y,5.55) for x,y in holes]),SEAT,25))
    assert SEAT-JOIN>=1.60
    assert tail-SEAT-NUT_HEIGHT>.75 and PLATE-tail>1.5
    def clearance_to(shape):
        return min(math.hypot(max(0,shape.distance(Point(x,-y))-7.55),PCB+STOP) for x,y in MAG)
    distances={"closest_magnet_to_antenna_region_mm":round(clearance_to(rect(18,0,36.5,6.7)),2),
               "closest_magnet_to_speaker_region_mm":round(clearance_to(rect(6.7,43.2,22.3,58.8)),2),
               "closest_magnet_to_boost_mm":round(clearance_to(rect(15.75,82.35,22.05,88.65)),2),
               "closest_magnet_to_inductor_region_mm":round(clearance_to(rect(22,31.1,26.6,35.7)),2),
               "screw_tip_recess_mm":round(PLATE-tail,2),
               "thread_beyond_nut_mm":round(tail-SEAT-NUT_HEIGHT,2),
               "table_clearance_mm":round(bodies.bounding_box()[2],3)}
    print(checks,distances)
    assert max(checks.values())<.0001,checks
    assert distances["closest_magnet_to_antenna_region_mm"]>=15
    assert distances["closest_magnet_to_speaker_region_mm"]>=15
    assert distances["table_clearance_mm"]>1.0
    return checks,distances


def fastener_fit():
    # Acceptance limits on measured parts, not assumed vendor tolerances.
    # SEAT is measured with the two printed parts closed. The PCB, fascia
    # and the assembled frame each contribute exactly once to each stack.
    bolt=.20
    fascia=.15
    pcb=.16
    seat=.15
    nut=.05
    depth=.15
    tail=BOLT-PCB-FRONT
    reach=tail-SEAT-NUT_HEIGHT-(bolt+fascia+pcb+seat+nut)
    recess=PLATE-tail-(depth+bolt+fascia+pcb)
    assert reach>0 and recess>1.0
    return {"measured_plus_minus_mm":{"bolt":bolt,"fascia":fascia,"pcb":pcb,"assembled_seat":seat,
                                     "nut":nut,"assembled_depth":depth},
            "min_beyond_nut_mm":round(reach,2),"min_recess_mm":round(recess,2)}


def build():
    inner,outer=holder()
    checks,distances=check(inner,outer)
    results={"product":"Nod C3","option":"M3","disc_centres_front_xy_mm":MAG,"bolt_centres_front_xy_mm":holes,
             "disc_nominal_mm":[DISC_D,DISC_H],"disc_count":len(MAG),"pocket_mm":[POCKET,round(PLATE-WALL-STOP,2)],
             "roof_mm":WALL,"nut_floor_mm":round(SEAT-JOIN,2),"keeper_height_mm":STOP,
             "nut_seat_mm":SEAT,"bore_mm":BORE,"pad_material":"Matte high-friction silicone with adhesive",
             "pad_centring_tolerance_mm":.35,"access_front_xy_mm":POINTS,
             "probe_shaft_diameter_max_mm":PROBE_DIAMETER,"probe_reach_min_mm":PROBE_LENGTH,
             "probe_clearance_radial_mm":PROBE_MARGIN,
             "split_mm":JOIN,"anti_slip_pad_mm":[18,FILM],"nominal_rear_depth_mm":PLATE,
             "pcb_back_to_steel_mm":round(PLATE+FILM,2),"nominal_screw_with_fascia_mm":BOLT,
             "fastener_acceptance":fastener_fit(),
             "intersection_mm3":checks,"nominal_clearances":distances,
             "inner":write("Nod-M3-keeper.stl",inner.mirror((0,0,1)).translate((0,0,STOP)),HERE),
             "outer":write("Nod-M3-shell.stl",outer.mirror((0,1,0)).translate((0,0,-JOIN)),HERE),
             "limits":"Nominal geometry only. No load, slip, drop, RF, audio, heat or print testing."}
    (HERE/"M3.json").write_text(json.dumps(results,indent=2)+"\n")
    print(results["inner"],results["outer"])


if __name__=="__main__":
    build()
