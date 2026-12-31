"""Rebuild the 2.2.4 base ESPs from unmodified local weather plugins."""
from struct import pack, pack_into, unpack_from

import weather as w

GAME = ('Skyrim.esm', 'Update.esm', 'Dawnguard.esm', 'Dragonborn.esm')
AZ = 'Azurite Weathers III.esp'
SUN = 'Azurite Sunsets.esp'
HELIOS = 'Helios.esp'
COMPAT = 'Helios_Azurite III.esp'
HELGEN = ('skyrim.esm', 0xD9329)
EXTERIORS = {
    AZ: '0bd1525b7c80921ba8a903c30c66022256df63489965ed766fa71708e0712ea6',
    SUN: '643a4a51b09a7af01614e8faf5c887c55f6ea90246b3c95b5686026583f3340f',
}
INTERIORS = {
    '101': '0186bf8d6a74ea60c44e398ecaf6e28730392f4aabc3614dc9a15a857be99f65',
    '201': 'c28be86288267b70a76aeb39dc1b60b4e03827647f5d003185b4c1d29dfed3de',
}

# These original colors pass through Azurite. Slots are sunrise, day, sunset and night.
INHERITED = {
    'SkyrimCloudy': (1,),
    'SkyrimCloudy_A': (1,),
    'DLC1FalmerValley_bf': (0, 1, 2),
    'DLC1FalmerValley_bfDark': (0, 1, 2),
    'DLC2ApocryphaWeather': (2, 3),
}


def load_sources(root, hide, include_helios):
    def load(path, digest):
        return w.read_plugin(w.verified_bytes(path, 2_000_000, digest), path.name)

    sources = {name: load(root / name, digest) for name, digest in EXTERIORS.items()}
    sources[w.HIDE] = hide
    if include_helios:
        for version, digest in INTERIORS.items():
            sources[version] = load(root / ('Helios' + version) / COMPAT, digest)
    return sources


def glare(raw, owner):
    colors = w.moon(raw)
    editor = next(value for tag, value in w.fields(raw[w.RECORD.size:]) if tag == b'EDID')
    name = editor.rstrip(b'\0').decode('ascii').removeprefix('Helios_')
    inherited = INHERITED.get(name, ())
    if owner == w.HIDE and name == 'DLC2ApocryphaWeather':
        inherited = (2,)  # Hide Those Moons supplies its own night color.
    result = bytearray(colors)
    for slot in range(4):
        if slot not in inherited:
            offset = 4 * slot
            result[offset:offset+4] = w.neutral(colors[offset:offset+4])
    return bytes(result) if result != colors else None


def override(raw, slots, indices):
    """Retain the winning weather and translate its references into the new master order."""
    record = bytearray(raw)

    def remap(offset):
        value, = unpack_from('<I', record, offset)
        if value:
            index, local = value >> 24, value & 0xFFFFFF
            if index >= len(indices):
                raise ValueError(f'Unresolved weather reference {value:08X}')
            pack_into('<I', record, offset, (indices[index] << 24) | local)

    remap(12)
    pos = w.RECORD.size
    for tag, value in w.fields(raw[pos:]):
        pos += w.FIELD.size
        if tag == b'NAM0':
            record[pos+256:pos+272] = slots
        elif tag in w.REFERENCE_COUNTS:
            count = w.REFERENCE_COUNTS[tag]
            if len(value) != (8 if tag == b'SNAM' else 4*count):
                raise ValueError(f'Unexpected reference layout for {tag}')
            for i in range(count):
                remap(pos + 4*i)
        elif tag not in w.NON_REFERENCES and tag != b'ONAM':
            raise ValueError(f'Unexpected weather field {tag}')
        pos += len(value)
    return bytes(record)


def field(tag, data):
    return w.FIELD.pack(tag, len(data)) + data


def build(spec, sources):
    masters = [*GAME]
    if spec.helios:
        masters.append(HELIOS)
    masters.append(AZ)
    description = 'Neutralizes Moon Glare colors changed by Azurite Weathers III'
    if spec.hide:
        masters.append(w.HIDE)
        description += ', Hide Those Moons'
    if spec.helios:
        masters.append(COMPAT)
        description += ', Helios Azurite'
    if spec.sunsets:
        masters.append(SUN)
        description += ' and Azurite Sunsets'
    description += '. Preserves inherited colors and approximate luma.'

    records = {}
    for owner in masters:
        if owner in GAME or owner == HELIOS:
            continue
        plugin = sources[spec.mode if owner == COMPAT else owner]
        indices = [masters.index(name) for name in plugin.masters + [owner]]
        for key, raw in plugin.weather.items():
            # A hidden moon must suppress any earlier override for the same weather.
            slots = glare(raw, owner)
            if slots is None or (spec.dragons and key == HELGEN):
                records.pop(key, None)
            else:
                records[key] = override(raw, slots, indices)

    header = field(b'HEDR', pack('<fII', 1.7, len(records)+1, 0x800))
    header += field(b'CNAM', b'\0') + field(b'SNAM', description.encode('ascii') + b'\0')
    for master in masters:
        header += field(b'MAST', master.encode('ascii') + b'\0') + field(b'DATA', bytes(8))
    body = b''.join(sorted(records.values(), key=lambda rec: unpack_from('<I', rec, 12)[0]))
    return (w.RECORD.pack(b'TES4', len(header), 512, 0, 0, 44, 0) + header +
            pack('<4sI4sIII', b'GRUP', 24+len(body), b'WTHR', 0, 0, 0) + body)
