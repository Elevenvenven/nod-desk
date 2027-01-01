"""Independent checks on the actual JLC outputs and firmware. No online services."""
from collections import Counter,defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from gerbonara import GerberFile, ExcellonFile
from gerbonara.utils import MM

base=Path(__file__).resolve().parents[1]
root=base/"hardware"
jlc=base/"manufacturing"
placements,types,apertures,drill_count,testpoints=330,46,959,1013,25
name="BL-D1"
cfg=json.loads((root/"board.json").read_text(encoding="utf8"))
parts=cfg["parts"]
checks=[]


def out(s):
    checks.append(s)
    print(s)


def csvfile(s):
    with (jlc/f"{name}-{s}.csv").open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def exact(d):
    return [float(d[k].removesuffix("mm")) for k in ["Mid X","Mid Y"]]


def match(points,x,y,tol):
    return any(math.hypot(x-u,y-v)<=tol for u,v in points)


def realnet():
    netlist=ET.parse(root/"conn.xml").getroot()
    nets={n.get("name"):{(p.get("ref"),p.get("pin")) for p in n.findall("node")} for n in netlist.findall("./nets/net")}
    def on(net,*pins):
        assert all(tuple(p.split(".")) in nets[net] for p in pins),(net,pins,nets.get(net))
    on("USB_DP","J1.A6","J1.B6","D1.3","D1.4","R4.1")
    on("USB_DM","J1.A7","J1.B7","D1.1","D1.6","R3.1")
    on("D_PLUS","U3.14","R4.2")
    on("D_MINUS","U3.13","R3.2")
    on("CC1","J1.A5","R1.1","TP5.1")
    on("CC2","J1.B5","R2.1","TP6.1")
    on("GND","R1.2","R2.2","U4.49","U5.17","U3.41","MK1.2","MK1.5")
    on("+3V3","R11.1","R12.1","R13.2","R22.1","R24.1","MK1.1","TP8.1")
    on("SDA","U4.41","R11.2","TP7.1")
    on("SCL","U4.42","R12.2","TP9.1")
    on("OPEN_N","U6.1","U7.1","R22.2","R23.1","D2.1","TP15.1")
    assert len(nets["OPEN_N"])==6 and not any(ref=="U3" for ref,_ in nets["OPEN_N"])
    assert parts["R23"]["value"]=="33" and parts["R22"]["value"]=="4.7k"
    on("GATE_N","R23.2","U3.31")
    on("BCLK","TP17.1","U3.17","U5.16")
    on("LRCLK","TP18.1","U3.18","U5.14")
    on("BOOT_N","TP21.1","U3.27")
    assert not any(ref.startswith("SW") for ref in parts)
    assert cfg["rev"]=="C3"
    on("VBUS","R28.1","U11.8","TP2.1","J1.A4","J1.A9","J1.B4","J1.B9","C1.1","D1.5")
    on("V_IN","R28.2","U11.7","U1.1","U1.3","C2.1","TP24.1")
    assert len(nets["VBUS"])==9 and len(nets["V_IN"])==7
    on("V_IN","C3.2")
    assert nets["SLEW"]=={("U1","4"),("C3","1")}
    on("GND","U1.2","C6.2","C7.2","C15.2","C26.2")
    on("+5V","U1.5","U1.6","U2.4","C4.1","C5.1","C24.1")
    on("+3V3","C6.1","C7.1","C15.1","C26.1")
    critical={"U1":("TPS22917DBVR","C2681320"),"C3":("2.2nF","C16033"),
              "C6":("10uF","C14860"),"C7":("2.2uF","C364318"),
              "C15":("4.7uF","C1779"),"C26":("2.2uF","C364318")}
    for ref,pair in critical.items():
        assert (parts[ref]["value"],parts[ref]["lcsc"])==pair,ref
    # Count actual netlist components, not just the converter's local bypass pair.
    caps={r for r,pin in nets["+3V3"] if r.startswith("C")}
    def uf(r):
        v=parts[r]["value"]
        return float(v[:-2])*{"nF":.001,"uF":1}[v[-2:]]
    assert len(caps)==25 and abs(sum(uf(r) for r in caps)-44.5022)<1e-5
    for comp in netlist.findall("./components/comp"):
        ref=comp.get("ref")
        if ref in parts and parts[ref].get("lcsc"):
            assert comp.findtext("value")==parts[ref]["value"],ref
            assert comp.findtext("fields/field[@name='LCSC']")==parts[ref]["lcsc"],ref
            assert comp.findtext("footprint")==parts[ref]["fp"],ref
    out("PASS TPS22917, 2.2 nF CT to V_IN, +3V3 including CT 44.5022 uF incl. 12.2 uF local; schematic values and purchasing IDs")
    on("AUX_SDA","U3.4","U8.41","U9.7","U10.1","U11.3","TP22.1","R30.2")
    on("AUX_SCL","U3.5","U8.42","U9.8","U10.2","U11.4","TP23.1","R31.2")
    on("AUX_SCL","U12.13")
    on("AUX_SDA","U12.14")
    on("GND","U12.1","U12.2","U12.3","U12.6","U12.7","C29.2","C30.2")
    on("+3V3","U12.5","U12.8","U12.12","C29.1","C30.1","U13.1","C32.2")
    on("EP_EN","U13.3","U3.28","R33.1")
    on("RGB_EN","U14.3","U3.29","R38.1")
    on("GND","R33.2","R38.2","R35.2","R36.2","R37.2","R40.2","U15.1","U15.3")
    on("+5V","U14.1","C45.2")
    on("EP_VCC","U13.6","U13.5","C42.1","L2.2","C33.2","R34.2")
    for i,n in enumerate("EP_BUSY EP_RST EP_DC EP_CS EP_CLK EP_SDI".split()):
        on(n,"U3."+str(7+i))
    for flex,n in enumerate("- QGATE QRET - VSH2 - - GND EP_BUSY EP_RST EP_DC EP_CS EP_CLK EP_SDI EP_VCC EP_VCC GND EP_VDD EP_VPP VSH1 HV_P EP_VSL HV_N VCOM".split(),1):
        lead="J2."+str(25-flex)
        if n=="-":
            assert any(name.startswith("unconnected-") and ("J2",str(25-flex)) in pins for name,pins in nets.items())
        else:on(n,lead)
    on("QSW","Q1.3","L2.1","C43.2","D8.2")
    on("QGATE","Q1.1","R37.1")
    on("QRET","Q1.2","R36.1")
    on("PUMP","C43.1","D6.2","D7.1")
    on("GND","D6.1")
    on("HV_P","D8.1","C38.1")
    on("HV_N","D7.2","C40.1")
    on("RGB_IN","U3.32","R39.1")
    on("RGB_A","R39.2","R40.1","U15.2")
    on("RGB_5V","U14.5","U14.6","U15.5")
    on("RGB_Y","U15.4","R41.1")
    for i in range(4):
        dev=f"D{313+i}"
        assert parts[dev]["lcsc"]=="C5149201"
        on("RGB_5V",dev+".3",f"C{48+i}.1")
        on("GND",dev+".1",f"C{48+i}.2")
        on(f"DIN_{i+1}",dev+".2",f"D{312+i}.4" if i else "R41.2")
    out("PASS IMU I2C mode, all 24 flex pins, boost polarity, two switched rails and 4 reverse RGBs in order")
    on("IR_K","U9.2","U9.5")
    on("BAR_I","R29.1","U8.40")
    on("BAR_EN","U8.36","R32.1","TP25.1","U3.6")
    on("GND","U8.17","U8.37","U8.39","U8.45","U9.1","U10.4","U11.1","U11.2","U11.6","R29.2","R32.2")
    on("+3V3","U8.38","U9.3","U9.4","U10.3","U11.5","R30.1","R31.1")
    assert [parts[f"R{i}"]["value"] for i in range(28,33)]==["0.05","33k","2k","2k","10k"]
    for i in range(1,37):
        pin=i+42 if i<=2 else i-2 if i<=18 else i-1
        dev=f"D{301+(i-1)//3}"
        net=f"LED{i:02d}"
        on(net,f"U8.{pin}",f"{dev}.{1+(i-1)%3}")
        assert len(nets[net])==2
        on("+5V",dev+".4","U1.6","C24.1")
    out("PASS 36 RGB sinks, 12 switched common anodes, independent enable, 50 mOhm input, ALS/IR, RH and AUX bus")
    on("MIC_RAW","MK1.4","U7.2")
    on("MIC_CLK","MK1.3","R16.2","R18.1")
    on("MIC_CK_B","U6.4","R16.1")
    on("PDM_DR","U6.2","R15.2")
    on("PDM_B","U7.4","R17.1")
    on("MIC_LED","R24.2","D2.2")
    on("OUTP","SP1.1","U5.9")
    on("OUTN","SP1.2","U5.10")
    assert len(nets["OUTP"])==len(nets["OUTN"])==2
    for i in range(192):
        on(f"ROW{i//16+1}",f"D{i+101}.1")
        on(f"COL{16-i%16}",f"D{i+101}.2")
    # Pin n is the ESP module lead number in the netlist, not its GPIO number.
    io={38:31,1:39,2:38,9:17,10:18,11:19,12:20,13:21,14:22,21:23,47:24,48:25,37:30}
    fw=(base/"firmware/main/nod.h").read_text()
    pins={n:int(g) for n,g in re.findall(r"GPIO_([A-Z0-9_]+)=(\d+)",fw)}
    assert set(pins.values())==set(io) and len(pins)==len(io),pins
    for net,num in pins.items():
        on(net,"U3."+str(io[num]))
    out("PASS USB polarity, two CC resistors, no mechanical controls, mic gate, BTL, pixel map, 13 base GPIOs")


