"""Load the actual zipped meshes. Check contents, units, retention and fit offline."""
from hashlib import sha256
from io import BytesIO
import json
import re
import csv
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
    require(__debug__, "Do not run kit checks with python -O")
    kits=base/"kits"
    for row in (kits/"SHA256SUMS").read_text().splitlines():
        sig,file=row.split()
        require(sig==sha256((kits/file).read_bytes()).hexdigest(),file)
    with ZipFile(kits/"Nod-C3-JLC.zip") as z:
        files={p.name:p for p in (base/"manufacturing").glob("BL-D1*")}
        files["ORDER-C3.txt"]=base/"docs/ORDER-C3.txt"
        require(set(files)==set(z.namelist()) and len(z.namelist())==4,"factory archive contents")
        for name,p in files.items():
            require(z.read(name)==p.read_bytes(),name)
        with ZipFile(BytesIO(z.read("BL-D1-C3-Gerber.zip"))) as g:
            from verify import check_process
            check_process(json.loads(g.read("BL-D1-job.gbrjob")),(base/"hardware/BL-D1.kicad_pcb").read_text(encoding="utf8"))
            ticket=z.read("ORDER-C3.txt").decode("utf-8-sig")
            codes={row["编号"] for row in csv.DictReader(z.read("BL-D1-BOM.csv").decode("utf-8-sig").splitlines())}
            mentioned=set(re.findall(r"C[0-9]{4,}",ticket))
            require(mentioned <= codes,("Unknown purchasing ID on order ticket",mentioned-codes))
            require(all(x in ticket for x in ("ENIG","3313","0.19 mm","0.5 oz","POFV","1013","33","330","C5149201","C262292","C967633","C2688664")), "order ticket missing process data")
            require(g.testzip() is None and len(g.namelist())==14,"Gerber archive")
    print("PASS three manufacturing files and order sheet byte-identical, nested Gerber CRC valid")
    bank={}
    dim=json.loads((base/"mechanical/dimensions.json").read_text())
    opt=json.loads((base/"mechanical/M3.json").read_text())
    require(dim["revision"]=="C3" and opt["option"]=="M3","mechanical revisions")
    require(dim["screen"]==c.screen_specs(),"diffuser stock or size")
    require(opt["access_front_xy_mm"]=={ref:list(xy) for ref,xy in m.POINTS.items()},"probe map")
    require(opt["fastener_acceptance"]==m.fastener_fit(),"fastener stack")
    records=[dim["fascia"],dim["stand"],dim["indicator"],dim["bar"],opt["inner"],opt["outer"]]
    with ZipFile(kits/"Nod-C3-M3-print.zip") as z:
        expected={row[0] for row in jobs}|{"PRINT.csv","Nod-diffuser.svg"}
        require(set(z.namelist())==expected and len(z.namelist())==len(expected),"print archive contents")
        template=z.read("Nod-diffuser.svg")
        require(template==(base/"mechanical/Nod-diffuser.svg").read_bytes(),"film template archive differs")
        from xml.etree import ElementTree
        svg=ElementTree.fromstring(template)
        crop=svg.find(".//{http://www.w3.org/2000/svg}rect")
        require([svg.get(attr) for attr in ("width","height","viewBox")]==["100mm","80mm","0 0 100 80"]
                and crop is not None and [float(crop.get(a)) for a in ("width","height")]==[c.SCREEN_WIDTH,c.SCREEN_HEIGHT],
                "film template scale or dimensions")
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
    # Position printed pieces with rigid rotations and translations only.
    keeper=bank["M3-keeper"].translate((0,0,-m.PCB-m.STOP))
    shell=bank["M3-shell"].rotate((180,0,0)).translate((0,0,-m.PCB-m.JOIN))
    # Convert physical Z back to positive W for local pocket measurements.
    inner=m.on_board(keeper)
    outer=m.on_board(shell)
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
    fit("rear probe shafts",inner+outer+pad+disc,m.tool_volume())
    fit("diffuser exit plane",front,c.screen_geometry())
    pixels=[c.parts[f"D{i}"] for i in range(101,293)]
    pupils=m.circles([(p["x"],p["y"]) for p in pixels],.93)
    fit("192 open optical paths",front,c.extrude(pupils,1.4,c.FRONT+.01))
    fit("electronics",parts,frame)
    fit("inner vs outer",inner,outer)
    fit("disc pockets",inner+outer,disc)
    fit("indicator lenses",front,lenses)
    fit("bar",front,rail)
    fit("optics vs electronics",parts,front+rail+lenses)
    fit("stand",body,stand)
    fit("card",body,card)
    fit("card slot",stand,card)
    c.insert_checks(front,stand)
    fit("light wells",frame,c.extrude(m.circles([(c.parts[f"D{i}"]["x"],126.5) for i in range(313,317)],5),-24,0))
    require(len(centres)==len(holes)==6,"six contact points")
    print("PASS EPD, flex, NTAG pocket, 4 rear light paths, six magnet and bolt locations")
    fit("PCB slot",stand,c.assembly_transform(parts+front))
    require(body.bounding_box()[2]>1,"ground contact")
    for x,y in centres:
        piece=c.extrude(c.disc(x,y,7.55),m.PLATE-m.WALL-3.10,m.PLATE-m.WALL)
        require((piece.translate((0,0,.4))^outer).volume()>65,"open roof")
        require((piece.translate((0,0,-1))^inner).volume()>78,"missing retainer")
    print("PASS 1:1 film template, 192 clear pixel axes, 25 insulated probe paths and fastener allowance")
    print("PASS assembled kit clears board, M3 bolts, optics, card, desk and stand. Each disc stopped in both directions.")
    print("LIMIT Nominal geometry only. Print tolerances, magnet force and assembly integrity require a physical trial.")


if __name__=="__main__":
    check()
