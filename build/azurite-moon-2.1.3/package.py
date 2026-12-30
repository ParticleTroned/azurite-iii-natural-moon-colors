"""Repackage the verified 2.1.2 weather variants using FOMOD 5.0."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

WORK = Path(__file__).resolve().parent
REPO = WORK.parents[1]
WRITE_XML = runpy.run_path(str(REPO / 'tools' / 'build-fomod-package.py'))['write_installer_xml']
PREVIOUS = REPO / 'artifacts' / 'releases' / 'Azurite-III-Natural-Moon-Colors-2.1.2.zip'
PREVIOUS_SHA = 'f387a21940a4137f4f20699b2125c596284eed37684b8b0e7893b6efccc03c66'
VERSION = '2.1.3'
TITLE = 'Azurite III - Natural Moon Colors'
ESP = TITLE + '.esp'
AZ = 'Azurite Weathers III.esp'
AZ2 = 'Azurite Weathers II.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
OPTIONALS = ('Azurite Sunsets.esp', 'Azurite Weathers III - Hide Those Moons.esp',
             'Dragons Change Weather 2.esp')
STORMS = (
    'TrueStormsSE.esp', 'True Storm x Azurite III Patch.esp',
    'Helios_Azurite III_True Storms.esp', 'Helios_True Storms.esp',
    'Helios_Vanilla CS_True Storms.esp', 'Helios_Vanilla CS Bottle Tweaks_True Storms.esp',
    'Helios_Astralite_True Storms.esp', 'Helios_Cathedral_True Storms.esp',
    'Helios_ELFX - Weathers_True Storms.esp', 'Vanilla CS - True Storms Patch.esp',
    'Vanilla CS Bottle Tweaks - True Storms Patch.esp', 'True Storms x Cathedral - Weathers patch.esp',
    'True Storms X Astralite Patch.esp',
)
# Weather patches sharing at least one Helios form with the Azurite III patch.
OVERLAP = tuple('Helios_' + name + '.esp' for name in (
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


def choice(choices, title, text, kind, value=None):
    item = sub(choices, 'plugin', name=title)
    sub(item, 'description', text)
    if value:
        sub(sub(item, 'conditionFlags'), 'flag', value, name=VERSION_FLAG)
    sub(sub(item, 'typeDescriptor'), 'type', name=kind)


def requirements(node):
    state(node, AZ)
    state(node, AZ2, False)
    valid = sub(node, 'dependencies', operator='Or')
    state(valid, COMPAT, False)
    state(valid, HELIOS)


def pages(config):
    steps = sub(config, 'installSteps', order='Explicit')
    notice = sub(steps, 'installStep', name='True Storms detected')
    any_active(notice, STORMS, 'visible')
    choice(group(notice, 'Installation blocked pending permission. Choose Cancel.', 'SelectAny'),
           'No files will be installed.',
           "True Storms or a related plugin is active. We need permission to adapt Burjak's "
           "True Storms x Azurite III Patch before we can support this combination.\n\n"
           "Choose Cancel. Disable any earlier copy of Natural Moon Colors on this profile.",
           'NotUsable')

    for conflict in (True, False):
        name = 'Multiple Helios weather patches detected' if conflict else 'Helios version'
        step = sub(steps, 'installStep', name=name)
        visible = sub(step, 'visible', operator='And')
        state(visible, COMPAT)
        state(visible, HELIOS)
        none_active(visible, STORMS)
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


def match(node, switches, mode):
    # Reject unrelated variants before scanning the exclusion lists.
    if mode != EXTERIOR:
        sub(node, 'flagDependency', flag=VERSION_FLAG, value=mode)
        state(node, COMPAT)
        state(node, HELIOS)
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
    # Check every file rule even if the manager restores a selection from another profile.
    none_active(node, STORMS)


def installer():
    config = ET.Element('config', {'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                   'xsi:noNamespaceSchemaLocation': 'http://qconsulting.ca/fo3/ModConfig5.0.xsd'})
    sub(config, 'moduleName', TITLE)
    gate = sub(config, 'moduleDependencies', operator='Or')
    any_active(gate, STORMS)
    requirements(sub(gate, 'dependencies', operator='And'))
    pages(config)
    patterns = sub(sub(config, 'conditionalFileInstalls'), 'patterns')
    payloads = []
    for switches in product((False, True), repeat=len(OPTIONALS)):
        sun, hide, dragons = switches
        for mode in VERSIONS:
            folder = 'Azurite' + ('Sunsets' if sun else '') + ('Hide' if hide else '')
            if mode != EXTERIOR:
                folder += 'Helios' + mode
            if dragons:
                folder += 'DCW'
            rule = sub(patterns, 'pattern')
            match(sub(rule, 'dependencies', operator='And'), switches, mode)
            sub(sub(rule, 'files'), 'folder', source=folder, destination='', priority='0')
            payloads.append(folder + '/' + ESP)
    return config, payloads


def metadata():
    info = ET.Element('fomod')
    sub(info, 'Name', TITLE)
    sub(info, 'Version', VERSION, MachineVersion=VERSION)
    sub(info, 'Description',
        'Neutralizes Moon Glare tints introduced by Azurite Weathers III while retaining '
        'weather-specific brightness. Detects Sunsets, Hide Those Moons and Dragons Change Weather 2. '
        'Choose your Helios version when its Azurite III patch is active. True Storms is unsupported '
        'pending permission. Load the single ESL-flagged ESP after your weather plugins. '
        'Reinstall when changing weather mods. Skyrim VR requires ESL support.')
    return info


def xml_bytes(name, node):
    path = WORK / name
    ET.indent(node, space='  ')
    WRITE_XML(ET.ElementTree(node), path)
    return path.read_bytes() + b'\n'


def package():
    if sha256(PREVIOUS.read_bytes()).hexdigest() != PREVIOUS_SHA:
        raise ValueError('Unverified input release')
    config, payloads = installer()
    with ZipFile(PREVIOUS) as old:
        data = {'fomod/info.xml': xml_bytes('info.xml', metadata()),
                'fomod/ModuleConfig.xml': xml_bytes('ModuleConfig.xml', config),
                'fomod/Credits.txt': old.read('fomod/Credits.txt')}
        sources = {path.rsplit('/', 1)[0] + '/' + ESP: path
                   for path in old.namelist() if path.endswith('.esp') and path.count('/') == 1}
        if len(sources) != 24 or len(old.namelist()) != len(data) + 24 or set(payloads) != sources.keys():
            raise ValueError('Weather variant inventory mismatch')
        data.update((path, old.read(sources[path])) for path in payloads)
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
