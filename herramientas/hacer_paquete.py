"""Crea Atrapa-actualizacion.zip: el paquete pequeño que usa el actualizador (solo el código).

Uso:  python herramientas/hacer_paquete.py
"""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
core = (ROOT / "atrapa" / "core.py").read_text("utf-8")
version = re.search(r'^VERSION = "([^"]+)"', core, re.M)[1]
runtime = int(re.search(r"^RUNTIME = (\d+)", core, re.M)[1])
files = sorted(p for p in (ROOT / "atrapa").glob("*.py")) + [ROOT / "LEEME.txt"]
names = {p.relative_to(ROOT).as_posix(): p for p in files}
for n in names:
    if not re.fullmatch(r"atrapa/[a-z_]+\.py|LEEME\.txt", n):
        sys.exit(f"Nombre no admitido por el actualizador: {n}")
manifest = {"version": version, "runtime": runtime,
            "files": {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in names.items()}}
out = ROOT / "Atrapa-actualizacion.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("manifiesto.json", json.dumps(manifest, indent=1))
    for n, p in names.items():
        z.write(p, n)
print(f"{out.name}: versión {version}, {len(names)} archivos, sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")
