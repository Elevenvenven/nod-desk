"""Prepare separate upload and print kits from this revision. No remote calls."""
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

root=Path(__file__).resolve().parents[1]
kits=root/"kits"
jobs=[
    ("Nod-fascia.stl",1,"opaque fine resin","Front face"),
    ("Nod-stand.stl",1,"opaque resin","Desktop stand / optional with M3"),
    ("Nod-lens.stl",4,"clear frosted resin","Independent indicator lenses / optional"),
    ("Nod-bar.stl",1,"clear frosted resin","RGB light guide / optional"),
    ("Nod-M3-keeper.stl",1,"tough insulating resin","Magnetic back, internal retainer"),
    ("Nod-M3-shell.stl",1,"tough insulating resin","Magnetic back, outer shell"),
]


def make(name,items):
    p=kits/name
    with ZipFile(p,'w') as z:
        for path,payload in items.items():
            info=ZipInfo(path,(2026,12,31,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,payload,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(p) as z:
        if z.testzip() or any(z.read(k)!=v for k,v in items.items()) or set(z.namelist())!=set(items):
            raise ValueError(name)
    return f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {name}\n"


if __name__=="__main__":
    kits.mkdir(exist_ok=True)
    rows=io.StringIO()
    w=csv.writer(rows)
    w.writerow(["STL (mm, scale 100%)","Quantity","Suggested material","Use"])
    w.writerows(jobs)
    fab={p:(root/"manufacturing"/p).read_bytes() for p in ("BL-D1-C3-Gerber.zip","BL-D1-BOM.csv","BL-D1-CPL.csv")}
    fab["ORDER-C3.txt"]=(root/"docs/ORDER-C3.txt").read_bytes()
    solid={p:(root/"mechanical"/p).read_bytes() for p,_,_,_ in jobs}
    solid["Nod-diffuser.svg"]=(root/"mechanical/Nod-diffuser.svg").read_bytes()
    solid["PRINT.csv"]=rows.getvalue().encode("utf-8-sig")
    codes=make("Nod-C3-JLC.zip",fab)+make("Nod-C3-M3-print.zip",solid)
    (kits/"SHA256SUMS").write_bytes(codes.encode("ascii"))
    print(codes,end="")
