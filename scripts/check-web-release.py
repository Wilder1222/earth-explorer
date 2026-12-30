"""Verify the static archive contents, then browse the actual extracted files."""
import hashlib,json,sys,subprocess,tempfile,zipfile
from pathlib import Path

version=json.loads(Path("package.json").read_text(encoding="utf-8"))["version"]
archive=Path(f"dist/EarthExplorer-Web-v{version}.zip")
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path("reports/zoom-labels/package")
out.mkdir(exist_ok=True,parents=True)
web=Path("dist/web")
with zipfile.ZipFile(archive) as z,tempfile.TemporaryDirectory() as tmp:
    expected={p.relative_to(web).as_posix() for p in web.rglob('*') if p.is_file()}
    assert expected==set(z.namelist())
    assert all(not f.startswith(('reference/','reports/')) and '.pack.js' not in f for f in expected)
    assert z.testzip() is None
    z.extractall(tmp)
    for f in expected:
        assert (Path(tmp)/f).read_bytes()==(web/f).read_bytes(),f
    check={'name':archive.name,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
           'size':archive.stat().st_size,'files':len(expected)}
    print(check,flush=True)
    subprocess.run([sys.executable,'-X','utf8','tests/surface.py',tmp,'--out',str(out)],check=True)
    (out/'verification.json').write_text(json.dumps(check,indent=2))