def check_process(job,pcb):
    g=job["GeneralSpecs"]
    assert g["ProjectId"]["Revision"]=="C3" and g["LayerNumber"]==4
    assert g["BoardThickness"]==1.6 and g["Finish"]=="ENIG" and g["ImpedanceControlled"]
    mat=job["MaterialStackup"]
    assert [(r["Name"],r["Thickness"]) for r in mat if r["Type"]=="Copper"]==[
        ("F.Cu",.035),("In1.Cu",.0152),("In2.Cu",.0152),("B.Cu",.035)]
    assert [(r["Material"],r["Thickness"]) for r in mat if r["Type"]=="Dielectric"]==[
        ("FR4 3313",.0994),("FR4",1.265),("FR4 3313",.0994)]
    for layer,color in [("SolderMask","Green"),("Legend","White")]:
        assert [r["Color"] for r in mat if r["Type"]==layer]==[color,color]
    assert abs(sum(r.get("Thickness",0) for r in mat)-1.6)<1e-6
    for prop in ["filling","capping"]:
        assert re.findall(r"\("+prop+r" (\w+)\)",pcb)==["yes"],prop
    assert pcb.count("\n\t(via\n")==drill_count
    for net in ("USB_DP","USB_DM","D_PLUS","D_MINUS"):
        traces=[s for s in re.findall(r"\n\t\(segment\n.*?\n\t\)",pcb,flags=re.S) if f'(net "{net}")' in s]
        assert traces and all('(width 0.19)' in s and '(layer "F.Cu")' in s for s in traces),net


