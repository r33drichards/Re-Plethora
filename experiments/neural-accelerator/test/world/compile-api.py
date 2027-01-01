"""Extract CC's unmodified public API bytecode for Loom's compile classpath.
The server always loads the full published jar with its original manifest."""
import json
from zipfile import ZipFile,ZIP_DEFLATED
with ZipFile('deps/cc.jar') as cc, ZipFile('deps/cc-public-api.jar','w',ZIP_DEFLATED) as api:
    for name in cc.namelist():
        if name.startswith("dan200/computercraft/api/") and name.endswith(".class"):
            api.writestr(name,cc.read(name))
    manifest=json.loads(cc.read("fabric.mod.json"))
    api.writestr("fabric.mod.json",json.dumps({k:manifest[k] for k in ("schemaVersion","id","version")}))
