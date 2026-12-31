"""Package the optional MO2 tool separately from the public moon ESP."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "build" / "azurite-moon-2.2.4"))
import package as main
import weather

RELEASE = REPO / "artifacts" / "releases" / f"{main.SLUG}-{main.VERSION}.zip"
PUBLIC_SHA = "e7f976e7ccd4dab9af74ccacbcee1e46f86ed9efc77f939bc78ca2844e01b5f8"
VERSION = "1.0.0"
ROOT = "plugins/natural_moon_dalc"
TOOL = REPO / "artifacts" / "optional" / f"{main.SLUG}-DALC-MO2-Tool-{VERSION}.zip"


def catalogue():
    # A renamed or cleaned ESP cannot silently select a different compatibility mode.
    if sha256(RELEASE.read_bytes()).hexdigest() != PUBLIC_SHA:
        raise ValueError("Expected the verified public 2.2.4 release")
    variants = {}
    with ZipFile(RELEASE) as source:
        for path in source.namelist():
            if not path.endswith("/" + main.ESP):
                continue
            raw = source.read(path)
            plugin = weather.read_plugin(raw, main.ESP, payload=True)
            folder = path.split("/")[0]
            if any(owner not in {master.lower() for master in main.GAME} for owner, _ in plugin.weather):
                raise ValueError(f"Unexpected weather owner in {folder}")
            variants[sha256(raw).hexdigest()] = folder
    if len(variants) != 32:
        raise ValueError("Missing or repeated public variants")
    inputs = weather.load_inputs(main.INPUTS, include_helios=False)
    return dict(esp=main.ESP, variants=variants, shared=sorted(inputs[weather.MERGE].weather),
                base=main.GAME, exterior=[m.lower() for m in main.GAME], version=VERSION)


def build():
    source = {"__init__.py": HERE / "mo2.py", "engine.py": HERE / "engine.py",
              "weather.py": Path(weather.__file__)}
    files = {f"{ROOT}/{target}": path.read_bytes() for target, path in source.items()}
    files[f"{ROOT}/variants.json"] = json.dumps(catalogue(), indent=2, sort_keys=True).encode()
    files[f"{ROOT}/README.txt"] = (HERE / "README.txt").read_bytes()
    TOOL.parent.mkdir(exist_ok=True)
    main.write_archive(TOOL, files)


if __name__ == "__main__":
    build()
