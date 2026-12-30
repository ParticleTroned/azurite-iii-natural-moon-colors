"""Repackage the verified 2.1.3 weather variants with True Storms using FOMOD 5.0."""
from hashlib import sha256
import weather as storm
from itertools import product
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

WORK = Path(__file__).resolve().parent
REPO = WORK.parents[1]
WRITE_XML = runpy.run_path(str(REPO / 'tools' / 'build-fomod-package.py'))['write_installer_xml']
PREVIOUS = REPO / 'artifacts' / 'releases' / 'Azurite-III-Natural-Moon-Colors-2.1.3.zip'
PREVIOUS_SHA = 'd81e1bb8f9559dce56cb6b2cf713e9d10a3f012c08f913fbc7ac4816cc7169f1'
VERSION = '2.2.0'
TITLE = 'Azurite III - Natural Moon Colors'
ESP = TITLE + '.esp'
AZ = 'Azurite Weathers III.esp'
AZ2 = 'Azurite Weathers II.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
OPTIONALS = ('Azurite Sunsets.esp', storm.HIDE,
             'Dragons Change Weather 2.esp')
OTHER_STORM_WEATHERS = (
    'Vanilla CS - True Storms Patch.esp', 'Vanilla CS Bottle Tweaks - True Storms Patch.esp',
    'True Storms x Cathedral - Weathers patch.esp', 'True Storms X Astralite Patch.esp',
)
OTHER_HELIOS_STORMS = (
    'Helios_True Storms.esp', 'Helios_Vanilla CS_True Storms.esp',
    'Helios_Vanilla CS Bottle Tweaks_True Storms.esp', 'Helios_Astralite_True Storms.esp',
    'Helios_Cathedral_True Storms.esp', 'Helios_ELFX - Weathers_True Storms.esp',
)
STORMS = (storm.TRUE, storm.MERGE, storm.INTERIOR) + OTHER_HELIOS_STORMS + OTHER_STORM_WEATHERS
EDITION_FLAG = 'BurjakEdition'
# Weather patches sharing at least one Helios form with the Azurite III patch.
OVERLAP = OTHER_HELIOS_STORMS + tuple('Helios_' + name + '.esp' for name in (
    'Azurite II', 'Vanilla CS', 'Vanilla CS Bottle Tweaks', 'NAT III', 'NAT', 'Obsidian',
    'Obsidian_Supreme', 'Cathedral', 'Astralite', 'ELFX - Weathers', 'Vivid', 'RAID',
    'Wander', 'Classic Weathers Redone', 'Ebony', 'Manguz simplyOW', 'Nirn Whispers',
    'Real Weathers', 'Rustic', 'Obsidian - Copy', 'Obsidian_Supreme - Copy',
))
VERSION_FLAG = 'HeliosVersion'
EXTERIOR = 'Exterior'
VERSIONS = {EXTERIOR: 'Other or unknown version (exterior weather only)',
            '101': 'Helios 1.01', '201': 'Helios 2.01'}


def sub(node, tag, body=None, **attrs):
    child = ET.SubElement(node, tag, attrs)
    child.text = body
    return child


def state(node, plugin, active=True):
    if active:
        sub(node, 'fileDependency', file=plugin, state='Active')
    else:
        absent = sub(node, 'dependencies', operator='Or')
        for s in ('Missing', 'Inactive'):
            sub(absent, 'fileDependency', file=plugin, state=s)


def any_active(node, names, tag='dependencies'):
    group = sub(node, tag, operator='Or')
    for plugin in names:
        state(group, plugin)


def none_active(node, names):
    for plugin in names:
        state(node, plugin, False)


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


def requirements(node):
    state(node, AZ)
    state(node, AZ2, False)
    valid = sub(node, 'dependencies', operator='Or')
    state(valid, COMPAT, False)
    state(valid, HELIOS)


def storm_pair(node):
    state(node, storm.TRUE)
    state(node, storm.MERGE)
    none_active(node, OTHER_STORM_WEATHERS)


def require_interior_parent(node):
    valid = sub(node, 'dependencies', operator='Or')
    state(valid, storm.INTERIOR, False)
    state(valid, COMPAT)


