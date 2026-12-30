"""Build the storm variants from the verified Azurite-only overrides."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from struct import Struct, unpack_from, pack_into

TRUE = 'TrueStormsSE.esp'
MERGE = 'True Storm x Azurite III Patch.esp'
INTERIOR = 'Helios_Azurite III_True Storms.esp'
HIDE = 'Azurite Weathers III - Hide Those Moons.esp'
FUSION = 'Fusion'
MAIN = 'TrueStorms'
PRESERVE = 'PreserveStorms'
SOURCES = {
    HIDE: 'adea87e5d276d28783496c6e9ed31272afcbb47c80ef7d076045c65fa7e6507f',
    FUSION: 'e90a278c33b366979870bbca091d3763fc0e733d754fc87758ddafe1986c62c6',
    TRUE: '823f046b1c64ed6e9e47b4caca4b017abf05ec1238d7025f7c0e2db9e522407b',
    MERGE: 'b83dcab9b57fa5d26316e5641959e73a7fb72b515d3531713d88500539399282',
    INTERIOR: '5e47bae187e5a02045918b61be3e3598af04d9c0e13f407aae4de89462d35cdc',
}
RECORD = Struct('<4sIIIIHH')
FIELD = Struct('<4sH')
Key = tuple[str, int]


def verified_bytes(path: Path, size_limit: int, digest: str):
    with path.open('rb') as stream:
        raw = stream.read(size_limit + 1)
    if len(raw) > size_limit or sha256(raw).hexdigest() != digest:
        raise ValueError(f'Unverified input {path.name}')
    return raw


def fields(blob):
    cursor = 0
    while cursor < len(blob):
        if len(blob) - cursor < FIELD.size:
            raise ValueError('Truncated subrecord')
        kind, length = FIELD.unpack_from(blob, cursor)
        cursor += FIELD.size
        if kind == b'XXXX' or cursor + length > len(blob):
            raise ValueError(f'Unsupported subrecord {kind}')
        yield kind, blob[cursor:cursor + length]
        cursor += length


@dataclass
class Plugin:
    header: bytes
    masters: list[str]
    group: bytes
    weather: dict[Key, bytes]
    size: int


def validate_masters(masters, name):
    names = {m.casefold() for m in masters}
    if (not 0 < len(masters) <= 253 or len(names) != len(masters) or name.casefold() in names or
            any(not m.endswith(('.esm', '.esp', '.esl')) or any(x in m for x in '/\\:') for m in names)):
        raise ValueError(f'Invalid master list in {name}')


def read_plugin(raw, name, *, payload=False):
    if len(raw) < RECORD.size:
        raise ValueError(f'Truncated header in {name}')
    tag, size, flags, form, _, version, _ = RECORD.unpack_from(raw)
    end = RECORD.size + size
    if tag != b'TES4' or form or end > len(raw) or (payload and (flags != 512 or version != 44)):
        raise ValueError(f'Unexpected header in {name}')
    header = raw[:end]
    entries = list(fields(raw[RECORD.size:end]))
    tags = [t for t, _ in entries]
    if not tags or tags[0] != b'HEDR' or len(entries[0][1]) != 12 or tags.count(b'HEDR') != 1:
        raise ValueError(f'Invalid HEDR in {name}')
    masters = []
    for i, (tag, val) in enumerate(entries):
        if tag != b'MAST':
            continue
        if (len(val) < 2 or not val.endswith(b'\0') or b'\0' in val[:-1] or
                i + 1 >= len(tags) or tags[i + 1] != b'DATA' or len(entries[i + 1][1]) != 8):
            raise ValueError(f'Invalid master entry in {name}')
        masters.append(val[:-1].decode('cp1252'))
    validate_masters(masters, name)
    if payload and tags != [b'HEDR', b'CNAM', b'SNAM'] + [b'MAST', b'DATA'] * len(masters):
        raise ValueError(f'Unexpected payload metadata in {name}')
    refs = masters if payload else masters + [name]
    pos = end
    group = b''
    weather = {}
    while pos < len(raw):
        if len(raw) - pos < RECORD.size:
            raise ValueError(f'Truncated group in {name}')
        kind, length, label, typ = unpack_from('<4sI4sI', raw, pos)
        end = pos + length
        if kind != b'GRUP' or typ or length < RECORD.size or end > len(raw):
            raise ValueError(f'Unexpected group in {name}')
        if label != b'WTHR':
            if payload:
                raise ValueError(f'Unexpected payload group {label}')
            pos = end
            continue
        if group:
            raise ValueError('Duplicate WTHR group')
        group = raw[pos:pos + RECORD.size]
        pos += RECORD.size
        while pos < end:
            if end - pos < RECORD.size:
                raise ValueError(f'Truncated record in {name}')
            tag, size, flags, form, *_ = RECORD.unpack_from(raw, pos)
            stop = pos + RECORD.size + size
            if tag != b'WTHR' or flags or not form or stop > end or form >> 24 >= len(refs):
                raise ValueError(f'Invalid weather record {form:08X}')
            key = (refs[form >> 24].casefold(), form & 0xFFFFFF)
            if key in weather:
                raise ValueError(f'Duplicate weather {key}')
            weather[key] = raw[pos:stop]
            pos = stop
    if not weather:
        raise ValueError(f'No weather records in {name}')
    if payload and unpack_from('<I', entries[0][1], 4)[0] != len(weather) + 1:
        raise ValueError('Incorrect weather record count')
    return Plugin(header, masters, group, weather, len(raw))


def moon(record):
    values = [val for tag, val in fields(record[RECORD.size:]) if tag == b'NAM0']
    if len(values) != 1 or len(values[0]) != 272:
        raise ValueError('Unrecognized weather color layout')
    return values[0][256:]


def load_inputs(inputs: Path, *, include_helios: bool):
    plugins = {}
    for key, digest in SOURCES.items():
        if key == INTERIOR and not include_helios:
            continue
        path = inputs / FUSION / MERGE if key == FUSION else inputs / key
        raw = verified_bytes(path, 2_000_000, digest)
        plugins[key] = read_plugin(raw, path.name)
    main, merge, fusion = (plugins[n] for n in (TRUE, MERGE, FUSION))
    shared = {k for k in main.weather if k[0] == 'skyrim.esm'}
    if len(shared) != 18 or shared != merge.weather.keys() or shared != fusion.weather.keys():
        raise ValueError('Unexpected Burjak coverage')
    if any(moon(merge.weather[k]) != moon(main.weather[k]) for k in shared):
        raise ValueError('Review the True Storms and Burjak colors')
    if include_helios:
        interior = plugins[INTERIOR]
        if len(interior.weather) != 30 or MERGE not in interior.masters:
            raise ValueError('Unexpected Helios True Storms coverage')
    if len(main.weather) != 30 or len(fusion.weather.keys() & plugins[HIDE].weather.keys()) != 10:
        raise ValueError('Unexpected storm or Hide Those Moons coverage')
    return plugins


def neutral(color):
    r, g, b = color[:3]
    gray = (2125*r + 7154*g + 721*b + 5000) // 10000
    return bytes([gray]*3) + color[3:]


# Reject unknown Fusion subrecords so new FormIDs cannot slip through without remapping.
REFERENCE_COUNTS = {b'MNAM': 1, b'NNAM': 1, b'SNAM': 1, b'TNAM': 1, b'GNAM': 1, b'HNAM': 4, b'IMSP': 4}
NON_REFERENCES = {b'DALC', b'DATA', b'EDID', b'FNAM', b'JNAM', b'LNAM', b'MODL', b'MODT',
                  b'NAM1', b'PNAM', b'QNAM', b'RNAM'} | {bytes([i]) + b'0TX' for i in range(48, 80)}


def fusion_weather(plugins, masters):
    # Fusion adopts Azurite colors. Only its night slot differs from neutral.
    fusion = plugins[FUSION]
    indices = [masters.index(master) for master in fusion.masters]
    hide = plugins[HIDE].weather if HIDE in masters else {}

    def remap(buf, offset):
        value, = unpack_from('<I', buf, offset)
        if value:
            if value >> 24 >= len(indices):
                raise ValueError('Unexpected local or unresolved Fusion reference')
            pack_into('<I', buf, offset, (indices[value >> 24] << 24) | (value & 0xFFFFFF))

    for key, raw in fusion.weather.items():
        source = moon(raw)
        if any(any(source[pos:pos + 3]) for pos in (0, 4, 8)):
            raise ValueError(f'Unexpected daytime Fusion color in {key}')
        target = neutral(moon(hide.get(key, raw))[-4:])[:3]
        if target == source[12:15]:
            continue
        # Only the references and the three night Moon Glare bytes may change.
        record = bytearray(raw)
        remap(record, 12)
        pos = RECORD.size
        for tag, val in fields(raw[RECORD.size:]):
            pos += FIELD.size
            if tag == b'NAM0':
                record[pos + 268:pos + 271] = target
            elif tag in REFERENCE_COUNTS:
                count = REFERENCE_COUNTS[tag]
                if len(val) != (8 if tag == b'SNAM' else 4*count):
                    raise ValueError(f'Unknown reference layout {tag}')
                for i in range(count):
                    remap(record, pos + i*4)
            elif tag not in NON_REFERENCES:
                raise ValueError(f'Unsupported Fusion weather field {tag}')
            pos += len(val)
        yield key, bytes(record)


def variant(src, name, plugins, edition, interiors, fusion_cache):
    # Appending masters preserves every existing record and reference index.
    if interiors and INTERIOR not in plugins:
        raise ValueError('Missing Helios storm input')
    if edition == PRESERVE and interiors:
        raise ValueError('Helios storm integration needs both exterior plugins')
    extra = [] if edition == PRESERVE else [TRUE, MERGE]
    if interiors:
        extra.append(INTERIOR)
    masters = src.masters + extra
    validate_masters(masters, name)

    # The main patch and Helios storm add-on already carry the intended colors.
    excluded = set(plugins[TRUE].weather)
    if interiors:
        excluded.update(plugins[INTERIOR].weather)
    records = {k:r for k, r in src.weather.items() if k not in excluded}
    exterior_count = 12 if HIDE in masters else 17
    if (len(src.weather.keys() & plugins[TRUE].weather.keys()) != exterior_count or
            (interiors and len(src.weather.keys() & plugins[INTERIOR].weather.keys()) != 18)):
        raise ValueError('Unexpected storm overlap in the selected variant')
    if edition == FUSION:
        # Appended storm masters cannot change the remap for a given Azurite master list.
        layout = tuple(src.masters)
        if layout not in fusion_cache:
            fusion_cache[layout] = dict(fusion_weather(plugins, masters))
        additions = fusion_cache[layout]
        if len(additions) != 17 or additions.keys() & records.keys():
            raise ValueError('Unexpected Fusion record set')
        records.update(additions)
    elif edition not in (MAIN, PRESERVE):
        raise ValueError('Unknown True Storms edition')

    header = bytearray(src.header[:RECORD.size])
    for tag, val in fields(src.header[RECORD.size:]):
        if tag == b'HEDR':
            val = bytearray(val)
            pack_into('<I', val, 4, len(records) + 1)
        elif tag == b'SNAM':
            if edition == PRESERVE:
                val = (b'Natural Moon Colors for Azurite III. Leaves all weather records shared '
                       b'with True Storms untouched. No storm plugins required.\0')
            else:
                label = 'Burjak Fusion' if edition == FUSION else 'Burjak Main'
                label += ' with Helios True Storms' if interiors else ''
                val = f'Natural Moon Colors for Azurite III and True Storms ({label}). Preserves inherited colors and approximate brightness.'.encode('ascii') + b'\0'
        header += FIELD.pack(tag, len(val)) + val
    for master in extra:
        value = master.encode('ascii') + b'\0'
        header += FIELD.pack(b'MAST', len(value)) + value + FIELD.pack(b'DATA', 8) + bytes(8)
    pack_into('<I', header, 4, len(header) - RECORD.size)
    group = bytearray(src.group)
    body = b''.join(sorted(records.values(), key=lambda rec: unpack_from('<I', rec, 12)[0]))
    pack_into('<I', group, 4, RECORD.size + len(body))
    return bytes(header + group + body)
