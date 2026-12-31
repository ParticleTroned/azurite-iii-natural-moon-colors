# SPDX-License-Identifier: GPL-3.0-only
"""Check the packaged MO2 tool, including every public ESP and the optional known-good preset."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
from unittest.mock import Mock, patch
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import bundle
import weather
import validate as installer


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
                                    ("__init__.py", "engine.py", "weather.py", "variants.json",
                                     "README.txt", "COPYING", "LICENSE.weather.txt")}
        for source, file in [(bundle.REPO / "LICENSE", "LICENSE.weather.txt"), (bundle.HERE / "COPYING", "COPYING")]:
            assert z.read(f"{bundle.ROOT}/{file}").decode() == source.read_text(encoding="utf-8")
        guide = z.read(f"{bundle.ROOT}/README.txt").decode("utf-8")
        assert guide == (bundle.HERE / "README.txt").read_text(encoding="utf-8")
        z.extractall(scratch)
    import mobase
    import natural_moon_dalc as tool
    from natural_moon_dalc import engine
    assert tool.read_guide() == guide
    assert all(text in guide for text in (tool.HELP_LABEL, engine.TITLE, bundle.main.VERSION,
                                         "Install in MO2", "Save ZIP", "MoonGlareNight"))
    ui = tool.createPlugin()
    assert isinstance(ui, mobase.IPluginTool) and ui.name() == engine.TITLE
    assert ui.displayName() and ui.version() == mobase.VersionInfo(bundle.VERSION) and not ui.settings()
    assert hasattr(mobase.IPluginList, "priority")
    assert engine.DATA["version"] == bundle.VERSION
    assert len({tool.output_name(s) for s in ("Main", "Test", "Test / 1", "Test ? 1")}) == 4
    for attr in ("profileName", "resolvePath", "pluginList", "installMod", "overwritePath"):
        assert hasattr(mobase.IOrganizer, attr)
    print("MO2 tool instantiated", ui.name(), ui.version().displayString())
    return tool, engine, handles


def check_xml(e, result):
    with ZipFile(BytesIO(result.archive("Test & check"))) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read("fomod/ModuleConfig.xml"))
        assert root.findtext("moduleName") == "Test & check"
        requirements = root.findall("moduleDependencies/fileDependency")
        assert {k.get("file") for k in requirements if k.get("state") == "Active"} == {e.ESP, *result.masters}
        for plus in (False, True):
            applies = installer.condition(root.find("moduleDependencies"), plus=plus)
            active = dict.fromkeys((e.ESP, *result.masters), "Active")
            assert applies(active, {})
            assert applies(active | dict.fromkeys(result.excluded, "Inactive"), {})
            for name in active:
                assert not applies(active | {name: "Inactive"}, {})
            for name in result.excluded:
                assert not applies(active | {name: "Active"}, {})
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
    assert e.entry('[Preset]\nActivePreset = "Sky #1" ; name', "preset", "activepreset")[0] == '"Sky #1"'
    require_failure(ValueError, lambda: e.entry('[Preset]\nActivePreset = "Test"extra', "preset", "activepreset"))
    require_failure(ValueError, lambda: e.entry('[Preset]\nActivePreset = "Test', "preset", "activepreset"))
    assert e.corrected(b"[Misc]\nSomeField = 1", 0x81a, 255) is None
    for ceiling in range(256):
        tinted = test.replace(b"0, 0, 1", b"1, 0.99, 1")
        assert e.corrected(e.corrected(tinted, 0x81a, ceiling), 0x81a, ceiling) is None
    for malformed in (b"\x00", b"\xff", b"ID = 0x81a\n", b"[bad\n"):
        require_failure(ValueError, lambda: e.corrected(malformed + test, 0x81a, 255))
    for value in (b"0,0,0", b"0.3,0.3,0.3"):
        assert e.corrected(test.replace(b"0, 0, 1", value), 0x81a, 255) is None
    for value in (b"0,0,2", b"0,0,-0.1", b"NaN,0,1", b"1,0", b"0,0,0\nMoonGlareNight=1,0,1"):
        require_failure(ValueError, lambda: e.corrected(test.replace(b"0, 0, 1", value), 0x81a, 255))
    require_failure(ValueError, lambda: e.corrected(test, 0x81b, 255))
    for bad in ("..", "../outside", "D:drive", "a\\b", "con", "bad.", "x|y"):
        require_failure(ValueError, lambda: e.component(bad))


def check_guide(tool, scratch):
    """Mixed installs and damaged local files must not reach Qt's Markdown parser."""
    guide = scratch / "README.txt"
    with patch.object(tool, "__file__", str(scratch / "__init__.py")):
        require_failure(FileNotFoundError, tool.read_guide)
        guide.write_bytes(b"Guide from an older tool")
        require_failure(ValueError, tool.read_guide)
        for data in (b"", b"\xef\xbb\xbf   \n", b"\xff", b"test\x00", b"x" * (tool.MAX_GUIDE_BYTES + 1)):
            guide.write_bytes(data)
            with patch.dict(tool.DATA, guide_sha256=sha256(data).hexdigest()):
                require_failure(ValueError, tool.read_guide)