def storm_page(steps):
    step = sub(steps, 'installStep', name='True Storms and Azurite III')
    visible = sub(step, 'visible', operator='And')
    storm_pair(visible)
    require_interior_parent(visible)
    options = group(step, "Which of Burjak's downloads did you install?", 'SelectExactlyOne')
    intro = ("Both editions use the same ESP filename. Check the original download name in your mod manager.\n\n")
    order = ("\n\nLoad Burjak's patch after Azurite III, True Storms and Hide Those Moons. "
             "Load Natural Moon Colors after all weather patches.")
    choice(options, 'Main file - True Storm x Azurite III Patch',
           intro + 'Keeps the original True Storms appearance, including vanilla fog colours and hidden moons.' + order,
           'Recommended', storm.MAIN, EDITION_FLAG)
    choice(options, 'Optional file - True storms X Azurite fusion patch',
           intro + 'Uses Azurite visuals with True Storms sounds and intensity. Removes the Azurite moon tint '
           'while preserving the brightness or visibility set by Hide Those Moons.' + order,
           'Optional', storm.FUSION, EDITION_FLAG)


def storm_notice(steps):
    step = sub(steps, 'installStep', name='Check the True Storms setup')
    invalid = sub(step, 'visible', operator='Or')
    any_active(invalid, OTHER_STORM_WEATHERS)
    missing = sub(invalid, 'dependencies', operator='And')
    any_active(missing, STORMS)
    pair = sub(missing, 'dependencies', operator='Or')
    state(pair, storm.TRUE, False)
    state(pair, storm.MERGE, False)
    orphan = sub(invalid, 'dependencies', operator='And')
    state(orphan, storm.INTERIOR)
    state(orphan, COMPAT, False)
    choice(group(step, 'Incompatible or missing weather plugins. Choose Cancel.', 'SelectAny'),
           'No files will be installed.',
           'Enable TrueStormsSE.esp and one edition of Burjak\'s True Storm x Azurite III Patch.esp. '
           'The Helios storm add-on also needs Helios_Azurite III.esp. '
           'Disable True Storms patches for other exterior weather overhauls, then reinstall.',
           'NotUsable')


def pages(config):
    steps = sub(config, 'installSteps', order='Explicit')
    storm_page(steps)
    for conflict in (True, False):
        name = 'Multiple Helios weather patches detected' if conflict else 'Helios version'
        step = sub(steps, 'installStep', name=name)
        visible = sub(step, 'visible', operator='And')
        state(visible, COMPAT)
        state(visible, HELIOS)
        valid = sub(visible, 'dependencies', operator='Or')
        storm_pair(sub(valid, 'dependencies', operator='And'))
        none_active(sub(valid, 'dependencies', operator='And'), STORMS)
        if conflict:
            any_active(visible, OVERLAP)
            choice(group(step, 'Only exterior weather will be patched', 'SelectAll'),
                   'Preserve Helios interior weather',
                   'Another active Helios weather patch edits the same records. The installer will '
                   'adjust only Azurite exteriors. To patch interiors, keep just the Helios weather '
                   'patch for Azurite III and reinstall.', 'Required')
            continue
        none_active(visible, OVERLAP)
        choices = group(step, 'Which version of Helios is installed?', 'SelectExactlyOne')
        intro = ('Helios 1.01 and 2.01 use the same plugin names but different lightning settings. '
                 'Check the Helios version in your mod manager.\n\n')
        for value, label in VERSIONS.items():
            body = ('This option leaves all Helios interior weather unchanged.' if value == EXTERIOR
                    else f'This option preserves the lightning and weather settings of {label}.')
            choice(choices, label, intro + body,
                   'Recommended' if value == EXTERIOR else 'Optional', value)
    storm_notice(steps)


def match(node, switches, mode, edition, interiors):
    # Reject unrelated variants before scanning the exclusion lists.
    if edition:
        sub(node, 'flagDependency', flag=EDITION_FLAG, value=edition)
    if mode != EXTERIOR:
        sub(node, 'flagDependency', flag=VERSION_FLAG, value=mode)
        state(node, COMPAT)
        state(node, HELIOS)
        if edition:
            state(node, storm.INTERIOR, interiors)
    for plugin, on in zip(OPTIONALS, switches, strict=True):
        state(node, plugin, on)
    state(node, AZ)
    state(node, AZ2, False)
    if mode == EXTERIOR:
        route = sub(node, 'dependencies', operator='Or')
        state(route, COMPAT, False)
        enabled = sub(route, 'dependencies', operator='And')
        state(enabled, HELIOS)
        fallback = sub(enabled, 'dependencies', operator='Or')
        sub(fallback, 'flagDependency', flag=VERSION_FLAG, value=EXTERIOR)
        any_active(fallback, OVERLAP)
    else:
        none_active(node, OVERLAP)
    # Recheck the plugins if the manager restores choices from a previous installation.
    if not edition:
        none_active(node, STORMS)
    else:
        storm_pair(node)
        if mode == EXTERIOR:
            require_interior_parent(node)


def editions(mode):
    yield '', False
    for edition in (storm.MAIN, storm.FUSION):
        yield edition, False
        if mode != EXTERIOR:
            yield edition, True


