"""Build the exterior release and the optional Helios evaluation archive from the same payloads."""
from argparse import ArgumentParser
from dataclasses import dataclass
from io import BytesIO
import weather as storm
from itertools import product
from pathlib import Path
import runpy
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

WORK = Path(__file__).resolve().parent
REPO = WORK.parents[1]
WRITE_XML = runpy.run_path(str(REPO / 'tools' / 'build-fomod-package.py'))['write_installer_xml']
PREVIOUS = REPO / 'artifacts' / 'releases' / 'Azurite-III-Natural-Moon-Colors-2.1.3.zip'
PREVIOUS_SHA = 'd81e1bb8f9559dce56cb6b2cf713e9d10a3f012c08f913fbc7ac4816cc7169f1'
INPUTS = WORK.parent / 'azurite-moon-2.2.0' / 'inputs'
VERSION = '2.2.4'
TITLE = 'Azurite III - Natural Moon Colors'
SLUG = TITLE.replace(' - ', '-').replace(' ', '-')
ESP = TITLE + '.esp'
AZ = 'Azurite Weathers III.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
GAME = ('Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'Dragonborn.esm')
SUN = 'Azurite Sunsets.esp'
DRAGONS = 'Dragons Change Weather 2.esp'
ADDONS = {
    SUN: ('Sunsets', 'Sunrise and sunset', 'Azurite III lighting', 'Alluring Sunsets and Sunrises',
          'Keep the sunrise and sunset colors from Azurite Sunsets.esp.'),
    storm.HIDE: ('HideMoons', 'Moon visibility', 'Azurite III moon visibility', 'Hide Those Moons',
                 'Keep the dimmed and hidden moons from Azurite Weathers III - Hide Those Moons.esp.'),
    DRAGONS: ('Dragons', 'Helgen weather', 'Patch Helgen', 'Skip Helgen (Dragons Change Weather 2)',
              'Keep the Helgen weather from Dragons Change Weather 2.esp or another mod. '
              'This skips one record and requires no extra plugins.'),
}
GENERIC_HELIOS_STORMS = 'Helios_True Storms.esp'
FOREIGN_STORMS = (
    'Vanilla CS - True Storms Patch.esp', 'Vanilla CS Bottle Tweaks - True Storms Patch.esp',
    'True Storms x Cathedral - Weathers patch.esp', 'True Storms X Astralite Patch.esp',
    'ELFXWeathers_TS_Patch_Lucid.esp',
)
FOREIGN_INTERIORS = (
    'Helios_Vanilla CS_True Storms.esp', 'Helios_Vanilla CS Bottle Tweaks_True Storms.esp',
    'Helios_Astralite_True Storms.esp', 'Helios_Cathedral_True Storms.esp',
    'Helios_ELFX - Weathers_True Storms.esp',
)
EDITION_FLAG = 'StormWeather'
STANDARD = 'Standard'
# Weather patches sharing at least one Helios form with the Azurite III patch.
OTHER_HELIOS = tuple('Helios_' + name + '.esp' for name in (
    'Azurite II', 'Vanilla CS', 'Vanilla CS Bottle Tweaks', 'NAT III', 'NAT', 'Obsidian',
    'Obsidian_Supreme', 'Cathedral', 'Astralite', 'ELFX - Weathers', 'Vivid', 'RAID',
    'Wander', 'Classic Weathers Redone', 'Ebony', 'Manguz simplyOW', 'Nirn Whispers',
    'Real Weathers', 'Rustic', 'Obsidian - Copy', 'Obsidian_Supreme - Copy',
))
VERSION_FLAG = 'HeliosVersion'
EXTERIOR = 'Exterior'
VERSIONS = {EXTERIOR: 'Exterior only (keep Helios unchanged)',
            '101': 'Helios 1.01', '201': 'Helios 2.01'}


def sub(node, tag, body=None, **attrs):
    child = ET.SubElement(node, tag, attrs)
    child.text = body
    return child


def active(plugin):
    return ET.Element('fileDependency', file=plugin, state='Active')


def flag(name, value):
    return ET.Element('flagDependency', flag=name, value=value)


def dependencies(*items, operator='And', tag='dependencies'):
    group = ET.Element(tag, operator=operator)
    # Keep the actual master checks at the same level as the selected option.
    for item in items:
        if item.tag == 'dependencies' and item.get('operator') == operator:
            group.extend(item)
        else:
            group.append(item)
    return group


def either(*items):
    return dependencies(*items, operator='Or')


def selected(name, *values):
    # An empty value covers a choice that was never saved on a different profile.
    return either(*(flag(name, value) for value in values))


def off(plugin):
    return either(*(ET.Element('fileDependency', file=plugin, state=s) for s in ('Missing', 'Inactive')))


def any_active(names):
    return either(*map(active, names))


def none_active(names):
    return dependencies(*map(off, names))


# Interior add-ons never decide which exterior records or storm masters to install.
STORM_ADDONS = (storm.MERGE, *FOREIGN_STORMS)
NO_STORMS = dependencies(active(AZ), none_active((storm.TRUE, *STORM_ADDONS)))
PAIR = dependencies(active(storm.TRUE), active(storm.MERGE), none_active(FOREIGN_STORMS))
NO_PAIR = either(off(storm.TRUE), off(storm.MERGE), any_active(FOREIGN_STORMS))
INCOMPLETE = dependencies(active(AZ), off(storm.TRUE), any_active(STORM_ADDONS))
PRESERVE = either(any_active(FOREIGN_STORMS), dependencies(active(storm.TRUE), off(storm.MERGE)),
                  dependencies(active(storm.MERGE), off(storm.TRUE)))
PAIRED_EDITIONS = (storm.MAIN, storm.FUSION)
# Only the conditional file rules use selection flags. Defaults depend solely on active ESPs.
WEATHER = {
    '': dependencies(off(storm.TRUE), either(flag(EDITION_FLAG, STANDARD),
                                             dependencies(flag(EDITION_FLAG, ''), none_active(STORM_ADDONS)))),
    storm.PRESERVE: dependencies(NO_PAIR, either(active(storm.TRUE),
                               selected(EDITION_FLAG, storm.PRESERVE, *PAIRED_EDITIONS),
                               dependencies(flag(EDITION_FLAG, ''), any_active(STORM_ADDONS)))),
    storm.MAIN: dependencies(selected(EDITION_FLAG, storm.MAIN, STANDARD, storm.PRESERVE, ''), PAIR),
    storm.FUSION: dependencies(flag(EDITION_FLAG, storm.FUSION), PAIR),
}
OVERLAP = (*OTHER_HELIOS, GENERIC_HELIOS_STORMS, *FOREIGN_INTERIORS)
HELIOS_READY = dependencies(active(HELIOS), active(COMPAT), none_active(OVERLAP),
                            either(off(storm.INTERIOR), PAIR))
EXTERIOR_ONLY = either(off(HELIOS), off(COMPAT), any_active(OVERLAP),
                       dependencies(active(storm.INTERIOR), NO_PAIR))


def group(groups, title):
    g = sub(groups, 'group', name=title, type='SelectExactlyOne')
    return sub(g, 'plugins', order='Explicit')


def choice(choices, title, text, key, value, kind, *rules):
    item = sub(choices, 'plugin', name=title)
    sub(item, 'description', text)
    sub(sub(item, 'conditionFlags'), 'flag', value, name=key)
    descriptor = sub(item, 'typeDescriptor')
    if not rules:
        sub(descriptor, 'type', name=kind)
        return
    dynamic = sub(descriptor, 'dependencyType')
    sub(dynamic, 'defaultType', name=kind)
    patterns = sub(dynamic, 'patterns')
    for test, result in rules:
        pattern = sub(patterns, 'pattern')
        pattern.append(test if test.tag == 'dependencies' else dependencies(test))
        sub(pattern, 'type', name=result)


def addon_rule(plugin, enabled):
    key = ADDONS[plugin][0]
    state = flag(key, 'On' if enabled else 'Off')
    if plugin == DRAGONS:
        # This choice only omits a record. It never requires a Dragons master.
        detected = active(plugin) if enabled else off(plugin)
        return either(state, dependencies(flag(key, ''), detected))
    if enabled:
        return dependencies(selected(key, 'On', ''), active(plugin))
    return either(state, off(plugin))


def storm_group(page, sizes):
    options = group(page, 'True Storms and fog')
    choice(options, 'Azurite III storms and fog',
           'Use the normal Azurite III weather records. Choose this when True Storms is off '
           'and no other mod needs to keep its own storm and fog records.',
           EDITION_FLAG, STANDARD, 'NotUsable', (NO_STORMS, 'Recommended'), (INCOMPLETE, 'Optional'))
    choice(options, 'Skip shared storm and fog records',
           'Leave the 18 weather records shared with True Storms to your other mods. Choose '
           'this for True Storms alone or a custom setup. No storm plugins are required. '
           'Check other plugins for missing masters before playing. With Burjak installed, '
           'Main skips these same records.',
           EDITION_FLAG, storm.PRESERVE, 'Optional', (PRESERVE, 'Recommended'), (PAIR, 'NotUsable'))
    intro = (f'Requires {storm.TRUE} and {storm.MERGE} without a competing storm patch. '
             'Check the file size or archive name to distinguish the two editions. '
             'If unsure, Main keeps your current storm records.\n\n')
    choice(options, f'Burjak Main ({sizes[storm.MAIN]:,} bytes)',
           intro + 'Preserve all 18 shared storm and fog weathers. Load this patch after Burjak.',
           EDITION_FLAG, storm.MAIN, 'NotUsable', (PAIR, 'Recommended'))
    choice(options, f'Burjak Fusion ({sizes[storm.FUSION]:,} bytes)',
           intro + 'Use only with Fusion. Neutralize 17 weather tints and retain Fusion sounds, '
           'storm intensity and your selected moon visibility. Load this patch after Burjak.',
           EDITION_FLAG, storm.FUSION, 'NotUsable', (PAIR, 'Optional'))


def setup_page(steps, full, sizes):
    page = sub(steps, 'installStep', name=TITLE)
    groups = sub(page, 'optionalFileGroups', order='Explicit')
    intro = ('Active plugins set the defaults. Review them before installing. Keep only one '
             'Natural Moon Colors ESP enabled and load it after weather plugins. Reinstall when '
             'changing weather add-ons. Skyrim VR requires ESL support.\n\n')
    for name, (key, title, standard, label, detail) in ADDONS.items():
        choices = group(groups, title)
        base = (f'Use the Azurite III weather records. This can overwrite changes from {label} '
                f'if {name} is active.')
        choice(choices, standard, intro + base,
               key, 'Off', 'Recommended', (active(name), 'Optional'))
        choice(choices, label, intro + detail, key, 'On',
               'Optional' if name == DRAGONS else 'NotUsable', (active(name), 'Recommended'))
        intro = ''
    storm_group(groups, sizes)
    if full:
        versions = group(groups, 'Helios interior weather')
        for value, label in VERSIONS.items():
            if value == EXTERIOR:
                choice(versions, label, 'Keep all interior weather with Helios. Select this when '
                       'using a separate interior patch or an unlisted version.',
                       VERSION_FLAG, value, 'Recommended')
            else:
                choice(versions, label, f'Requires {HELIOS} and {COMPAT} without competing Helios '
                       'weather patches. Both versions use the same filenames. Check the installed '
                       'version first. Use only one Helios moon patch.', VERSION_FLAG, value,
                       'NotUsable', (HELIOS_READY, 'Optional'))


@dataclass(frozen=True)
class Variant:
    sunsets: bool
    hide: bool
    dragons: bool
    mode: str
    edition: str
    interiors: bool

    @property
    def helios(self):
        return self.mode != EXTERIOR

    @property
    def base(self):
        folder = 'Azurite' + ('Sunsets' if self.sunsets else '') + ('Hide' if self.hide else '')
        return folder + ('Helios' + self.mode if self.helios else '') + ('DCW' if self.dragons else '')

    @property
    def folder(self):
        return self.base + self.edition + ('HS' if self.interiors else '')

    def dependencies(self, full):
        # File checks must also guard flags restored from another profile.
        checks = [addon_rule(SUN, self.sunsets), addon_rule(storm.HIDE, self.hide),
                  addon_rule(DRAGONS, self.dragons), WEATHER[self.edition], active(AZ)]
        if self.helios and self.edition in PAIRED_EDITIONS:
            checks.append(active(storm.INTERIOR) if self.interiors else off(storm.INTERIOR))
        if full:
            if self.helios:
                checks.extend((flag(VERSION_FLAG, self.mode), HELIOS_READY))
            else:
                checks.append(either(selected(VERSION_FLAG, EXTERIOR, ''), EXTERIOR_ONLY))
        return dependencies(*checks)

    def check_base(self, src):
        masters = set(GAME) | {AZ}
        if self.sunsets:
            masters.add(SUN)
        if self.hide:
            masters.add(storm.HIDE)
        if self.helios:
            masters.update((HELIOS, COMPAT))
        owners = set(GAME) | ({HELIOS, COMPAT} if self.helios else set())
        if set(src.masters) != masters or not {k[0] for k in src.weather} <= {m.casefold() for m in owners}:
            raise ValueError(f'Unexpected master or weather owner for {self.base}')
        if self.dragons == (('skyrim.esm', 0xD9329) in src.weather):
            raise ValueError(f'Unexpected Helgen weather in {self.base}')


def editions(mode):
    for edition in WEATHER:
        yield edition, False
        if mode != EXTERIOR and edition in PAIRED_EDITIONS:
            yield edition, True


def title(full):
    return TITLE + (' - Helios evaluation' if full else '')


def installer(full, sizes):
    config = ET.Element('config', {'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                   'xsi:noNamespaceSchemaLocation': 'http://qconsulting.ca/fo3/ModConfig5.0.xsd'})
    sub(config, 'moduleName', title(full))
    config.append(dependencies(active(AZ), tag='moduleDependencies'))
    steps = sub(config, 'installSteps', order='Explicit')
    setup_page(steps, full, sizes)
    patterns = sub(sub(config, 'conditionalFileInstalls'), 'patterns')
    payloads = {}
    for switches in product((False, True), repeat=3):
        for mode in (VERSIONS if full else (EXTERIOR,)):
            for edition, interiors in editions(mode):
                spec = Variant(*switches, mode, edition, interiors)
                rule = sub(patterns, 'pattern')
                rule.append(spec.dependencies(full))
                sub(sub(rule, 'files'), 'folder', source=spec.folder, destination='', priority='0')
                if spec.folder in payloads:
                    raise ValueError(f'Duplicate installer target {spec.folder}')
                payloads[spec.folder] = spec
    # FOMOD Plus can unwrap a group of only nested conditions to its first child.
    for group in config.iter('dependencies'):
        if not any(child.tag in ('fileDependency', 'flagDependency') for child in group):
            raise ValueError(f'Ambiguous FOMOD group: {ET.tostring(group, encoding="unicode")[:240]}')
    return config, payloads


def metadata(full):
    info = ET.Element('fomod')
    sub(info, 'Name', title(full))
    sub(info, 'Version', VERSION, MachineVersion=VERSION)
    scope = ('Choose the matching Helios version for built-in interior support. ' if full else
             'Exterior weather only. Helios handles its own interior weather separately. ')
    sub(info, 'Description',
        'Neutralizes Moon Glare tints introduced by Azurite Weathers III while retaining '
        'weather-specific brightness. ' + scope +
        'Active plugins preselect the options. Review them before installing. '
        "Choose Main or Fusion when both True Storms and Burjak's patch are active. "
        'Load the single ESL-flagged ESP after the exterior weather plugins. '
        'Reinstall when changing weather mods. Skyrim VR requires ESL support.')
    return info


def xml_bytes(directory, name, node):
    path = directory / name
    # Keep one rule per line without adding whitespace to shared dependency trees.
    if node.tag == 'config':
        for item in node.findall('.//pattern') + node.findall('.//installStep'):
            item.tail = '\n'
    else:
        ET.indent(node, space='  ')
    WRITE_XML(ET.ElementTree(node), path)
    return path.read_bytes() + b'\n'


def credits(previous, full, sizes):
    attribution = previous.decode('utf-8').split('Built against')[0]
    scope = """Helios evaluation build for 1.01 and 2.01. Select the matching
version to correct Moon Glare in Helios_Azurite III.esp. The Helios
True Storms add-on keeps all its own weather. Select Exterior only
if you use a separate Helios moon patch or a different version.
""" if full else """Exterior weather only. This package contains no Helios weather
records and requires no Helios plugins. A separate Helios moon
patch can handle interior weather. Use only one copy of Natural
Moon Colors.
"""
    text = """True Storms Special Edition by fadingsignal
https://www.nexusmods.com/skyrimspecialedition/mods/2472

True Storms x Azurite III Patch by Burjak
https://www.nexusmods.com/skyrimspecialedition/mods/165197

Built against Azurite Weathers III 3.35, Alluring Sunsets and Sunrises
1.0, Hide Those Moons 2.0, True Storms SE 1.0.3 and Burjak's Main and
Fusion downloads (version 1).

""" + scope + f"""
This patch neutralizes Moon Glare RGB set by Azurite, preserving
approximate brightness for each weather and time of day. It keeps
inherited colors and hidden moons. Moon textures supply the colors.

Review the preselected options after enabling your weather plugins.
Alluring Sunsets and Hide Those Moons need their respective active
plugins. The Dragons Change Weather 2 option skips Helgen weather.
The public release leaves Helios interiors to a separate patch.

True Storms alone keeps its own storm and fog weather. If an exterior
storm patch is incomplete or conflicts with another recognized patch,
the installer skips the shared records without adding storm masters.
Check missing masters in other plugins separately before playing.
With True Storms and Burjak's Azurite III patch active, choose the
matching download. Both use the same plugin name.
Main ({sizes[storm.MAIN]:,} bytes) keeps the original storm and fog colors.
Fusion ({sizes[storm.FUSION]:,} bytes) neutralizes the Azurite tint while respecting
Hide Those Moons.

Load Burjak's plugin after True Storms, Azurite III and Hide Those Moons.
Load the Helios True Storms add-on after Burjak's plugin if present.
Load Natural Moon Colors after these weather plugins. Reinstall after
changing weather mods or switching editions. Skyrim VR needs ESL support.

Keep one Natural Moon Colors ESP active. Disable any earlier development
copy with a different filename before starting the game.
"""
    return (attribution + text.replace('\n', '\r\n')).encode('utf-8')


def write_archive(target, data):
    with NamedTemporaryFile(dir=target.parent, suffix='.zip', delete=False) as temp:
        staged = Path(temp.name)
    try:
        with ZipFile(staged, 'w') as archive:
            for path, raw in data.items():
                entry = ZipInfo(path, (2026, 12, 30, 0, 0, 0))
                entry.create_system = 0
                entry.external_attr = 32
                archive.writestr(entry, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(staged) as archive:
            if archive.namelist() != list(data) or archive.testzip() is not None:
                raise ValueError(f'Invalid output {target.name}')
        staged.replace(target)
    finally:
        staged.unlink(missing_ok=True)
    print(target.name, target.stat().st_size, 'bytes')


def build_payloads(specs, plugins):
    source = storm.verified_bytes(PREVIOUS, 2_000_000, PREVIOUS_SHA)
    files = {}
    parsed = {}
    with ZipFile(BytesIO(source)) as old:
        # The public build only reads the eight Azurite bases that contain no Helios data.
        if len(set(old.namelist())) != len(old.infolist()) or any(f.file_size > 1_000_000 for f in old.infolist()):
            raise ValueError('Unexpected source archive inventory')
        previous = old.read('fomod/Credits.txt')
        for folder, spec in specs.items():
            if spec.edition:
                continue
            raw = old.read(folder + '/' + ESP)
            base = storm.read_plugin(raw, ESP, payload=True)
            spec.check_base(base)
            parsed[folder] = base
            files[folder] = raw
    fusion_cache = {}
    for folder, spec in specs.items():
        if spec.edition:
            files[folder] = storm.variant(parsed[spec.base], ESP, plugins, spec.edition, spec.interiors, fusion_cache)
    return previous, files


def package(include_helios):
    plugins = storm.load_inputs(INPUTS, include_helios=include_helios)
    sizes = {storm.MAIN: plugins[storm.MERGE].size, storm.FUSION: plugins[storm.FUSION].size}
    configs = {full: installer(full, sizes) for full in ((False, True) if include_helios else (False,))}
    inventory = configs[include_helios][1]
    previous, payloads = build_payloads(inventory, plugins)
    for full, (config, specs) in configs.items():
        folder = WORK / ('helios' if full else 'exteriors')
        folder.mkdir(exist_ok=True)
        if len(specs) != (128 if full else 32) or not specs.items() <= inventory.items():
            raise ValueError('Inconsistent weather variant selection')
        files = {'fomod/info.xml': xml_bytes(folder, 'info.xml', metadata(full)),
                 'fomod/ModuleConfig.xml': xml_bytes(folder, 'ModuleConfig.xml', config),
                 'fomod/Credits.txt': credits(previous, full, sizes)}
        for path, spec in specs.items():
            if not full and (spec.helios or spec.interiors or b'helios' in payloads[path].lower()):
                raise ValueError(f'Unexpected Helios content in {path}')
            files[path + '/' + ESP] = payloads[path]
        suffix = '-Helios-Evaluation' if full else ''
        write_archive(WORK / f'{SLUG}-{VERSION}{suffix}.zip', files)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--helios-evaluation', action='store_true', help='Also build the private Helios test package.')
    package(parser.parse_args().helios_evaluation)
