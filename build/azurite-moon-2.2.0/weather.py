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


def fields(blob):
    cursor = 0
    while cursor < len(blob):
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


def read_plugin(raw, name, *, payload=False):
    tag, size, flags, *_ = RECORD.unpack_from(raw)
    end = RECORD.size + size
    if tag != b'TES4' or end > len(raw) or (payload and flags != 512):
        raise ValueError(f'Unexpected header in {name}')
    header = raw[:end]
    masters = [val[:-1].decode('cp1252') for tag, val in fields(raw[RECORD.size:end])
               if tag == b'MAST' and val.endswith(b'\0')]
    if len(set(masters)) != len(masters) or name in masters:
        raise ValueError(f'Invalid masters in {name}')
    refs = masters if payload else masters + [name]
    pos = end
    group = b''
    weather = {}
    while pos < len(raw):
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
            tag, size, flags, form, *_ = RECORD.unpack_from(raw, pos)
            stop = pos + RECORD.size + size
            if tag != b'WTHR' or flags or stop > end or form >> 24 >= len(refs):
                raise ValueError(f'Invalid weather record {form:08X}')
            key = (refs[form >> 24].casefold(), form & 0xFFFFFF)
            if key in weather:
                raise ValueError(f'Duplicate weather {key}')
            weather[key] = raw[pos:stop]
            pos = stop
    if not weather:
        raise ValueError(f'No weather records in {name}')
    if payload and (header[24:30] != FIELD.pack(b'HEDR', 12) or
                    unpack_from('<I', header, RECORD.size + FIELD.size + 4)[0] != len(weather) + 1):
        raise ValueError('Incorrect weather record count')
    return Plugin(header, masters, group, weather)


def moon(record):
    value = dict(fields(record[RECORD.size:]))[b'NAM0']
    if len(value) != 272:
        raise ValueError('Unrecognized weather color layout')
    return value[256:]


def load_inputs(inputs: Path):
    plugins = {}
    for key, digest in SOURCES.items():
        path = inputs / FUSION / MERGE if key == FUSION else inputs / key
        if path.stat().st_size > 2_000_000:
            raise ValueError(f'Oversized weather input {key}')
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f'Verify the weather records for this revision of {key}')
        plugins[key] = read_plugin(raw, path.name)
    main, merge, interior, fusion = (plugins[n] for n in (TRUE, MERGE, INTERIOR, FUSION))
    shared = {k for k in main.weather if k[0] == 'skyrim.esm'}
    if len(shared) != 18 or shared != merge.weather.keys() or shared != fusion.weather.keys():
        raise ValueError('Unexpected Burjak coverage')
    if any(moon(merge.weather[k]) != moon(main.weather[k]) for k in shared):
        raise ValueError('Review the True Storms and Burjak colors')
    if len(interior.weather) != 30 or MERGE not in interior.masters:
        raise ValueError('Unexpected Helios True Storms coverage')
    return plugins


def neutral(color):
    r, g, b = color[:3]
    gray = (2125*r + 7154*g + 721*b + 5000) // 10000
    return bytes([gray]*3) + color[3:]


def fusion_weather(plugins, masters):
    # Fusion adopts Azurite colors. Only its night slot differs from neutral.
    fusion = plugins[FUSION]
    indices = [masters.index(master) for master in fusion.masters]
    hide = plugins[HIDE].weather if HIDE in masters else {}

    def remap(buf, offset):
        value, = unpack_from('<I', buf, offset)
        if value:
            pack_into('<I', buf, offset, (indices[value >> 24] << 24) | (value & 0xFFFFFF))

    for key, raw in fusion.weather.items():
        source = moon(raw)
        if not any(source):
            continue
        target = neutral(moon(hide.get(key, raw))[-4:])
        if any(source[:12]) or target[3:] != source[-1:]:
            raise ValueError(f'Unexpected Fusion color data in {key}')
        # Only the references and the three night Moon Glare bytes may change.
        record = bytearray(raw)
        remap(record, 12)
        pos = RECORD.size
        for tag, val in fields(raw[RECORD.size:]):
            pos += FIELD.size
            if tag == b'NAM0':
                record[pos + 268:pos + 271] = target[:3]
            elif tag in (b'MNAM', b'NNAM', b'SNAM', b'TNAM', b'HNAM', b'IMSP'):
                count = 4 if tag in (b'HNAM', b'IMSP') else 1
                if len(val) != (8 if tag == b'SNAM' else 4*count):
                    raise ValueError(f'Unknown reference layout {tag}')
                for i in range(count):
                    remap(record, pos + i*4)
            pos += len(val)
        yield key, bytes(record)


def variant(original, name, plugins, edition, interiors):
    src = read_plugin(original, name, payload=True)
    # Appending masters preserves every existing record and reference index.
    extra = [TRUE, MERGE] + ([INTERIOR] if interiors else [])
    masters = src.masters + extra
    if len(set(masters)) != len(masters) or len(masters) > 253:
        raise ValueError('Invalid storm master list')

    # The main patch and Helios storm add-on already carry the intended colors.
    excluded = set(plugins[TRUE].weather)
    if interiors:
        excluded.update(plugins[INTERIOR].weather)
    records = {k:r for k, r in src.weather.items() if k not in excluded}
    if not 0 < len(records) < len(src.weather):
        raise ValueError('Expected a partial overlap with the weather patch')
    if edition == FUSION:
        records.update(fusion_weather(plugins, masters))
    elif edition != MAIN:
        raise ValueError('Unknown True Storms edition')

    header = bytearray(src.header[:RECORD.size])
    for tag, val in fields(src.header[RECORD.size:]):
        if tag == b'SNAM':
            label = 'Burjak Fusion' if edition == FUSION else 'Burjak Main'
            label += ' with Helios True Storms' if interiors else ''
            val = f'Natural Moon Colors for Azurite III and True Storms ({label}). Preserves inherited colors and approximate brightness.'.encode('ascii') + b'\0'
        header += FIELD.pack(tag, len(val)) + val
    for master in extra:
        value = master.encode('ascii') + b'\0'
        header += FIELD.pack(b'MAST', len(value)) + value + FIELD.pack(b'DATA', 8) + bytes(8)
    pack_into('<I', header, 4, len(header) - RECORD.size)
    pack_into('<I', header, RECORD.size + FIELD.size + 4, len(records) + 1)
    group = bytearray(src.group)
    body = b''.join(sorted(records.values(), key=lambda rec: unpack_from('<I', rec, 12)[0]))
    pack_into('<I', group, 4, RECORD.size + len(body))
    return bytes(header + group + body)
