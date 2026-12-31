"""Check the packaged MO2 tool, including every public ESP and the optional known-good preset."""

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import bundle
import weather


def require_failure(error, action):
    try:
        action()
    except error:
        return
    raise AssertionError(f"Expected {error.__name__}")


def load_tool(mo2, scratch):
    lib = mo2 / "plugins/plugin_python/libs"
    handles = [os.add_dll_directory(str(d.resolve())) for d in
               (mo2, mo2 / "dlls", lib, lib / "PyQt6", lib.parent / "dlls") if d.is_dir()]
    sys.path[:0] = [str(lib), str(scratch / "plugins")]
    with ZipFile(bundle.TOOL) as z:
        assert not z.testzip()
        assert set(z.namelist()) == {f"{bundle.ROOT}/{f}" for f in
                                    ("__init__.py", "engine.py", "weather.py", "variants.json", "README.txt")}
        z.extractall(scratch)
    import mobase
    import natural_moon_dalc as tool
    from natural_moon_dalc import engine
    ui = tool.createPlugin()
    assert isinstance(ui, mobase.IPluginTool) and ui.name() == engine.TITLE
    assert ui.displayName() and ui.version() and not ui.settings()
    assert len({tool.output_name(s) for s in ("Main", "Test", "Test / 1", "Test ? 1")}) == 4
    for attr in ("profileName", "resolvePath", "pluginList", "installMod"):
        assert hasattr(mobase.IOrganizer, attr)
    print("MO2 tool instantiated", ui.name(), ui.version().displayString())
    return engine, handles


def check_xml(e, result):
    with ZipFile(BytesIO(result.archive("Test & check"))) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read("fomod/ModuleConfig.xml"))
        assert root.findtext("moduleName") == "Test & check"
        requirements = root.findall("moduleDependencies/fileDependency")
        assert {k.get("file") for k in requirements if k.get("state") == "Active"} == {e.ESP, *result.masters}
        paths = {e.MARKER, *result.files}
        entries = root.findall("requiredInstallFiles/file")
        assert len(entries) == len(paths)
        assert all(f.get("destination") == f.get("source") for f in entries)
        assert {f.get("source").replace("\\", "/") for f in entries} == paths
        assert set(z.namelist()) == paths | {"fomod/info.xml", "fomod/ModuleConfig.xml"}
        assert all(z.read(path) == body for path, body in result.files.items())


def check_input(e):
    test = b"\xef\xbb\xbfID = 0x81a\r\n[Colors]\r\nMoonGlareNight = 0, 0, 1  ; custom\r\n[Misc]\r\nID = 0"
    assert e.corrected(test, 0x81a, 255) == test.replace(b"0, 0, 1", b"0.07058824, 0.07058824, 0.07058824")
    assert e.corrected(test, 0x81a, 0) == test.replace(b"0, 0, 1", b"0.00000000, 0.00000000, 0.00000000")
    assert e.corrected(test.replace(b"[Colors]", b"[Fog]"), 0x81a, 255) is None
    for value in (b"0,0,0", b"0.3,0.3,0.3"):
        assert e.corrected(test.replace(b"0, 0, 1", value), 0x81a, 255) is None
    for value in (b"0,0,2", b"0,0,-0.1", b"NaN,0,1", b"1,0", b"0,0,0\nMoonGlareNight=1,0,1"):
        require_failure(ValueError, lambda: e.corrected(test.replace(b"0, 0, 1", value), 0x81a, 255))
    require_failure(ValueError, lambda: e.corrected(test, 0x81b, 255))
    for bad in ("..", "../outside", "D:drive", "a\\b", "con", "bad.", "x|y"):
        require_failure(ValueError, lambda: e.component(bad))