def check_dialog(tool, e, scratch):
    """Drive the packaged callbacks without starting MO2 or changing a profile."""
    settings = scratch / "UserSettings.ini"

    def resolve(path):
        return str(settings) if path == e.SETTINGS else ""

    for bad in (b"[Preset]\nActivePreset=../fake", b"[Preset]\nActivePreset=x\nActivePreset=y",
                b"[Preset]\nActivePreset=\x00", b"x" * (e.MAX_INI + 1)):
        settings.write_bytes(bad)
        require_failure(ValueError, lambda: e.selected_preset(resolve))
    settings.write_bytes(b'[Preset]\nActivePreset=""')
    require_failure(e.Unneeded, lambda: e.selected_preset(resolve))
    ui = tool.createPlugin()
    mo = Mock()
    assert ui.init(mo)
    mo.profileName.return_value = "Profile"
    files = {"KreatE/Presets/Custom/Weathers/Test.ini": b"data"}
    result = e.Patch("Custom", "Azurite", files, 1, (), ())
    target = scratch / "saved.zip"
    expected = result.archive(tool.output_name("Profile"))
    with (patch.object(tool, "QMessageBox") as dialogs, patch.object(tool, "QFileDialog") as picker,
          patch.object(tool, "plan", return_value=result) as preview):
        dialog = dialogs.return_value
        dialog.addButton.side_effect = lambda button, *args: button
        with patch.object(tool, "help_dialog") as guide:
            dialog.clickedButton.side_effect = [tool.HELP_LABEL, tool.HELP_LABEL, None]
            ui.build()
            guide.assert_called_once_with(dialog)
            assert guide.return_value.exec.call_count == 2 and preview.call_count == 1
            dialog.deleteLater.assert_called_once()
            picker.getSaveFileName.assert_not_called()
            assert not target.exists()
        with patch.object(tool, "help_dialog") as guide:
            dialog.clickedButton.side_effect = [tool.HELP_LABEL, "Install in MO2"]
            mo.profileName.side_effect = ["Profile", "Profile", "Other"]
            require_failure(ValueError, ui.build)
            guide.return_value.exec.assert_called_once()
            mo.profileName.side_effect = None
        dialog.clickedButton.side_effect = None
        dialog.addButton.assert_any_call("Help / How to Use", dialogs.ButtonRole.HelpRole)
        dialog.setDefaultButton.assert_called_with(dialogs.StandardButton.Cancel)
        dialog.setEscapeButton.assert_called_with(dialogs.StandardButton.Cancel)
        assert "custom preset" in dialog.setInformativeText.call_args.args[0]
        mo.installMod.assert_not_called()
        dialog.clickedButton.return_value = "Save ZIP"
        picker.getSaveFileName.return_value = ("", "")
        with patch.object(tool, "read_guide") as load:
            ui.build()
            load.assert_not_called()
        assert not target.exists()
        picker.getSaveFileName.return_value = (str(target.with_suffix("")), "")
        mo.profileName.side_effect = ["Profile", "Profile", "Other"]
        require_failure(ValueError, ui.build)
        mo.profileName.side_effect = None
        preview.side_effect = [result, e.Patch("Custom", "Azurite", {}, 1, (), ())]
        require_failure(ValueError, ui.build)
        assert not target.exists()
        preview.side_effect = None
        ui.build()
        assert target.read_bytes() == expected
        before = set(scratch.iterdir())
        require_failure(FileExistsError, lambda: tool.save_new(target, b"wrong"))
        assert set(scratch.iterdir()) == before and target.read_bytes() == expected

        dialog.clickedButton.return_value = "Install in MO2"
        installed = []
        mo.installMod.side_effect = lambda path, name: installed.append(Path(path).read_bytes())
        ui.build()
        assert installed == [expected]
        assert not Path(mo.installMod.call_args.args[0]).exists()
        for error, icon in ((e.Unneeded("No preset"), dialogs.Icon.Information),
                            (ValueError("Invalid input"), dialogs.Icon.Critical)):
            preview.side_effect = error
            dialog.clickedButton.side_effect = [tool.HELP_LABEL, dialogs.StandardButton.Close]
            with patch.object(tool, "help_dialog") as guide:
                ui.display()
                guide.assert_called_once_with(dialog)
                guide.return_value.exec.assert_called_once()
            dialog.setIcon.assert_called_with(icon)
            assert str(error) in dialog.setText.call_args.args[0]
            dialog.setDefaultButton.assert_called_with(dialogs.StandardButton.Close)
        mo.installMod.assert_called_once()
        with patch.object(tool, "read_guide", side_effect=ValueError("Invalid guide")):
            assert tool.help_dialog(dialog) is dialogs.return_value
            assert dialogs.call_args.args[0] == dialogs.Icon.Warning
            assert "README.txt" in dialogs.call_args.args[2]
    print("Verified Help, cancellation, stale profile and payload, exclusive save and install handoff")


