"""Restore the locked CC0 look-development inputs, including just the selected fir crown."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import subprocess


ROOT=Path(__file__).resolve().parents[2]
RAW=ROOT/"data/raw/lookdev"


def fetch(entry):
    target=RAW/entry["path"]
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_file():
        with target.open("rb") as fh:
            if file_digest(fh,"sha256").hexdigest()==entry["sha256"]:
                return
    with NamedTemporaryFile(dir=target.parent,delete=False) as stream:
        temporary=Path(stream.name)
    try:
        args=["curl","-fsSL","--retry","3","--user-agent","EarthExplorer art/0.4"]
        if "byteRange" in entry:
            args+=["--range","-".join(map(str,entry["byteRange"]))]
        subprocess.run(args+["-o",str(temporary),entry["url"]],check=True)
        with temporary.open("rb") as fh:
            if file_digest(fh,"sha256").hexdigest()!=entry["sha256"]:
                raise ValueError("Source checksum mismatch: "+entry["path"])
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def prepare_fir(variant,stem):
    folder=RAW/"fir_tree_01"
    model=json.loads((folder/"source.gltf").read_text())
    chosen=next(n for n in model["nodes"] if n["name"]==f"fir_tree_01_{variant}_LOD0")
    crown=model["meshes"][chosen["mesh"]]
    access=sorted({a for p in crown["primitives"] for a in [*p["attributes"].values(),p["indices"]]})
    views=sorted({model["accessors"][a]["bufferView"] for a in access})
    model["bufferViews"]=[model["bufferViews"][v] for v in views]
    offset=min(v.get("byteOffset",0) for v in model["bufferViews"])
    for v in model["bufferViews"]:
        v["byteOffset"]=v.get("byteOffset",0)-offset
    model["accessors"]=[model["accessors"][a] for a in access]
    for a in model["accessors"]:
        a["bufferView"]=views.index(a["bufferView"])
    for p in crown["primitives"]:
        p["attributes"]={k:access.index(a) for k,a in p["attributes"].items()}
        p["indices"]=access.index(p["indices"])
    model.update(meshes=[crown],nodes=[{"mesh":0,"name":chosen["name"]}],scenes=[{"nodes":[0]}],scene=0,
                 buffers=[{"uri":stem+".bin","byteLength":(folder/(stem+".bin")).stat().st_size}])
    (folder/(stem+".gltf")).write_text(json.dumps(model,separators=(",",":")),encoding="utf-8")


if __name__=="__main__":
    lock=json.loads((ROOT/"pipeline/config/lookdev-sources.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(fetch,lock["files"]))
    prepare_fir("a","mature")
    prepare_fir("c","crown")
    print("Verified and prepared",len(lock["files"]),"look-development inputs")