def check_variants(e, scratch, source, reference):
    source = source.resolve()
    providers = {}
    esp = scratch / e.ESP

    def resolve(path):
        file = providers.get(path, source / path)
        return str(file) if file.is_file() else ""

    active = {e.ESP}
    run = lambda: e.plan(resolve, active.__contains__)
    require_failure(e.Unneeded, lambda: e.plan(resolve, lambda _: False))
    require_failure(e.Unneeded, run)
    providers[e.LOADERS[0]] = esp
    providers[e.ESP] = esp
    esp.write_bytes(b"unknown")
    require_failure(ValueError, run)
    providers[e.MARKER] = esp
    require_failure(ValueError, run)
    del providers[e.MARKER]
    inputs = weather.load_inputs(bundle.main.INPUTS, include_helios=False)
    hide = inputs[weather.HIDE].weather
    shared = inputs[weather.MERGE].weather
    with ZipFile(bundle.RELEASE) as release:
        variants = 0
        for path in release.namelist():
            if not path.endswith("/" + e.ESP):
                continue
            raw = release.read(path)
            plugin = weather.read_plugin(raw, e.ESP, payload=True)
            esp.write_bytes(raw)
            active = {e.ESP, *plugin.masters}
            for master in set(plugin.masters) - set(bundle.main.GAME):
                require_failure(ValueError, lambda: e.plan(resolve, (active - {master}).__contains__))
            if weather.HIDE in active:
                providers[weather.HIDE] = esp
                require_failure(ValueError, run)
                providers[weather.HIDE] = bundle.main.INPUTS / weather.HIDE
            out = run()
            assert out.variant == path.split("/")[0]
            check_xml(e, out)
            expected = set()
            targets = dict(plugin.weather)
            if weather.HIDE in active:
                hidden = {k: v for k, v in hide.items() if not any(weather.moon(v)[12:15])}
                if out.variant.endswith(("TrueStorms", "PreserveStorms")):
                    hidden = {k: v for k, v in hidden.items() if k not in shared}
                    assert len(hidden) == 1
                else:
                    assert len(hidden) == 6
                targets.update(hidden)
            for key, record in targets.items():
                _, local = key
                edid, = [v[:-1].decode() for tag, v in weather.fields(record[24:]) if tag == b"EDID"]
                relative = f"KreatE/Presets/{out.preset}/Weathers/{edid}.ini"
                original = Path(resolve(relative)).read_bytes()
                value = e.entry(original.decode(), "Colors", "MoonGlareNight")[0]
                rgb = tuple(round(float(c)*255) for c in value.split(","))
                target = (sum(x * w for x, w in zip(rgb, (2125, 7154, 721))) + 5000) // 10000
                if weather.HIDE in plugin.masters and key in hide:
                    source_rgb = weather.moon(hide[key])[12:15]
                    target = min(target, weather.neutral(source_rgb)[0])
                if rgb == (target,)*3:
                    continue
                expected.add(relative)
                data = out.files[relative]
                assert e.corrected(data, local, 255) is None
                assert data == original.replace(b"MoonGlareNight = " + value.encode(),
                                                b"MoonGlareNight = " + b", ".join([f"{target/255:.8f}".encode()]*3))
            assert expected == out.files.keys()
            if out.variant == "AzuriteSunsets":
                with ZipFile(reference) as old:
                    assert out.files == {k: old.read(k) for k in old.namelist() if k.endswith(".ini")}
                print("Verified", len(out.files), "identical in-game reference INIs")
            variants += 1
        assert variants == 32
        print("Verified all", variants, "variants, inactive masters and output archive contents")


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--mo2", type=Path, required=True, help="MO2 2.5.2 root with bundled Python 3.12")
    parser.add_argument("--preset-mod", type=Path, required=True, help="Original test mod containing KreatE/")
    parser.add_argument("--reference", type=Path, required=True, help="Known good Local 2 FOMOD")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as td:
        scratch = Path(td)
        engine, dll_handles = load_tool(args.mo2, scratch)
        check_input(engine)
        check_variants(engine, scratch, args.preset_mod, args.reference)
