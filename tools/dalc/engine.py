# SPDX-License-Identifier: GPL-3.0-only
"""Read the selected MO2 profile and build a loose-file FOMOD entirely in memory."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import weather

TITLE = "Natural Moon Colors - DALC Compatibility"
MARKER = "KreatE/NaturalMoonColors-DALC.generated"
SETTINGS = "KreatE/UserSettings.ini"
LOADERS = ("SKSE/Plugins/KonsumE.dll", "SKSE/Plugins/KreatE.dll")
DATA = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))
ESP = DATA["esp"]
SHARED = {tuple(key) for key in DATA["shared"]}
MAX_INI = 256 * 1024
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
RGB = re.compile(rf"({NUMBER})[ \t]*,[ \t]*({NUMBER})[ \t]*,[ \t]*({NUMBER})", re.ASCII)


class Unneeded(Exception):
    """No applicable patch can be generated for this selection."""


def component(name):
    if (not name or name.strip() != name or name.endswith(".") or len(name) > 100 or
            re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or PureWindowsPath(name).is_reserved()):
        raise ValueError(f"Unsafe preset or file name {name!r}")
    return name


def read(resolve, relative, limit=MAX_INI):
    resolved = resolve(relative)
    if not resolved:
        return None
    return read_winner(resolved, relative, limit)


def read_winner(resolved, relative, limit):
    path = Path(resolved)
    if (not path.is_absolute() or ".." in path.parts or not path.is_file() or
            path.name.casefold() != relative.rsplit("/", 1)[-1].casefold()):
        raise ValueError(f"Cannot read the winning file for {relative}")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit or not raw:
        raise ValueError(f"Unexpected file size for {relative}")
    return raw


def entry(text, section, key):
    """Match one key in its own section and retain the original value offsets."""
    current = ""
    found = None
    for line in re.finditer(r"[^\r\n]+", text):
        s = line[0].strip(" \t\ufeff")
        if not s or s.startswith(("#", ";")):
            continue
        if s.startswith("["):
            header = re.fullmatch(r"\[([^\]]+)\]\s*(?:[;#].*)?", s)
            if not header:
                raise ValueError("Malformed INI section")
            current = header[1].strip().casefold()
            continue
        if current != section.casefold():
            continue
        left, sep, right = line[0].partition("=")
        if not sep or left.strip(" \t\ufeff").casefold() != key.casefold():
            continue
        if found:
            raise ValueError(f"Duplicate {key} setting")
        value = right.lstrip()
        start = line.end() - len(value)
        if value.startswith('"'):
            end = value.find('"', 1)
            tail = value[end + 1:].lstrip()
            if end < 0 or (tail and not tail.startswith(("#", ";"))):
                raise ValueError(f"Malformed quoted {key}")
            value = value[:end + 1]
        else:
            value = value.partition("#")[0].partition(";")[0].rstrip()
        found = (value, start, start + len(value))
    return found


def selected_preset(resolve):
    raw = read(resolve, SETTINGS)
    if raw is None:
        raise Unneeded("No KreatE user settings were found in this profile.")
    if b"\x00" in raw:
        raise ValueError("Unsupported KreatE user settings encoding")
    found = entry(raw.decode("utf-8-sig"), "Preset", "ActivePreset")
    if not found or found[0] in ("", '""'):
        raise Unneeded("There is no active KreatE preset.")
    name = found[0]
    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1]
    return component(name)


def corrected(raw, local_id, ceiling):
    # Preserve the BOM, line endings, comments and all other settings byte for byte.
    text = raw.decode("utf-8")
    if "\x00" in text:
        raise ValueError("Unsupported INI encoding")
    value = entry(text, "Colors", "MoonGlareNight")
    if not value:
        return None
    identity = entry(text, "", "ID")
    if not identity or not re.fullmatch(r"0[xX][\da-fA-F]{1,8}", identity[0], re.ASCII):
        raise ValueError("Missing or unsupported weather ID")
    if int(identity[0], 16) != local_id:
        raise ValueError("Weather ID does not match the moon plugin")
    original, start, end = value
    channels = RGB.fullmatch(original)
    if not channels:
        raise ValueError("Invalid MoonGlareNight colour")
    rgb = tuple(float(channel) for channel in channels.groups())
    if not all(0.0 <= c <= 1.0 for c in rgb):
        raise ValueError("MoonGlareNight colour outside 0 to 1")
    # A ceiling written to eight decimal places can round slightly upward.
    if rgb[0] == rgb[1] == rgb[2] and rgb[0] <= max(ceiling / 255, round(ceiling / 255, 8)):
        return None
    gray = min(ceiling, weather.neutral(bytes(round(c * 255) for c in rgb))[0])
    new = ", ".join([f"{gray / 255:.8f}"] * 3)
    return (text[:start] + new + text[end:]).encode("utf-8")


@dataclass
class Patch:
    preset: str
    variant: str
    files: dict
    matched: int
    masters: tuple
    excluded: tuple

    def archive(self, name):
        """Keep the full Data-relative path even when every INI is in one folder."""
        config = ET.Element("config")
        ET.SubElement(config, "moduleName").text = name
        dependencies = ET.SubElement(config, "moduleDependencies", operator="And")
        for master in (ESP, *self.masters):
            ET.SubElement(dependencies, "fileDependency", file=master, state="Active")
        for plugin in self.excluded:
            group = ET.SubElement(dependencies, "dependencies", operator="Or")
            for state in ("Missing", "Inactive"):
                ET.SubElement(group, "fileDependency", file=plugin, state=state)
        required = ET.SubElement(config, "requiredInstallFiles")
        info = ET.Element("fomod")
        ET.SubElement(info, "Name").text = name
        ET.SubElement(info, "Version").text = DATA["version"]
        payload = dict(self.files)
        payload[MARKER] = f"{name}\n{self.variant}\n{self.preset}\n".encode()
        for relative in sorted(payload):
            path = relative.replace("/", "\\")
            ET.SubElement(required, "file", source=path, destination=path, priority="0")
        for path, node in (("ModuleConfig", config), ("info", info)):
            header = b'<?xml version="1.0" encoding="utf-8"?>\n'
            payload[f"fomod/{path}.xml"] = header + ET.tostring(node, encoding="utf-8")
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            for path, raw in sorted(payload.items()):
                archive.writestr(ZipInfo(path), raw, compress_type=ZIP_DEFLATED)
        return buffer.getvalue()


def check_setup(resolve, active, priority, variant, required):
    """Match the selected exterior installation before copying any preset files."""
    missing = [m for m in required if not active(m)]
    if missing:
        raise ValueError("Moon ESP requires " + ", ".join(missing) + ". Reinstall the matching variant.")
    if priority is not None:
        position = priority(ESP)
        if position < 0 or any(not 0 <= priority(m) < position for m in required):
            raise ValueError(f"Load {ESP} after all of its weather masters.")

    excluded = [m for m in (DATA["sunsets"], weather.HIDE) if m not in required]
    if "DCW" not in variant:
        excluded.append(DATA["dragons"])
    if not variant.endswith(weather.PRESERVE):
        excluded.extend(DATA["foreign_storms"])
        if weather.TRUE not in required:
            excluded.extend((weather.TRUE, weather.MERGE))
    conflicts = [m for m in excluded if active(m)]
    if conflicts:
        raise ValueError("Reinstall Natural Moon Colors with matching options for " + ", ".join(conflicts))

    if weather.MERGE in required:
        # Burjak Main and Fusion have the same filename but different weather coverage.
        fusion = variant.endswith(weather.FUSION)
        digest = weather.SOURCES[weather.FUSION if fusion else weather.MERGE]
        raw = read(resolve, weather.MERGE, 2_000_000)
        if not raw or sha256(raw).hexdigest() != digest:
            edition = "Fusion" if fusion else "Main"
            raise ValueError(f"Expected Burjak {edition} v1. Check the patch and reinstall the matching moon ESP.")
    return tuple(excluded)


def plan(resolve, active, priority=None, overwrite=None):
    if resolve(MARKER):
        raise ValueError("Disable the previously generated DALC compatibility mod before rebuilding.")
    if not active(ESP):
        raise Unneeded(f"Enable {ESP} before running this tool.")
    if not any(resolve(dll) for dll in LOADERS):
        raise Unneeded("This profile has no KreatE or KonsumE loader. No DALC add-on is needed.")
    preset = selected_preset(resolve)
    raw = read(resolve, ESP, 2 * 1024 * 1024)
    if raw is None:
        raise ValueError(f"MO2 could not resolve {ESP}")
    variant = DATA["variants"].get(sha256(raw).hexdigest())
    if not variant:
        raise ValueError("Unrecognised moon ESP. Use an unmodified Natural Moon Colors 2.2.4 variant.")
    plugin = weather.read_plugin(raw, ESP, payload=True)
    required = tuple(m for m in plugin.masters if m not in DATA["base"])
    excluded = check_setup(resolve, active, priority, variant, required)

    targets = dict(plugin.weather)
    hide = {}
    if weather.HIDE in plugin.masters:
        raw = read(resolve, weather.HIDE, 2_000_000)
        if not raw or sha256(raw).hexdigest() != weather.SOURCES[weather.HIDE]:
            raise ValueError("This tool requires the original Hide Those Moons 2.0 when selected.")
        hide = weather.read_plugin(raw, weather.HIDE).weather
        # Hidden moons need no ESP override, but a preset can still restore their glare.
        skip_shared = variant.endswith((weather.PRESERVE, weather.MAIN))
        for key, record in hide.items():
            if skip_shared and key in SHARED:
                continue
            if not any(weather.moon(record)[12:15]):
                targets.setdefault(key, record)

    owners = {master.casefold() for master in DATA["base"]}
    files = {}
    matched = 0
    for (master, local_id), record in targets.items():
        if master not in owners:
            continue
        edid, = [v[:-1].decode("ascii") for tag, v in weather.fields(record[weather.RECORD.size:])
                 if tag == b"EDID"]
        relative = f"KreatE/Presets/{preset}/Weathers/{component(edid)}.ini"
        winner = resolve(relative)
        if not winner:
            continue
        source = read_winner(winner, relative, MAX_INI)
        matched += 1
        # Hide Those Moons can deliberately dim a weather below the preset brightness.
        ceiling = weather.moon(record)[12] if (master, local_id) in hide else 255
        try:
            changed = corrected(source, local_id, ceiling)
        except ValueError as exc:
            raise ValueError(f"{relative}\n{exc}") from exc
        if changed is not None:
            if overwrite and Path(winner).is_relative_to(overwrite):
                raise ValueError(f"{relative} comes from MO2 Overwrite. Move the preset edits to a mod first.")
            files[relative] = changed
    if not matched:
        raise Unneeded(f'Preset "{preset}" has no matching exterior weather INIs.')
    if not files:
        raise Unneeded(f'Preset "{preset}" needs no changes across {matched} matching weather files.')
    return Patch(preset, variant, files, matched, required, excluded)
