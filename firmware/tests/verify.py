"""Compare descriptors and each section against actual merged ESP-IDF output."""
from pathlib import Path
from hashlib import sha256
import json

root=Path(__file__).resolve().parents[1]
b=root/"build"
path=root/"flash/Nod-D1-B1.bin"
fw=path.read_bytes()
app=(b/"nod.bin").read_bytes()
info=json.loads((b/"flasher_args.json").read_text())
assert info["extra_esptool_args"]["chip"]=="esp32s3"
for addr,name in info["flash_files"].items():
    start=int(addr,0)
    part=(b/name).read_bytes()
    assert fw[start:start+len(part)]==part
    print("MATCH",addr,name,len(part))
assert len(fw)==0x10000+len(app)
desc=(b/"descriptors.bin").read_bytes()
for key,blob in zip(("device","config","hid"),(desc[:18],desc[18:301],desc[301:])):
    assert app.count(blob)==1, key
    print("MATCH",key,"descriptor",len(blob),"bytes at",hex(app.index(blob)+0x10000))
print("Merged bytes",len(fw),sha256(fw).hexdigest())
