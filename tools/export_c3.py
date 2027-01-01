"""Regenerate the C3 manufacturing set with KiCad 10 from the current design."""
import csv
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "hardware"
NAME = "BL-D1"
SCH, PCB = NAME + ".kicad_sch", NAME + ".kicad_pcb"
LAYER_LIST = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"

# Placement library offsets in machine coordinates (X right, Y up), in mm.
# Only valid for these footprints, part numbers and board rotations.
OFFSET = {"J1": (1.571, 0), "U3": (0, -3.62)}
TURN = {"Q1":180, "U13":180, "U14":180, "U15":180, "D1": 270, "U1": 180, "U2": 180, "U5": 270, "U6": 270, "U7": 270,
        "U8": 270, "U9": 90, "U11": 270, **{f"D{i}": 270 for i in range(301, 313)}}


def placements(tmp, out):
    cfg = json.loads((HW/"board.json").read_text(encoding="utf8"))
    if cfg["rev"] != "C3":
        raise ValueError("Use this export profile only for C3")
    with (tmp/"pos.csv").open(encoding="utf-8-sig", newline="") as f:
        pos = {r["Ref"]: r for r in csv.DictReader(f)}
    groups = {}
    cpl = []
    for ref, p in cfg["parts"].items():
        if not p["lcsc"] or p["dnp"]:
            continue
        r = pos[ref]
        fp = p["fp"].split(":")[-1]
        x, y = float(r["PosX"]), float(r["PosY"])
        rotation = float(r["Rot"]) % 360
        if (r["Side"] != "top" or p["hand"] or r["Val"] != p["value"] or
            r["Package"] != fp or rotation != p["rot"] % 360 or
            abs(x - 50 - p["x"]) > .00001 or abs(y + 40 + p["y"]) > .00001):
            raise ValueError(f"Recheck centroid profile for {ref}: {r}")
        key = p["value"], fp, p["lcsc"], p["maker"], p["mpn"]
        groups.setdefault(key, []).append(ref)
        dx, dy = OFFSET.get(ref, (0, 0))
        cpl.append([ref, f"{x+dx:.4f}mm", f"{y+dy:.4f}mm", "Top",
                    f"{(rotation+TURN.get(ref, 0))%360:g}"])
    with (out/"BL-D1-BOM.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Comment","Description","Designator","Footprint","LibRef","Pins","Quantity","编号"])
        for (value, fp, lcsc, maker, mpn), refs in groups.items():
            # Domestic JLC SMT BOM. The J1 shell and MK1 shield have multiple lands.
            spec = cfg["parts"][refs[0]]
            count = {"J1":20,"MK1":8}.get(refs[0], len(spec["pins"]))
            w.writerow([value, maker+" "+mpn, ",".join(refs), fp, mpn, count, len(refs), lcsc])
    with (out/"BL-D1-CPL.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Designator","Mid X","Mid Y","Layer","Rotation"])
        w.writerows(sorted(cpl, key=lambda r: (r[0].rstrip("0123456789"), int(r[0][len(r[0].rstrip("0123456789")):]))))
    print(f"{len(groups)} BOM groups, {len(cpl)} top placements")


def cli(*args):
    subprocess.run(["kicad-cli", *args], cwd=HW, check=True)


def export():
    cli("sch", "erc", "--severity-all", "--exit-code-violations", "-o", "ERC.txt", SCH)
    cli("pcb", "drc", "--severity-all", "--schematic-parity", "--all-track-errors",
        "--refill-zones", "--exit-code-violations", "-o", "DRC.txt", PCB)
    for fmt, name in [("kicadxml","conn.xml"), ("kicadsexpr",NAME+".net")]:
        cli("sch", "export", "netlist", "--format", fmt, "-o", name, SCH)
        p = HW/name
        data = p.read_text(encoding="utf8")
        for path in (str(HW), HW.as_posix()):
            data = data.replace(path + "/", "").replace(path + "\\", "")
        p.write_text(data, encoding="utf8")
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        tmp = Path(td)
        out = tmp/"out"
        out.mkdir()
        folder = tmp/"layers"
        folder.mkdir()
        cli("pcb","export","gerbers","--layers",LAYER_LIST,"--check-zones","--subtract-soldermask",
            "-o",folder.as_posix()+"/",PCB)
        cli("pcb","export","drill","--format","excellon","--excellon-units","mm","--excellon-zeros-format",
            "decimal","--excellon-separate-th","-o",folder.as_posix()+"/",PCB)
        cli("pcb","export","pos","--format","csv","--side","both","--units","mm",
            "--exclude-dnp","-o",str(tmp/"pos.csv"),PCB)
        placements(tmp, out)
        with ZipFile(out/"BL-D1-C3-Gerber.zip","w",ZIP_DEFLATED) as z:
            for layer in sorted(folder.iterdir()):
                z.write(layer,layer.name)
        target = ROOT/"manufacturing"
        target.mkdir(exist_ok=True)
        for path in out.iterdir():
            path.replace(target/path.name)


if __name__ == "__main__":
    export()
