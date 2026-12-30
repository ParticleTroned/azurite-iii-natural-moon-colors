"""Build the exterior release and the optional Helios evaluation archive from the same payloads."""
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
VERSION = '2.2.1'
TITLE = 'Azurite III - Natural Moon Colors'
SLUG = TITLE.replace(' - ', '-').replace(' ', '-')
ESP = TITLE + '.esp'
AZ = 'Azurite Weathers III.esp'
AZ2 = 'Azurite Weathers II.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
OPTIONALS = ('Azurite Sunsets.esp', storm.HIDE,
             'Dragons Change Weather 2.esp')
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
STORM_SIGNALS = (storm.TRUE, storm.MERGE, storm.INTERIOR, GENERIC_HELIOS_STORMS)
EDITION_FLAG = 'BurjakEdition'
# Weather patches sharing at least one Helios form with the Azurite III patch.
OVERLAP = (GENERIC_HELIOS_STORMS,) + tuple('Helios_' + name + '.esp' for name in (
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


def off(plugin):
    return either(*(ET.Element('fileDependency', file=plugin, state=s) for s in ('Missing', 'Inactive')))


def any_active(names):
    return either(*map(active, names))


def none_active(names):
    return dependencies(*map(off, names))


# Visibility and payload selection use the same predicates, including after a saved choice is restored.
REQUIRED = (active(AZ), off(AZ2))
NO_FOREIGN = none_active(FOREIGN_STORMS)
NO_STORMS = none_active(STORM_SIGNALS)
PAIR = dependencies(active(storm.TRUE), active(storm.MERGE))
PARENTS = dependencies(either(active(HELIOS), dependencies(off(COMPAT), off(GENERIC_HELIOS_STORMS))),
                       either(off(storm.INTERIOR), active(COMPAT)))
PAIR_ALLOWED = (PAIR, PARENTS, NO_FOREIGN)


def step(steps, title, *rules):
    page = sub(steps, 'installStep', name=title)
    page.append(dependencies(*rules, tag='visible'))
    return page


def group(step, title, mode):
    groups = sub(step, 'optionalFileGroups', order='Explicit')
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
    choice(options, title, detail + ' Reinstall after fixing the load order.', 'NotUsable')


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
           NO_FOREIGN, PARENTS, off(storm.TRUE), any_active(STORM_SIGNALS[1:]))
    notice(steps, "Missing Burjak's Azurite III patch",
           'TrueStormsSE.esp is active. Enable True Storm x Azurite III Patch.esp from either '
           "Burjak's Main or Fusion download. Both use the same filename.",
           NO_FOREIGN, PARENTS, active(storm.TRUE), off(storm.MERGE))


def storm_page(steps):
    page = step(steps, 'True Storms and Azurite III', *PAIR_ALLOWED)
    options = group(page, "Which of Burjak's downloads supplies your active ESP?", 'SelectExactlyOne')
    intro = ("Both downloads provide True Storm x Azurite III Patch.esp. Check the winning file's "
             "size in bytes or the original archive name.\n\n")
    order = ("\n\nLoad Burjak's patch after Azurite III, True Storms and Hide Those Moons. "
             "Load Natural Moon Colors after Burjak's patch. Reinstall when switching editions.")
    choice(options, 'Main - True Storm x Azurite III Patch',
           intro + 'Main v1 (80,780 bytes) preserves all 18 exterior weathers, '
           'including six with vanilla fog colors and twelve with hidden moons.' + order,
           'Recommended', storm.MAIN, EDITION_FLAG)
    choice(options, 'Fusion - True storms X Azurite fusion patch',
           intro + 'Fusion v1 (88,116 bytes) removes the Azurite tint from 17 weathers. '
           'It keeps Fusion sounds and storm intensity. It respects dim or hidden moons from '
           'Hide Those Moons when active.' + order,
           'Optional', storm.FUSION, EDITION_FLAG)


def helios_pages(steps):
    valid = (active(COMPAT), active(HELIOS), NO_FOREIGN, either(NO_STORMS, PAIR))
    conflict = step(steps, 'Multiple Helios weather patches detected', *valid, any_active(OVERLAP))
    choice(group(conflict, 'Only exterior weather will be patched', 'SelectAll'),
           'Preserve Helios interior weather',
           'Another active Helios weather patch edits the same records. The installer will '
           'adjust only Azurite exteriors. To use the built-in interior correction, keep the '
           'Helios weather patches for Azurite III and disable competing ones.', 'Required')
    page = step(steps, 'Helios version', *valid, none_active(OVERLAP))
    choices = group(page, 'Which version of Helios is installed?', 'SelectExactlyOne')
    intro = ('Helios 1.01 and 2.01 have different lightning settings under the same plugin names. '
             'Check the version in your mod manager.\n\n')
    for value, label in VERSIONS.items():
        body = ('Use this if you have a separate Helios moon patch or an unlisted version. '
                'All interior weather stays with Helios.' if value == EXTERIOR else
                f'Includes the Moon Glare correction for {label}. It preserves the Helios True Storms '
                'add-on when active. Use only one Helios moon patch.')
        choice(choices, label, intro + body, 'Recommended' if value == EXTERIOR else 'Optional', value)


def match(switches, mode, edition, interiors, full):
    # Reject unrelated choices before testing lists of inactive files.
    checks = []
    if edition:
        checks.append(flag(EDITION_FLAG, edition))
    if mode != EXTERIOR:
        checks.append(flag(VERSION_FLAG, mode))
    if edition and mode != EXTERIOR:
        checks.append((active if interiors else off)(storm.INTERIOR))
    checks.extend((active if on else off)(name) for name, on in zip(OPTIONALS, switches, strict=True))
    checks.extend(REQUIRED)
    if mode != EXTERIOR:
        checks.extend((active(COMPAT), active(HELIOS)))
    else:
        checks.append(PARENTS)
    checks.append(PAIR if edition else NO_STORMS)
    checks.append(NO_FOREIGN)
    if full:
        conflicts = OVERLAP if edition else OVERLAP[1:]
        if mode == EXTERIOR:
            checks.append(either(off(COMPAT), flag(VERSION_FLAG, EXTERIOR), any_active(conflicts)))
        else:
            checks.append(none_active(conflicts))
    return dependencies(*checks)


def editions(mode):
    yield '', False
    for edition in (storm.MAIN, storm.FUSION):
        yield edition, False
        if mode != EXTERIOR:
            yield edition, True


def title(full):
    return TITLE + (' - Helios evaluation' if full else '')


def installer(full):
    config = ET.Element('config', {'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                   'xsi:noNamespaceSchemaLocation': 'http://qconsulting.ca/fo3/ModConfig5.0.xsd'})
    sub(config, 'moduleName', title(full))
    config.append(dependencies(*REQUIRED, tag='moduleDependencies'))
    steps = sub(config, 'installSteps', order='Explicit')
    notices(steps)
    storm_page(steps)
    if full:
        helios_pages(steps)
    patterns = sub(sub(config, 'conditionalFileInstalls'), 'patterns')
    payloads = {}
    for switches in product((False, True), repeat=len(OPTIONALS)):
        sun, hide, dragons = switches
        for mode in (VERSIONS if full else (EXTERIOR,)):
            folder = 'Azurite' + ('Sunsets' if sun else '') + ('Hide' if hide else '')
            if mode != EXTERIOR:
                folder += 'Helios' + mode
            if dragons:
                folder += 'DCW'
            base = folder + '/' + ESP
            for edition, interiors in editions(mode):
                target = folder + edition + ('HS' if interiors else '')
                rule = sub(patterns, 'pattern')
                rule.append(match(switches, mode, edition, interiors, full))
                sub(sub(rule, 'files'), 'folder', source=target, destination='', priority='0')
                payloads[target + '/' + ESP] = (base, edition, interiors)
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


def credits(previous, full):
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

""" + scope + """
This patch neutralizes Moon Glare RGB set by Azurite, preserving
approximate brightness for each weather and time of day. It keeps
inherited colors and hidden moons. Moon textures supply the colors.

If you use True Storms, install one of Burjak's downloads. Both have
the same plugin name. Choose the active file in the installer.
Main (80,780 bytes) keeps the original storm and fog colors.
Fusion (88,116 bytes) neutralizes the Azurite tint while respecting
Hide Those Moons.

Load Burjak's plugin after True Storms, Azurite III and Hide Those Moons.
Load the Helios True Storms add-on after Burjak's plugin if present.
Load Natural Moon Colors after these weather plugins. Reinstall after
changing weather mods or switching editions. Skyrim VR needs ESL support.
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


def build_payloads(specs):
    source = storm.verified_bytes(PREVIOUS, 2_000_000, PREVIOUS_SHA)
    sources = {base for base, _, _ in specs.values()}
    inventory = sources | {'fomod/info.xml', 'fomod/ModuleConfig.xml', 'fomod/Credits.txt'}
    with ZipFile(BytesIO(source)) as old:
        if (len(sources) != 24 or len(old.namelist()) != len(inventory) or
                set(old.namelist()) != inventory or any(f.file_size > 1_000_000 for f in old.infolist())):
            raise ValueError('Unexpected source archive inventory')
        originals = {path: old.read(path) for path in sources}
        previous = old.read('fomod/Credits.txt')
    plugins = storm.load_inputs(INPUTS)
    parsed = {path: storm.read_plugin(raw, ESP, payload=True) for path, raw in originals.items()}
    files = {}
    fusion_cache = {}
    for path, (base, edition, interiors) in specs.items():
        raw = originals[base]
        if edition:
            raw = storm.variant(parsed[base], ESP, plugins, edition, interiors, fusion_cache)
        files[path] = raw
    return previous, files


def package():
    configs = {full: installer(full) for full in (False, True)}
    previous, payloads = build_payloads(configs[True][1])
    for full, (config, specs) in configs.items():
        folder = WORK / ('helios' if full else 'exteriors')
        folder.mkdir(exist_ok=True)
        if len(specs) != (104 if full else 24) or not specs.items() <= configs[True][1].items():
            raise ValueError('Inconsistent weather variant selection')
        files = {'fomod/info.xml': xml_bytes(folder, 'info.xml', metadata(full)),
                 'fomod/ModuleConfig.xml': xml_bytes(folder, 'ModuleConfig.xml', config),
                 'fomod/Credits.txt': credits(previous, full)}
        for path in specs:
            raw = payloads[path]
            if not full and b'helios' in raw.lower():
                raise ValueError(f'Unexpected Helios content in {path}')
            files[path] = raw
        suffix = '-Helios-Evaluation' if full else ''
        write_archive(WORK / f'{SLUG}-{VERSION}{suffix}.zip', files)


if __name__ == '__main__':
    package()
