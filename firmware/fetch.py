"""Fetch the exact upstream USB stack into an ignored project-local directory."""
import hashlib
from pathlib import Path
import tarfile
import urllib.request

folder = Path(__file__).resolve().parent / ".deps"
folder.mkdir(exist_ok=True)
archive = folder / "tinyusb.tgz"
url = "https://codeload.github.com/hathach/tinyusb/tar.gz/refs/tags/0.18.0"
if not archive.exists():
    urllib.request.urlretrieve(url, archive)
if hashlib.sha256(archive.read_bytes()).hexdigest() != "e7fa1bd723213749a0362c79eaccc99e84c8adea8f0a63588c4e4812608b7aa9":
    raise SystemExit("TinyUSB archive hash mismatch. Nothing extracted.")
with tarfile.open(archive, "r:gz") as tg:
    tg.extractall(folder, filter="data")
print(folder / "tinyusb-0.18.0")