def check_variants(e, scratch, source, reference, input_dir):
    source = source.resolve()
    providers = {}
    esp = scratch / e.ESP

    def resolve(path):
        file = providers.get(path, source / path)
        return str(file) if file.is_file() else ""

    active = {e.ESP}

    def run():
        return e.plan(resolve, active.__contains__)

    require_failure(e.Unneeded, lambda: e.plan(resolve, lambda _: False))
    require_failure(e.Unneeded, run)
    providers[e.LOADERS[0]] = esp
    providers[e.ESP] = esp
    esp.write_bytes(b"unknown")
    require_failure(ValueError, run)
    providers[e.MARKER] = esp
    require_failure(ValueError, run)
    del providers[e.MARKER]
    inputs = weather.load_inputs(input_dir, include_helios=False)
    hide = inputs[weather.HIDE].weather
    shared = inputs[weather.MERGE].weather
    index = bundle.catalogue()
    assert index == json.loads(bundle.INDEX.read_text(encoding="utf-8"))
    assert all(e.DATA[key] == value for key, value in index.items())
    main = bundle.main
    assert len(shared.keys() - e.SHARED) == 1
    assert e.SHARED < shared.keys()
    assert not (shared.keys() - e.SHARED) & hide.keys()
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
                providers[weather.HIDE] = input_dir / weather.HIDE
            variant = path.split("/")[0]
            if weather.MERGE in active:
                pair = [input_dir / weather.MERGE, input_dir / weather.FUSION / weather.MERGE]
                expected, wrong = reversed(pair) if variant.endswith(weather.FUSION) else pair
                providers[weather.MERGE] = wrong
                require_failure(ValueError, run)
                providers[weather.MERGE] = expected
            if "DCW" in variant:
                active.add(main.DRAGONS)
            if variant.endswith(weather.PRESERVE):
                active.add(weather.TRUE)
            require_failure(ValueError, lambda: e.plan(resolve, active.__contains__, lambda _: 0))
            out = e.plan(resolve, active.__contains__, lambda key: int(key == e.ESP))
            assert out.variant == variant
            if variant == "Azurite":
                require_failure(ValueError, lambda: e.plan(resolve, active.__contains__, overwrite=source))
                assert e.plan(resolve, active.__contains__, overwrite=scratch) == out
            conflicts = {main.SUN, weather.HIDE, main.DRAGONS} - active
            if not variant.endswith(weather.PRESERVE):
                conflicts.update({weather.MERGE, weather.TRUE, *main.FOREIGN_STORMS} - active)
            assert conflicts == set(out.excluded)
            for conflict in conflicts:
                require_failure(ValueError, lambda: e.plan(resolve, (active | {conflict}).__contains__))
            if variant.endswith(weather.PRESERVE):
                assert out == e.plan(resolve, (active | set(main.FOREIGN_STORMS)).__contains__)
                assert out == e.plan(resolve, (active - {weather.TRUE}).__contains__)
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
            if reference and out.variant == "AzuriteSunsets":
                with ZipFile(reference) as old:
                    entries = [item for item in old.infolist() if item.filename.endswith(".ini")]
                    assert len(entries) == len(out.files)
                    assert {item.filename for item in entries} == out.files.keys()
                    for item in entries:
                        assert item.file_size == len(out.files[item.filename])
                        assert old.read(item) == out.files[item.filename]
                print("Verified", len(out.files), "identical in-game reference INIs")
            variants += 1
        assert variants == 32
        print("Verified all", variants, "variants, inactive masters and output archive contents")


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--mo2", type=Path, required=True, help="MO2 2.5.2 root with bundled Python 3.12")
    parser.add_argument("--inputs", type=Path, default=bundle.main.INPUTS, help="Local weather plugin directory")
    parser.add_argument("--preset-mod", type=Path, help="Run integration checks with the original DALC preset")
    parser.add_argument("--reference", type=Path, help="Optional known-good Local 2 FOMOD")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Verification requires Python assertions")
    if args.reference and not args.preset_mod:
        parser.error("--reference requires --preset-mod")
    with tempfile.TemporaryDirectory() as td:
        scratch = Path(td)
        tool, engine, dll_handles = load_tool(args.mo2, scratch)
        check_input(engine)
        check_guide(tool, scratch)
        check_dialog(tool, engine, scratch)
        if args.preset_mod:
            check_variants(engine, scratch, args.preset_mod, args.reference, args.inputs.resolve())
        else:
            print("Skipped integration checks (supply --preset-mod to run them)")