def verify():
    if not __debug__: raise SystemExit("Do not use python -O for release checks")
    assert "** ERC messages: 0  Errors 0  Warnings 0" in (root/"ERC.txt").read_text()
    drc=(root/"DRC.txt").read_text()
    assert drc.count("** Found 0 ")==3 and not re.search(r"^\[",drc,re.M)
    realnet()
    refs={r for r,p in parts.items() if p.get("lcsc") and not p["dnp"]}
    bom=csvfile("BOM")
    designators=[ref for g in bom for ref in g["Designator"].split(",")]
    assert len(bom)==types and len(refs)==len(designators)==placements and set(designators)==refs
    assert len(set(r["编号"] for r in bom))==types
    for row in bom:
        assert int(row["Quantity"])==len(row["Designator"].split(","))
        for ref in row["Designator"].split(","):
            assert parts[ref]["lcsc"]==row["编号"]
            assert parts[ref]["mpn"]==row["LibRef"]
            assert parts[ref]["maker"]+" "+parts[ref]["mpn"]==row["Description"]
            assert int(row["Pins"])=={"J1":20,"MK1":8}.get(ref,len(parts[ref]["pins"]))
            assert parts[ref]["value"]==row["Comment"] and parts[ref]["fp"].endswith(":"+row["Footprint"])
    cpl=csvfile("CPL")
    assert len(cpl)==len(refs) and set(r["Designator"] for r in cpl)==refs
    assert all(r["Layer"]=="Top" and float(r["Rotation"])%90==0 for r in cpl)
    out(f"PASS BOM ↔ CPL, {len(refs)} unique placements, {len(bom)} lines, top only")
    with tempfile.TemporaryDirectory() as wd:
        tmp=Path(wd)
        archive=jlc/f"{name}-{cfg['rev']}-Gerber.zip"
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None and len(z.namelist())==14
            assert all(Path(f).name==f for f in z.namelist())
            z.extractall(tmp)
        files={f.suffix:f for f in tmp.iterdir() if f.suffix!=".drl"}
        assert {".gtl",".g1",".g2",".gbl",".gts",".gbs",".gtp",".gbp",".gto",".gbo",".gm1",".gbrjob"}==set(files)
        check_process(json.loads(files[".gbrjob"].read_text()),(root/"BL-D1.kicad_pcb").read_text(encoding="utf8"))
        out("PASS C3 job: ENIG, green/white, 1.6 mm 3313, 35/15.2/15.2/35 um copper; KiCad fill + cap on")
        for ext,f in files.items():
            if ext==".gbrjob":continue
            assert ",C3*%" in f.read_text()[:400],ext
            layer=GerberFile.open(f)
            if ext==".gbp":assert not layer.objects
            else:assert layer.objects
            if ext==".gm1":
                assert len(layer.objects)==40
                for x in (14,38,62,86):
                    group=[item for item in layer.objects if abs(item.x1-50-x)<2 and abs(item.y1+166.5)<2]
                    assert len(group)==8 and sum(hasattr(item,"cx") for item in group)==4
                    assert all(sum(math.hypot(a.x1-b.x2,a.y1-b.y2)<.001 for b in group)+
                               sum(math.hypot(a.x1-b.x1,a.y1-b.y1)<.001 for b in group)==2 for a in group)
                    assert {round(abs(g.x1-50-x),3) for g in group}=={1.35,1.85}
                    assert {round(abs(g.y1+166.5),3) for g in group}=={1.15,1.65}
                a,b=layer.bounding_box(unit=MM)
                assert abs(b[0]-a[0]-100.05)<1e-4 and abs(b[1]-a[1]-138.05)<1e-4
            if ext==".gtp":assert len(layer.objects)==apertures
        out("PASS Gerber decode, 4 copper layers, 100 x 138 mm at edge centreline, 4 corner arcs, 4 reverse-light slots, 0 bottom paste")
        paste=defaultdict(list)
        owner=None
        for line in files[".gtp"].read_text().splitlines():
            if line.startswith("%TO.C,"): owner=line[6:-2]
            if line.startswith("%TD"): owner=None
            q=re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*",line)
            if q:
                assert owner
                paste[owner].append((int(q[1])/1e6,int(q[2])/1e6))
        assert set(paste)==refs and sum(map(len,paste.values()))==apertures
        # Independent LCSC pad samples (Y down) for pin-1 orientation.
        pads={
            "U1":[(1.35,.95),(1.35,-.95),(-1.35,-.95),(-1.35,.95)],
            "U3":[(-8.90,-8.955),(-6.985,8.955),(8.90,7.555)],
            "U4":[(-2.908,-2.2),(2.2,2.908)],"U5":[(-.75,1.5),(.75,-1.5)],
            "U6":[(-.95,1.154),(.95,-1.154)],"U7":[(-.95,1.154),(.95,-1.154)],
            "J1":[(-1.25,-2.474),(1.75,-2.474)],"MK1":[(-.675,.425),(.675,-.425)],
            "SP1":[(-6.85,5),(6.85,-5)]
        }
        rotations={"U1":180,"U3":0,"U4":180,"U5":0,"U6":270,"U7":270,"J1":270,"SP1":0,"MK1":0}
        rotations.update(U8=270,U9=90,U10=0,U11=0)
        pads.update(U8=[(-2,2.386),(2.536,0),(0,-2.536),(-2.536,0)],
                    U9=[(-1.612,1.038),(1.612,1.038),(-1.612,-1.038),(1.612,-1.038)],
                    U10=[(-.677,-.4),(-.677,.4),(.677,.4),(.677,-.4)],
                    U11=[(-1.905,2.6),(1.905,2.6),(-1.905,-2.6),(1.905,-2.6)])
        for i in range(301,313):
            rotations[f"D{i}"]=270
            pads[f"D{i}"]=[(-1.5,-.7),(-1.5,.7),(1.5,-.7),(1.5,.7)]
        rotations.update(U12=0,U13=180,U14=180,U15=180,Q1=0,J2=270,D6=180,D7=0,D8=0)
        pads.update(U12=[(-1.25,-.75),(-.5,1),(1.25,.75),(.5,-1)],
                    Q1=[(1,.95),(1,-.95),(-1,0)],U15=[(1.14,.95),(-1.14,.95),(1.14,-.95)],
                    J2=[(5.75-.5*j,1.775) for j in range(24)]+[(7.4,-1.375),(-7.4,-1.375)])
        for i in [13,14]:pads[f"U{i}"]=[(x,y) for x in [-1.14,1.14] for y in [-.95,0,.95]]
        for i in [6,7,8]:pads[f"D{i}"]=[(1.65,0),(-1.65,0)]
        for i in range(313,317):
            rotations[f"D{i}"]=180
            pads[f"D{i}"]=[(x,y) for x in [-2.875,2.875] for y in [-.75,.75]]
        assert len(paste["U8"])==48 and len(paste["U10"])==4
        for i in (-.6,.6):
            for j in (-.6,.6):
                assert match(paste["U8"],102+i,-99.65+j,.006)
        for row in cpl:
            ref=row["Designator"]
            x,y=exact(row)
            assert 50<x<150 and -178<y< -40
            angle=float(row["Rotation"])
            if ref in rotations: assert angle==rotations[ref]
            if ref=="C3":assert (x,y,angle)==(59,-78.1,180)
            # Independent of the library's centroid convention, every two-pad
            # passive must straddle the pick point on the expected axis.
            if ref.startswith(("C","R")) or ref in {"L1","L2"}:
                a,b=paste[ref]
                assert abs(a[0]+b[0]-2*x)<.001 and abs(a[1]+b[1]-2*y)<.001,ref
                assert abs(a[0]-b[0])<.001 if angle%180 else abs(a[1]-b[1])<.001,ref
            if re.fullmatch("D[12][0-9]{2}",ref):
                assert angle==270 and len(paste[ref])==2
                assert match(paste[ref],x,y+.75,.005) and match(paste[ref],x,y-.75,.005)
            c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
            for a,b in pads.get(ref,[]):
                assert match(paste[ref],x+a*c+b*s,y-b*c+a*s,.35 if ref=="U9" else .23),(ref,a,b)
        out(f"PASS {apertures} top paste apertures mapped to {placements} BOM refs, 192 pixel centroids and {len(pads)} polar package landmark sets")
        for f in tmp.glob("*.drl"):
            import warnings
            # KiCad places G90 just after the Excellon header. Check it explicitly.
            assert "%\nG90\nG05" in f.read_text()
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore",message=r'.*G90 header statement found after end of header.*',category=SyntaxWarning)
                drills=ExcellonFile.open(f)
            if "NPTH" in f.name:
                assert len(drills.objects)==8
                for x,y in [(4.5,4.5),(95.5,4.5),(4.5,75.5),(95.5,75.5),(4.5,133.5),(95.5,133.5)]:
                    assert any(abs(o.x-50-x)<.001 and abs(o.y+40+y)<.001 and abs(o.tool.diameter-3.2)<.001 for o in drills.objects)
            else:
                count=Counter(round(o.tool.diameter,2) for o in drills.objects)
                assert count=={.7:testpoints,.6:4,.3:drill_count},count
                assert 'ViaDrill\nT1C0.300' in f.read_text()
                vias=[(o.x-50,-o.y-40) for o in drills.objects if abs(o.tool.diameter-.30)<.001]
                thermal=[(25.75,15.21,1.95,12),(66,56,2.05,16),(15,66,.75,1)]
                thermal.append((52,59.65,1.225,4))
                for x,y,h,n in thermal:
                    assert sum(abs(a-x)<h and abs(z-y)<h for a,z in vias)==n
                out(f"PASS {count[.3]} plated 0.30 mm holes (all ViaDrill, {sum(t[-1] for t in thermal)} thermal, POFV required), 4 connector slots, {testpoints} probe holes and 8 unplated holes")
    out("PASS KiCad ERC, DRC, unconnected pads and footprint parity all zero")
    out("LIMIT No stock reservation, factory DFM, assembly, acoustic or physical USB test.")
    (root/"release-check.txt").write_text("\n".join(checks)+"\n",encoding="utf8")


if __name__=="__main__":
    verify()
