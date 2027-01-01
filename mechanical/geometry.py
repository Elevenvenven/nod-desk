"""Printable desk stand and removable face. Millimetres, board top-left origin.
The cover is exported face-down, the stand foot-down. No supports inside pixels.
"""
from pathlib import Path

import manifold3d as m
import numpy as np
import trimesh
from shapely.geometry import box, Point, LineString
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

here=Path(__file__).resolve().parent
M=m.Manifold
FRONT=7.25
SHEET=5.55
TILT=12
SLOT=2.15
FOOT=4.6
def disc(x,y,r):
    return Point(x,-y).buffer(r,quad_segs=14)


def rect(x1,y1,x2,y2,r=0):
    q=box(x1+r,-y2+r,x2-r,-y1-r)
    return q.buffer(r,quad_segs=12) if r else q


def extrude(g,z0,z1):
    polys=list(g.geoms) if hasattr(g,"geoms") else [g]
    contours=[]
    for poly in polys:
        p=orient(poly,sign=1)
        contours.extend(np.asarray(r.coords)[:-1] for r in [p.exterior,*p.interiors])
    return M.extrude(m.CrossSection(contours),z1-z0).translate((0,0,z0))


# Single-line engraved legends: 2 x 4 unit vector font, self-contained.
glyph={
 "A":["0401102124","0222"],"B":["040020222404","0222"],"C":["20000424"],
 "D":["04001021231404"],"E":["20000424","0212"],"F":["040020","0222"],
 "H":["0004","2024","0222"],"I":["0020","1014","0424"],"K":["0004","200224"],"L":["000424"],
 "M":["0400122024"],"N":["04002420"],"O":["0004242000"],"P":["0400202202"],
 "3":["00202404","0212"],"R":["0400202202","1224"],"S":["200002222404"],"T":["0020","1014"],
 "U":["00042420"],"V":["001420"],"W":["0004122420"],"Y":["001220","1214"],
 "1":["011014","0424"],"2":["002022020424"],"/":["0420"],"X":["0024","2004"],"G":["200004242212"]
}


def words(x,y,s,h=2.45,t=.44):
    assert all(c in glyph or c==" " for c in s)
    scale=h/4
    span=3.5
    polys=[]
    for i,c in enumerate(s):
        x0=x+((i-(len(s)-1)/2)*span-1)*scale
        for seg in glyph.get(c,[]):
            path=[(x0+scale*int(a),-y+scale*(2-int(b))) for a,b in zip(seg[::2],seg[1::2])]
            polys.append(LineString(path).buffer(t/2,quad_segs=4))
    return unary_union(polys)


def stand():
    # Cartesian XY footprint of the stand. The near edge is -Y.
    base=extrude(rect(-40,-38,40,25,6),0,4.0)
    rail=extrude(rect(-40,-5,40,14,3),3.5,12.2)
    slot=M.cube((84,SLOT,25)).translate((-42,-SLOT/2,0)).rotate((-TILT,0,0)).translate((0,-5,FOOT))
    return (base+rail)-slot-extrude(words(0,19,"B E N C H L O O P",3.0,.55),3.45,4.1)


def assembly_transform(shape):
    return shape.translate((-50,138,.8)).rotate((90-TILT,0,0)).translate((0,-5,FOOT))


def write(name,obj,output=here):
    assert obj.status()==m.Error.NoError and obj.volume()>0
    raw=obj.to_mesh()
    mesh=trimesh.Trimesh(np.asarray(raw.vert_properties)[:,:3],np.asarray(raw.tri_verts),process=False)
    path=output/name
    mesh.export(path)
    actual=trimesh.load_mesh(path)
    assert actual.is_volume and actual.is_watertight and actual.body_count==1, (name,actual.is_volume,actual.is_watertight,actual.body_count)
    return dict(mm=actual.extents.round(2).tolist(),cm3=round(float(actual.volume)/1000,3),triangles=len(actual.faces),watertight=True)
