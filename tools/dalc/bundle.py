# SPDX-License-Identifier: GPL-3.0-only
"""Package the optional MO2 tool separately from the public moon ESP."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "build" / "azurite-moon-2.2.4"))
import package as main
import weather

RELEASE = main.WORK / f"{main.SLUG}-{main.VERSION}.zip"
if not RELEASE.is_file():
    RELEASE = REPO / "artifacts" / "releases" / RELEASE.name
PUBLIC_SHA = "e7f976e7ccd4dab9af74ccacbcee1e46f86ed9efc77f939bc78ca2844e01b5f8"
INDEX = HERE / "release.json"
VERSION = "1.1.1"
ROOT = "plugins/natural_moon_dalc"
TOOL = REPO / "artifacts" / "optional" / f"{main.SLUG}-DALC-MO2-Tool-{VERSION}.zip"


def catalogue():
    """Derive only fingerprints and shared form keys from the pinned exterior ZIP."""
    raw_zip = weather.verified_bytes(RELEASE, 2_000_000, PUBLIC_SHA)
    variants, keys = {}, {}
    owners = {master.casefold() for master in main.GAME}
    with ZipFile(BytesIO(raw_zip)) as source:
        for path in source.namelist():
            if not path.endswith("/" + main.ESP):
                continue
            raw = source.read(path)
            plugin = weather.read_plugin(raw, main.ESP, payload=True)
            folder = path.split("/")[0]
            if any(owner not in owners for owner, _ in plugin.weather):
                raise ValueError(f"Unexpected weather owner in {folder}")
            variants[sha256(raw).hexdigest()] = folder
            keys[folder] = set(plugin.weather)
    # The 18th shared weather is absent from both the ESP and Hide Those Moons.
    shared = keys["Azurite"] - keys["Azurite" + weather.PRESERVE]
    if len(variants) != 32 or len(keys) != 32 or len(shared) != 17:
        raise ValueError("Unexpected exterior variant coverage")
    return dict(variants=variants, shared=[list(key) for key in sorted(shared)])


def build():
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    index.update(esp=main.ESP, base=main.GAME, version=VERSION, sunsets=main.SUN,
                 dragons=main.DRAGONS, foreign_storms=main.FOREIGN_STORMS)
    source = {"__init__.py": HERE / "mo2.py", "engine.py": HERE / "engine.py",
              "weather.py": Path(weather.__file__), "README.txt": HERE / "README.txt",
              "COPYING": HERE / "COPYING", "LICENSE.weather.txt": REPO / "LICENSE"}
    # Git's checkout line endings must not affect the distributed Python source.
    files = {f"{ROOT}/{target}": path.read_text(encoding="utf-8").encode()
             for target, path in source.items()}
    index["guide_sha256"] = sha256(files[f"{ROOT}/README.txt"]).hexdigest()
    files[f"{ROOT}/variants.json"] = json.dumps(index, indent=2, sort_keys=True).encode()
    TOOL.parent.mkdir(parents=True, exist_ok=True)
    main.write_archive(TOOL, files)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-index", action="store_true", help="Recompute fingerprints from 2.2.4")
    if parser.parse_args().refresh_index:
        INDEX.write_text(json.dumps(catalogue(), indent=2, sort_keys=True) + "\n",
                         encoding="utf-8", newline="\n")
    build()
