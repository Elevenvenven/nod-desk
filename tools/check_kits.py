"""Load the actual zipped meshes. Check contents, units, retention and fit offline."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import manifold3d as md
import numpy as np
import trimesh

base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/"mechanical"))
import case as c
import magnetic as m
from pack import jobs


def require(ok,note):
    if not ok:
        raise ValueError(note)


def check():
    kits=base/"kits"
    for row in (kits/"SHA256SUMS").read_text().splitlines():
        sig,file=row.split()
        require(sig==sha256((kits/file).read_bytes()).hexdigest(),file)
    with ZipFile(kits/"Nod-C1-JLC.zip") as z:
        files={p.name:p for p in (base/"manufacturing").glob("BL-D1*")}
        require(set(files)==set(z.namelist()) and len(z.namelist())==3,"factory archive contents")
        for name,p in files.items():
            require(z.read(name)==p.read_bytes(),name)
        with ZipFile(BytesIO(z.read("BL-D1-C1-Gerber.zip"))) as g:
            require(g.testzip() is None and len(g.namelist())==14,"Gerber archive")
    print("PASS three manufacturing files byte-identical, nested Gerber CRC valid")
    bank={}
    dim=json.loads((base/"mechanical/dimensions.json").read_text())
    opt=json.loads((base/"mechanical/M1.json").read_text())
    records=[dim["fascia"],dim["stand"],dim["indicator"],dim["bar"],opt["inner"],opt["outer"]]
    with ZipFile(kits/"Nod-C1-M1-print.zip") as z:
        require(set(z.namelist())=={r[0] for r in jobs}|{"PRINT.csv"} and len(z.namelist())==7,"print archive contents")
        for (name,_,_,_),spec in zip(jobs,records,strict=True):
            payload=z.read(name)
            require(payload==(base/"mechanical"/name).read_bytes(),name+" archive differs")
            mesh=trimesh.load_mesh(BytesIO(payload),file_type="stl")
            require(mesh.is_watertight and mesh.is_volume and mesh.body_count==1,name+" not a single solid")
            require(np.allclose(mesh.extents,spec["mm"],atol=.006) and abs(mesh.volume/1000-spec["cm3"])<.0006,name+" units")
            obj=md.Manifold(md.Mesh(np.ascontiguousarray(mesh.vertices,dtype=np.float32),
                                   np.ascontiguousarray(mesh.faces,dtype=np.uint32)))
            require(obj.status()==md.Error.NoError,name+" mesh topology")
            bank[Path(name).stem.removeprefix("Nod-")]=obj
    print("PASS six watertight STL solids read from kit with checked volumes and extents")
    stand=bank["stand"]
    # Undo print orientation using the same top-left origin as the PCB.
    front=bank["fascia"].translate((0,0,-c.FRONT)).rotate((180,0,0))
    rail=bank["bar"].translate((0,0,2.68))
    lenses=md.Manifold.batch_boolean([bank["lens"].translate((x,-y,1.62)) for x,y in c.status],md.OpType.Add)
    inner=bank["M1-keeper"].mirror((0,0,1)).translate((0,0,m.STOP))
    outer=bank["M1-shell"].translate((0,0,m.JOIN))
    holes=opt["bolt_centres_front_xy_mm"]
    centres=opt["disc_centres_front_xy_mm"]
    drills=c.extrude(m.circles(holes,1.54),-3,26)
    disc=c.extrude(m.circles(centres,7.55),m.PLATE-m.WALL-3.10,m.PLATE-m.WALL)
    pad=c.extrude(m.circles(centres,9),m.PLATE,m.PLATE+m.FILM)
    frame=m.on_board(inner+outer+pad+disc)
    body=c.assembly_transform(frame)
    parts=c.electronics(with_nuts=False)
    card=c.paper(c.CARD_WIDTH,.8,c.CARD_LENGTH)
    def fit(name,a,b):
        # Floating point triangles on coincident seating planes can leave
        # sub-micrometre numerical slivers after re-import from binary STL.
        overlap=abs((a^b).volume())
        require(overlap<.02,(name,overlap))
    fit("fascia pilot holes",front,drills)
    fit("through bolts",inner+outer,drills)
    fit("electronics",parts,frame)
    fit("inner vs outer",inner,outer)
    fit("disc pockets",inner+outer,disc)
    fit("indicator lenses",front,lenses)
    fit("bar",front,rail)
    fit("optics vs electronics",parts,front+rail+lenses)
    fit("stand",body,stand)
    fit("card",body,card)
    fit("card slot",stand,card)
    fit("PCB slot",stand,c.assembly_transform(parts+front))
    require(body.bounding_box()[2]>1,"ground contact")
    for x,y in centres:
        piece=c.extrude(c.disc(x,y,7.55),m.PLATE-m.WALL-3.10,m.PLATE-m.WALL)
        require((piece.translate((0,0,.4))^outer).volume()>65,"open roof")
        require((piece.translate((0,0,-1))^inner).volume()>78,"missing retainer")
    print("PASS assembled kit clears board, M3 bolts, optics, card, desk and stand. Each disc stopped in both directions.")
    print("LIMIT Nominal geometry only. Print tolerances, magnet force and assembly integrity require a physical trial.")


if __name__=="__main__":
    check()
