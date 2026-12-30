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
VERSION = '2.2.2'
TITLE = 'Azurite III - Natural Moon Colors'
SLUG = TITLE.replace(' - ', '-').replace(' ', '-')
ESP = TITLE + '.esp'
AZ = 'Azurite Weathers III.esp'
AZ2 = 'Azurite Weathers II.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
GAME = ('Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'Dragonborn.esm')
SUN = 'Azurite Sunsets.esp'
DRAGONS = 'Dragons Change Weather 2.esp'
LEGACY = ('Azurite - Natural Moon Colors.esp', 'Azurite - Natural Moon Colors - Helios.esp',
          'Azurite Sunsets - Neutral Moon Glare - Night Only.esp')
GENERIC_HELIOS_STORMS = 'Helios_True Storms.esp'
# The companion plugins require the competing exterior storm patches, even if a master is missing.
FOREIGN_STORMS = (
    'Vanilla CS - True Storms Patch.esp', 'Vanilla CS Bottle Tweaks - True Storms Patch.esp',
    'True Storms x Cathedral - Weathers patch.esp', 'True Storms X Astralite Patch.esp',
    'ELFXWeathers_TS_Patch_Lucid.esp',
    'Helios_Vanilla CS_True Storms.esp', 'Helios_Vanilla CS Bottle Tweaks_True Storms.esp',
    'Helios_Astralite_True Storms.esp', 'Helios_Cathedral_True Storms.esp',
    'Helios_ELFX - Weathers_True Storms.esp',
)
STORM_ADDONS = (storm.MERGE, storm.INTERIOR, GENERIC_HELIOS_STORMS)
EDITION_FLAG = 'BurjakEdition'
# Weather patches sharing at least one Helios form with the Azurite III patch.
OTHER_HELIOS = tuple('Helios_' + name + '.esp' for name in (
    'Azurite II', 'Vanilla CS', 'Vanilla CS Bottle Tweaks', 'NAT III', 'NAT', 'Obsidian',
    'Obsidian_Supreme', 'Cathedral', 'Astralite', 'ELFX - Weathers', 'Vivid', 'RAID',
    'Wander', 'Classic Weathers Redone', 'Ebony', 'Manguz simplyOW', 'Nirn Whispers',
    'Real Weathers', 'Rustic', 'Obsidian - Copy', 'Obsidian_Supreme - Copy',
))
VERSION_FLAG = 'HeliosVersion'
EXTERIOR = 'Exterior'
VERSIONS = {EXTERIOR: 'Exterior only - separate patch or unknown Helios version',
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
    group.extend(items)
    return group


def either(*items):
    return dependencies(*items, operator='Or')


def switch(plugin, enabled):
    return active(plugin) if enabled else off(plugin)


def off(plugin):
    return either(*(ET.Element('fileDependency', file=plugin, state=s) for s in ('Missing', 'Inactive')))


def any_active(names):
    return either(*map(active, names))


def none_active(names):
    return dependencies(*map(off, names))


# Visibility and payload selection use the same predicates, including after a saved choice is restored.
REQUIRED = (active(AZ), off(AZ2))
NO_FOREIGN = none_active(FOREIGN_STORMS)
NO_STORMS = none_active((storm.TRUE, *STORM_ADDONS))
PAIR = dependencies(active(storm.TRUE), active(storm.MERGE))
PARENTS = dependencies(either(active(HELIOS), dependencies(off(COMPAT), off(GENERIC_HELIOS_STORMS))),
                       either(off(storm.INTERIOR), active(COMPAT)))
ELIGIBLE = (PARENTS, NO_FOREIGN)
OVERLAP = (*OTHER_HELIOS, GENERIC_HELIOS_STORMS)


def step(steps, title, *rules):
    page = sub(steps, 'installStep', name=title)
    page.append(dependencies(*rules, tag='visible'))
    return sub(page, 'optionalFileGroups', order='Explicit')


def group(groups, title, mode):
    g = sub(groups, 'group', name=title, type=mode)
    return sub(g, 'plugins', order='Explicit')


def choice(choices, title, text, kind, value=None, flag=VERSION_FLAG):
    item = sub(choices, 'plugin', name=title)
    sub(item, 'description', text)
    if value:
        sub(sub(item, 'conditionFlags'), 'flag', value, name=flag)
    sub(sub(item, 'typeDescriptor'), 'type', name=kind)


def notice(steps, title, detail, *rules):
    page = step(steps, title, *rules)
    options = group(page, 'No files will be installed. Choose Cancel.', 'SelectAny')
    choice(options, title, detail + ' Reinstall after correcting this setup.', 'NotUsable')


def notices(steps):
    notice(steps, 'Conflicting True Storms patch',
           'A True Storms patch for another weather overhaul is active. Check for ELFX Lucid, '
           'Astralite, Cathedral or either Vanilla CS patch and their Helios add-ons. '
           'Use only the True Storms patch for Azurite III.',
           any_active(FOREIGN_STORMS))
    notice(steps, 'Missing Helios dependency',
           'Helios weather patches need Helios.esp. The Helios storm patch for Azurite III also '
           'needs Helios_Azurite III.esp. Enable the missing plugin or disable its add-on.',
           NO_FOREIGN, either(dependencies(off(HELIOS), any_active((COMPAT, GENERIC_HELIOS_STORMS))),
                              dependencies(active(storm.INTERIOR), off(COMPAT))))
    notice(steps, 'Missing True Storms master',
           'A storm add-on is active without TrueStormsSE.esp. Enable True Storms and the '
           'matching Azurite III patch, or disable all True Storms add-ons.',
           NO_FOREIGN, PARENTS, off(storm.TRUE), any_active(STORM_ADDONS))
    notice(steps, "Missing Burjak's Azurite III patch",
           'TrueStormsSE.esp is active. Enable True Storm x Azurite III Patch.esp from either '
           "Burjak's Main or Fusion download. Both use the same filename.",
           NO_FOREIGN, PARENTS, active(storm.TRUE), off(storm.MERGE))


    upgrade = step(steps, 'Earlier moon patch detected', any_active(LEGACY),
                   either(NO_STORMS, PAIR), *ELIGIBLE)
    choice(group(upgrade, 'Keep only the new ESP active before starting the game', 'SelectAll'),
           'Replace the earlier moon patch',
           'An earlier plugin is active. After installing, disable any of these older plugins '
           'that remain enabled.\n\n' + '\n'.join(LEGACY) + '\n\nKeep ' + ESP + ' enabled. '
           'The installer cannot disable other mods for you.', 'Required')


def storm_group(page, sizes):
    options = group(page, "Which of Burjak's downloads supplies your active ESP?", 'SelectExactlyOne')
    intro = (f'Both downloads provide {storm.MERGE}. Check the file size in bytes or '
             'the original archive name. If unsure, Main leaves the storm records untouched.\n\n')
    order = ("\n\nLoad Burjak's patch after Azurite III, True Storms and Hide Those Moons. "
             "Load Natural Moon Colors after the weather patches. Reinstall when switching editions.")
    choice(options, f'Main ({sizes[storm.MAIN]:,} bytes)',
           intro + 'True Storm x Azurite III Patch v1 preserves all 18 exterior weathers, '
           'including six with vanilla fog colors and twelve with hidden moons.' + order,
           'Recommended', storm.MAIN, EDITION_FLAG)
    choice(options, f'Fusion ({sizes[storm.FUSION]:,} bytes)',
           intro + 'True storms X Azurite fusion patch v1 removes the Azurite tint from 17 weathers. '
           'It keeps Fusion sounds and storm intensity, and respects dim or hidden moons from '
           'Hide Those Moons when active.' + order, 'Optional', storm.FUSION, EDITION_FLAG)


def version_group(page):
    choices = group(page, 'Which version of Helios is installed?', 'SelectExactlyOne')
    intro = ('Helios 1.01 and 2.01 have different lightning settings under the same plugin names. '
             'Check the version in your mod manager.\n\n')
    for value, label in VERSIONS.items():
        body = ('Use this if you have a separate Helios moon patch or an unlisted version. '
                'All interior weather stays with Helios.' if value == EXTERIOR else
                f'Includes the Moon Glare correction for {label}. It preserves the Helios True Storms '
                'add-on when active. Use only one Helios moon patch.')
        choice(choices, label, intro + body, 'Recommended' if value == EXTERIOR else 'Optional', value)


def setup_pages(steps, full, sizes):
    # A single page keeps edition and version selections together across installer navigation.
    exterior = (off(COMPAT),) if full else ()
    for storms, weather in ((False, NO_STORMS), (True, PAIR)):
        page = step(steps, 'True Storms and Azurite III' if storms else 'Azurite III',
                    weather, *exterior, *ELIGIBLE)
        if storms:
            storm_group(page, sizes)
        else:
            choice(group(page, 'Automatic exterior patch', 'SelectAll'), ESP,
                   'One plugin corrects Moon Glare and keeps the original moon textures. '
                   'Sunsets, Hide Those Moons and Dragons Change Weather 2 are detected automatically. '
                   'Helios interiors stay unchanged. Load after weather plugins and reinstall '
                   'when you change them. Skyrim VR requires ESL support.', 'Required')
        if not full:
            continue
        compatible = (active(COMPAT), weather, *ELIGIBLE)
        conflict = step(steps, 'Multiple Helios weather patches detected', *compatible, any_active(OVERLAP))
        choice(group(conflict, 'Only exterior weather will be patched', 'SelectAll'),
               'Preserve Helios interior weather',
               'Another active Helios weather patch edits the same records. The installer will '
               'adjust only Azurite exteriors. Use a single compatible Helios weather setup for '
               'built-in interior support.', 'Required')
        versions = step(steps, 'True Storms and Helios' if storms else 'Helios version',
                        *compatible, none_active(OVERLAP))
        if storms:
            storm_group(conflict, sizes)
            storm_group(versions, sizes)
        version_group(versions)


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
        # File checks short-circuit before flag lookups, which can revisit several installer pages.
        checks = [switch(SUN, self.sunsets), switch(storm.HIDE, self.hide), switch(DRAGONS, self.dragons),
                  PAIR if self.edition else NO_STORMS, *REQUIRED]
        if self.helios:
            checks.extend((active(COMPAT), active(HELIOS)))
            if self.edition:
                checks.append(switch(storm.INTERIOR, self.interiors))
        else:
            checks.append(PARENTS)
        if self.edition:
            checks.append(flag(EDITION_FLAG, self.edition))
        if self.helios:
            checks.append(flag(VERSION_FLAG, self.mode))
        checks.append(NO_FOREIGN)
        if full:
            competitors = OVERLAP if self.edition else OTHER_HELIOS
            if self.helios:
                checks.append(none_active(competitors))
            else:
                checks.append(either(off(COMPAT), any_active(competitors), flag(VERSION_FLAG, EXTERIOR)))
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
    yield '', False
    for edition in (storm.MAIN, storm.FUSION):
        yield edition, False
        if mode != EXTERIOR:
            yield edition, True


def title(full):
    return TITLE + (' - Helios evaluation' if full else '')


def installer(full, sizes):
    config = ET.Element('config', {'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                   'xsi:noNamespaceSchemaLocation': 'http://qconsulting.ca/fo3/ModConfig5.0.xsd'})
    sub(config, 'moduleName', title(full))
    config.append(dependencies(*REQUIRED, tag='moduleDependencies'))
    steps = sub(config, 'installSteps', order='Explicit')
    notices(steps)
    setup_pages(steps, full, sizes)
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
        'Detects Sunsets, Hide Those Moons and Dragons Change Weather 2. '
        "Select Burjak's Main or Fusion download when using True Storms. "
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

If you use True Storms, install one of Burjak's downloads. Both have
the same plugin name. Choose the active file in the installer.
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
        if len(specs) != (104 if full else 24) or not specs.items() <= inventory.items():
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
