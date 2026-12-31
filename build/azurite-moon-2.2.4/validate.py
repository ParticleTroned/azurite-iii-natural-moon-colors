"""Verify the shipped rules, plugin masters and weather selection outside the installer UI."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import package as p
import weather as w

# SHA-256 over the ordered pairs of path and content digests from the 2.2.3 archives.
BASELINES = {
    False: 'ef2b61dc37df2e5ab0c55d3367237c799382ff8989ba2523e92a30a8291d4c84',
    True: 'bf342b2bcb4ce2b50a6dce98c7432a1b6a6cc2adf39c3e6945c534076dcd2191',
}
STORM_SIZES = {w.MAIN: 80_780, w.FUSION: 88_116}


def condition(node, *, plus=False):
    if node is None:
        return lambda files, flags: True
    if node.tag == 'fileDependency':
        key, val = node.attrib['file'], node.attrib['state']
        assert val in ('Active', 'Inactive', 'Missing')
        return lambda files, flags: files.get(key, 'Missing') == val
    if node.tag == 'flagDependency':
        key, val = node.attrib['flag'], node.attrib['value']
        return lambda files, flags: flags.get(key, '') == val
    assert node.tag in ('moduleDependencies', 'dependencies', 'visible') and len(node)
    if plus and all(child.tag == 'dependencies' for child in node):
        node = node[0]
    func = {'And': all, 'Or': any}[node.attrib.get('operator', 'And')]
    children = [condition(child, plus=plus) for child in node]
    return lambda files, flags: func(sub(files, flags) for sub in children)


def load_order(file):
    return {entry.lstrip('*'): 'Active' if entry.startswith('*') else 'Inactive'
            for entry in file.read_text(encoding='utf-8-sig').splitlines() if entry and entry[0] != '#'}


def check_storm_regression(root):
    previous = runpy.run_path(str(p.WORK.parent / 'azurite-moon-2.2.3' / 'package.py'))
    original, _ = previous['installer'](False, STORM_SIZES)
    # Model FOMOD Plus CompositeDependency::deserialize on the standard Sunsets selection.
    flags = dict(Sunsets='On', HideMoons='Off', Dragons='Off', StormWeather='Standard')
    files = {p.AZ:'Active',p.SUN:'Active',p.HELIOS:'Active',p.COMPAT:'Active'}

    def matches(config, plus):
        return [r.find('files/folder').get('source') for r in config.findall('conditionalFileInstalls/patterns/pattern')
                if condition(r.find('dependencies'),plus=plus)(files,flags)]

    assert matches(original, False) == ['AzuriteSunsets']
    assert matches(original, True) == ['AzuriteSunsets','AzuriteSunsetsTrueStorms']
    assert matches(root, True) == matches(root, False) == ['AzuriteSunsets']
    print('Reproduced 2.2.3 double match. Standard Sunsets now installs only AzuriteSunsets.')


def read_archive(full):
    suffix = '-Helios-Evaluation.zip' if full else '.zip'
    built = p.WORK/f'{p.SLUG}-{p.VERSION}{suffix}'
    with ZipFile(built) as zipfile:
        assert zipfile.testzip() is None
        assert ET.fromstring(zipfile.read('fomod/info.xml')).findtext('Version') == p.VERSION
        xml = zipfile.read('fomod/ModuleConfig.xml')
        raw_files = {n:zipfile.read(n) for n in zipfile.namelist() if n.endswith('.esp')}
        assert sorted(zipfile.namelist()) == sorted(list(raw_files)+['fomod/ModuleConfig.xml','fomod/info.xml','fomod/Credits.txt'])
    digest = sha256()
    for name in sorted(raw_files):
        digest.update(sha256(name.encode()).digest())
        digest.update(sha256(raw_files[name]).digest())
    assert digest.hexdigest() == BASELINES[full], f'{built.name} differs from the 2.2.3 ESPs'
    return xml, raw_files


def verify(full, profiles, inputs, installer_only):
    if installer_only:
        xml = ET.tostring(p.installer(full, STORM_SIZES)[0], encoding='utf-8')
        raw_files = {}
    else:
        xml, raw_files = read_archive(full)
        source = w.load_inputs(inputs, include_helios=full)
        shared = source[w.TRUE].weather.keys()
    assert b'Choose Cancel' not in xml and b'Missing True Storms master' not in xml
    root = ET.fromstring(xml)
    # With one direct predicate per group the two parser interpretations coincide for all inputs.
    assert all(any(c.tag in ('fileDependency','flagDependency') for c in g) for g in root.iter('dependencies'))
    if not full:
        assert b'Helios_' not in xml
        check_storm_regression(root)
    checks = {}
    esps = {}
    for rule in root.findall('conditionalFileInstalls/patterns/pattern'):
        folders = rule.findall('files/folder')
        assert len(folders) == 1 and folders[0].get('destination') == ''
        folder = folders[0].get('source')
        assert folder not in checks
        checks[folder] = condition(rule.find('dependencies'))
        if not installer_only:
            esps[folder] = w.read_plugin(raw_files[folder + '/' + p.ESP], p.ESP, payload=True)
            direct = {n.get('file') for n in rule.findall('dependencies/fileDependency') if n.get('state') == 'Active'}
            assert direct == set(esps[folder].masters) - set(p.GAME), (folder,direct,esps[folder].masters)
    assert len(checks) == (128 if full else 32)
    assert len(esps) == len(raw_files)
    for name, plugin in esps.items():
        if name.endswith(w.PRESERVE):
            plain = esps[name.removesuffix(w.PRESERVE)]
            assert plugin.masters == plain.masters
            assert plugin.weather == {k:v for k,v in plain.weather.items() if k not in shared}
            assert plugin.weather == esps[name.removesuffix(w.PRESERVE)+w.MAIN].weather
        level = 162 if 'Sunsets' in name else 216
        assert w.moon(plugin.weather['skyrim.esm',0x81a])[12:15] == bytes([level]*3)
    allowed = condition(root.find('moduleDependencies'))
    pages = root.findall('installSteps/installStep')
    assert len(pages) == 1 and pages[0].find('visible') is None
    assert root.find('installSteps').attrib.get('order') == 'Explicit'
    assert not root.findall('.//installStep//files') and root.find('requiredInstallFiles') is None
    options = {}
    for group in pages[0].findall('optionalFileGroups/group'):
        assert group.get('type') == 'SelectExactlyOne'
        assert group.find('plugins').get('order') == 'Explicit'
        key = None
        values = {}
        for choice in group.findall('plugins/plugin'):
            assert choice.findtext('description').strip()
            flag, = choice.findall('conditionFlags/flag')
            if key is None:
                key = flag.get('name')
            assert flag.get('name') == key and flag.text and flag.text not in values
            desc = choice.find('typeDescriptor')
            direct = desc.find('type')
            if direct is not None:
                values[flag.text] = (direct.get('name'), [])
                continue
            dynamic = desc.find('dependencyType')
            cases = [(condition(rule.find('dependencies')), rule.find('type').get('name'))
                     for rule in dynamic.findall('patterns/pattern')]
            values[flag.text] = (dynamic.find('defaultType').get('name'), cases)
        assert key and key not in options and len(values) >= 2
        options[key] = values
    switches = {'Sunsets':p.SUN, 'HideMoons':w.HIDE, 'Dragons':p.DRAGONS}
    all_options = {key:{'On','Off'} for key in switches}
    all_options['StormWeather'] = {'Standard', 'PreserveStorms', 'TrueStorms', 'Fusion'}
    if full:
        all_options['HeliosVersion'] = {'Exterior','101','201'}
    assert {k:set(v) for k,v in options.items()} == all_options
    assert not root.findall('.//dependencyType//flagDependency')
    assert set(f.get('flag') for f in root.findall('.//flagDependency')) == options.keys()
    for test in root.findall('.//flagDependency'):
        assert test.get('value') in all_options[test.get('flag')] | {''}
    for state in ('Missing','Inactive'):
        missing = {n.get('file'):'Active' for n in root.findall('.//fileDependency')}
        missing[p.AZ] = state
        assert not allowed(missing, {})
        assert not any(test(missing,{}) for test in checks.values())

    reached = set()
    states = tested = 0

    def check(files, label=None, stale_all=False):
        nonlocal states, tested
        states += 1
        active = {name for name, state in files.items() if state == 'Active'}
        assert allowed(files, {}) and p.AZ in active
        pair = {w.TRUE, w.MERGE} <= active and not active.intersection(p.FOREIGN_STORMS)
        preserve = bool(active.intersection((w.TRUE,w.MERGE,*p.FOREIGN_STORMS))) and not pair
        version = (full and p.HELIOS in active and p.COMPAT in active and not active.intersection(p.OVERLAP)
                   and (w.INTERIOR not in active or pair))
        defaults = {k:'On' if n in active else 'Off' for k,n in switches.items()}
        defaults['StormWeather'] = 'TrueStorms' if pair else ('PreserveStorms' if preserve else 'Standard')
        enabled = {k:{'On','Off'} if n in active or k == 'Dragons' else {'Off'} for k,n in switches.items()}
        enabled['StormWeather'] = ({'TrueStorms','Fusion'} if pair else {'PreserveStorms'} if w.TRUE in active
                                   else {'PreserveStorms','Standard'})
        if full:
            defaults['HeliosVersion'] = 'Exterior'
            enabled['HeliosVersion'] = {'Exterior','101','201'} if version else {'Exterior'}
        for key, values in options.items():
            status = {}
            for value, (base, cases) in values.items():
                matched = [result for test,result in cases if test(files,{})]
                assert len(matched) <= 1, (files,key,value,matched)
                status[value] = matched[0] if matched else base
            assert set(status.values()) <= {'Recommended','Optional','NotUsable'}
            assert [v for v,t in status.items() if t == 'Recommended'] == [defaults[key]], (files,key,status)
            assert {v for v,t in status.items() if t != 'NotUsable'} == enabled[key], (files,key,status)

        choices = all_options if stale_all else enabled
        missing_flags = ('',)*len(choices)
        attempts = set(product(*choices.values())) | {missing_flags}
        for stale in (('On','On','On','Fusion','201'), ('Off','Off','Off','Standard','101'),
                      ('On','On','','TrueStorms',''), ('','','','PreserveStorms','201')):
            attempts.add(stale[:len(choices)])
        for values in attempts:
            flags = {k:v for k,v in zip(choices,values) if v}
            matches = [k for k,test in checks.items() if test(files,flags)]
            hel = flags.get('HeliosVersion', 'Exterior') if version else 'Exterior'
            use_hel = hel != 'Exterior'
            edition = flags.get('StormWeather', defaults['StormWeather'])
            if pair:
                variant = 'Fusion' if edition == 'Fusion' else 'TrueStorms'
            elif w.TRUE in active or edition != 'Standard':
                variant = 'PreserveStorms'
            else:
                variant = ''
            use_sun = p.SUN in active and flags.get('Sunsets','On') == 'On'
            use_hide = w.HIDE in active and flags.get('HideMoons','On') == 'On'
            skip_helgen = flags.get('Dragons',defaults['Dragons']) == 'On'
            interior = use_hel and w.INTERIOR in active
            expected = ('Azurite' + ('Sunsets' if use_sun else '') + ('Hide' if use_hide else '') +
                        ('Helios'+hel if use_hel else '') + ('DCW' if skip_helgen else '') + variant +
                        ('HS' if interior else ''))
            assert matches == [expected], (files,flags,expected,matches)
            if flags == defaults and label:
                print(label, defaults, '->', expected)
            if flags.keys() == enabled.keys() and all(v in enabled[k] for k,v in flags.items()):
                reached.add(expected)
            tested += 1
            if installer_only:
                continue
            plugin = esps[expected]
            assert set(plugin.masters) <= active.union(p.GAME), (expected,plugin.masters,files)
            assert (w.TRUE in plugin.masters) == pair == (w.MERGE in plugin.masters)
            assert (p.SUN in plugin.masters) == use_sun
            assert (w.HIDE in plugin.masters) == use_hide
            assert (p.HELIOS in plugin.masters) == use_hel == (p.COMPAT in plugin.masters)
            assert (w.INTERIOR in plugin.masters) == interior
            assert (('skyrim.esm',0xD9329) in plugin.weather) != skip_helgen
            if variant in ('TrueStorms','PreserveStorms'):
                assert not plugin.weather.keys() & shared
            if variant == 'Fusion':
                assert len(plugin.weather.keys() & shared) == 17
            if interior:
                assert not plugin.weather.keys() & source[w.INTERIOR].weather.keys()
    for profile in profiles:
        check(load_order(profile),profile.parent.name,True)
    for active, label in [([], 'Base'),([p.SUN,p.HELIOS,p.COMPAT,w.INTERIOR],'Helios add-on without True Storms'),
                          ([w.TRUE], 'True Storms alone'),([w.MERGE], 'Burjak alone'),([w.TRUE,w.MERGE], 'Both'),
                          ([w.MERGE,w.TRUE,p.FOREIGN_STORMS[0]],'Other active patch'),
                          ([p.SUN,w.HIDE,p.DRAGONS,p.HELIOS,p.COMPAT,w.TRUE,w.MERGE,w.INTERIOR],'All add-ons')]:
        check({k:'Active' for k in [p.AZ,*active]},label,True)
    keys = [p.SUN,w.HIDE,p.DRAGONS,w.TRUE,w.MERGE,p.HELIOS,p.COMPAT,w.INTERIOR,
            p.GENERIC_HELIOS_STORMS,p.FOREIGN_STORMS[0],p.OTHER_HELIOS[0],p.FOREIGN_INTERIORS[0]]
    for off in ('Missing','Inactive'):
        for bits in product((False,True),repeat=len(keys)):
            check({p.AZ:'Active',**{k:'Active' if b else off for k,b in zip(keys,bits)}})
    for key in (*p.FOREIGN_STORMS,*p.OVERLAP,'Azurite - Natural Moon Colors.esp','Azurite Weathers II.esp',
                'Unrecognized weather overhaul.esp','Helios_Lux.esp','Azurite III - HDR.esp',
                'Azurite Weathers III - Darker Nights.esp'):
        for state in ('Inactive','Active'):
            for combo in ([],[w.TRUE,w.MERGE]):
                check({p.AZ:'Active', p.HELIOS:'Active', p.COMPAT:'Active', **dict.fromkeys(combo,'Active'), key:state})
    for vals in product(('Active','Inactive','Missing'), repeat=5):
        check({p.AZ:'Active',**dict(zip(keys[:5],vals)),p.HELIOS:'Active',p.COMPAT:'Active'},stale_all=True)
    assert reached == checks.keys()
    print(p.title(full), states, 'profiles', tested, 'selections', len(reached), 'distinct targets')
    if not installer_only:
        print(len(esps), 'ESPs unchanged from 2.2.3.')
    return raw_files


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    if not __debug__:
        parser.error('Validation requires Python assertions. Remove -O or PYTHONOPTIMIZE.')
    parser.add_argument('--installer-only', action='store_true', help='Test installer rules without game files or ZIPs.')
    parser.add_argument('--inputs', type=Path, default=p.INPUTS, help='Weather plugin directory (default: inputs/).')
    parser.add_argument('--helios-evaluation', action='store_true', help='Also verify the private Helios test package.')
    parser.add_argument('profiles',type=Path,nargs='*')
    args = parser.parse_args()
    try:
        public = verify(False, args.profiles, args.inputs, args.installer_only)
        if args.helios_evaluation:
            extended = verify(True, args.profiles, args.inputs, args.installer_only)
            if not args.installer_only:
                assert public.items() <= extended.items()
                print('All public payloads identical in evaluation build.')
    except (OSError, ValueError) as error:
        parser.error(str(error))