def installer():
    config = ET.Element('config', {'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                   'xsi:noNamespaceSchemaLocation': 'http://qconsulting.ca/fo3/ModConfig5.0.xsd'})
    sub(config, 'moduleName', TITLE)
    requirements(sub(config, 'moduleDependencies', operator='And'))
    pages(config)
    patterns = sub(sub(config, 'conditionalFileInstalls'), 'patterns')
    payloads = {}
    for switches in product((False, True), repeat=len(OPTIONALS)):
        sun, hide, dragons = switches
        for mode in VERSIONS:
            folder = 'Azurite' + ('Sunsets' if sun else '') + ('Hide' if hide else '')
            if mode != EXTERIOR:
                folder += 'Helios' + mode
            if dragons:
                folder += 'DCW'
            base = folder + '/' + ESP
            for edition, interiors in editions(mode):
                target = folder + edition + ('HS' if interiors else '')
                rule = sub(patterns, 'pattern')
                match(sub(rule, 'dependencies', operator='And'), switches, mode, edition, interiors)
                sub(sub(rule, 'files'), 'folder', source=target, destination='', priority='0')
                payloads[target + '/' + ESP] = (base, edition, interiors)
    return config, payloads


def metadata():
    info = ET.Element('fomod')
    sub(info, 'Name', TITLE)
    sub(info, 'Version', VERSION, MachineVersion=VERSION)
    sub(info, 'Description',
        'Neutralizes Moon Glare tints introduced by Azurite Weathers III while retaining '
        'weather-specific brightness. Detects Sunsets, Hide Those Moons and Dragons Change Weather 2. '
        "Supports True Storms with Burjak's Main or Fusion patch. Select the matching download "
        'and Helios version when prompted. Load the single ESL-flagged ESP after your weather plugins. '
        'Reinstall when changing weather mods. Skyrim VR requires ESL support.')
    return info


def xml_bytes(name, node):
    path = WORK / name
    ET.indent(node, space='  ')
    WRITE_XML(ET.ElementTree(node), path)
    return path.read_bytes() + b'\n'


def credits(previous):
    attribution = previous.decode('utf-8').split('Built against')[0]
    text = """True Storms Special Edition by fadingsignal
https://www.nexusmods.com/skyrimspecialedition/mods/2472

True Storms x Azurite III Patch by Burjak
https://www.nexusmods.com/skyrimspecialedition/mods/165197

Built against Azurite III 3.35, Helios 1.01 and 2.01, Alluring Sunsets and
Sunrises 1.0, Hide Those Moons 2.0, True Storms SE 1.0.3 and Burjak's
Main and Fusion downloads (version 1).

For True Storms, use one of Burjak's two downloads. Both have the same
plugin name. Match your download when prompted. Main preserves vanilla
storm colours. Fusion neutralizes Azurite's Moon Glare and respects Hide
Those Moons. Helios True Storms keeps its own interior weather.

Load Burjak's plugin after True Storms, Azurite III and Hide Those Moons.
Load the Helios True Storms add-on after Burjak's plugin if you use it.
Load Natural Moon Colors last among these weather patches. Reinstall
after changing weather mods or switching editions.
"""
    return (attribution + text.replace('\n', '\r\n')).encode('utf-8')


def package():
    if sha256(PREVIOUS.read_bytes()).hexdigest() != PREVIOUS_SHA:
        raise ValueError('Unverified input release')
    config, payloads = installer()
    plugins = storm.load_inputs(WORK / 'inputs')
    with ZipFile(PREVIOUS) as old:
        data = {'fomod/info.xml': xml_bytes('info.xml', metadata()),
                'fomod/ModuleConfig.xml': xml_bytes('ModuleConfig.xml', config),
                'fomod/Credits.txt': credits(old.read('fomod/Credits.txt'))}
        sources = {base for base, _, _ in payloads.values()}
        if len(payloads) != 104 or len(sources) != 24 or set(old.namelist()) != sources | set(data):
            raise ValueError('Weather variant inventory mismatch')
        originals = {path: old.read(path) for path in sources}
        for path, (base, edition, interiors) in payloads.items():
            raw = originals[base]
            if edition:
                raw = storm.variant(raw, ESP, plugins, edition, interiors)
            data[path] = raw
    slug = TITLE.replace(' - ', '-').replace(' ', '-')
    target = WORK / f'{slug}-{VERSION}.zip'
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as out:
        for path, raw in data.items():
            entry = ZipInfo(path, (2026, 12, 30, 0, 0, 0))
            entry.create_system = 0
            entry.external_attr = 32
            out.writestr(entry, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(target.name, target.stat().st_size, 'bytes')


if __name__ == '__main__':
    package()
