"""
:mod:`popo.checks.apple_resources` module.

Inspect selected RGB PNG icons, editable SVG layers, and packaged app metadata.
"""

import binascii
import json
import plistlib
import re
import struct
import zlib
from fractions import Fraction
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from jsonschema import Draft202012Validator

from ..config.apple_contracts import SLOT, AppleContractConfig
from ._apple_inputs import (
    ContractViolation,
    checked,
    confined,
    json_input,
    read_bytes,
    xml_input,
)

# SECTION: PROTECTED FUNCTIONS


def _app(
    config: AppleContractConfig,
    app: Path,
    variant: str | None,
) -> None:
    """
    Compare packaged metadata and exactly one privacy manifest to policy.

    Parameters
    ----------
    config : AppleContractConfig
        Source boundary and explicit consumer expectations.
    app : pathlib.Path
        Explicit app artifact directory, independently confined from sources.
    variant : str or None
        Required configured variant, or None to accept any configured variant.

    Raises
    ------
    OSError, ValueError, KeyError, TypeError, plistlib.InvalidFileException
        App inputs or packaged values violate the selected contract.
    """
    rules = config.rules['app']
    root = app.resolve()
    checked(root.is_dir(), 'app artifact is not a directory')
    names = [
        name
        for name in ('Info.plist', 'Contents/Info.plist')
        if (root / name).exists() or (root / name).is_symlink()
    ]
    checked(len(names) == 1, 'app Info.plist is missing or ambiguous')
    info = plistlib.loads(read_bytes(root, names[0]))
    checked(isinstance(info, dict), 'app metadata is not a mapping')
    checked(_matches(info, rules['expected']), 'packaged app metadata differs')
    if 'minimum-os' in rules:
        minimum = rules['minimum-os']
        values = [info[key] for key in minimum['keys'] if key in info]
        checked(
            bool(values) and all(value == minimum['expected'] for value in values),
            'packaged deployment minimum differs',
        )
    variants = rules.get('variants', {})
    checked(variant is None or variant in variants, 'unknown requested app variant')
    if variants:
        candidates = (
            [variants[variant]] if variant is not None else list(variants.values())
        )
        checked(
            any(_matches(info, expected) for expected in candidates),
            'packaged app variant differs',
        )
    names = [
        name
        for name in (
            'PrivacyInfo.xcprivacy',
            'Contents/Resources/PrivacyInfo.xcprivacy',
        )
        if (root / name).exists() or (root / name).is_symlink()
    ]
    checked(len(names) == 1, 'packaged privacy manifest is missing or ambiguous')
    source = plistlib.loads(read_bytes(config.root, rules['privacy-manifest']))
    actual = plistlib.loads(read_bytes(root, names[0]))
    checked(
        isinstance(source, dict)
        and isinstance(actual, dict)
        and plistlib.dumps(actual, fmt=plistlib.FMT_BINARY)
        == plistlib.dumps(source, fmt=plistlib.FMT_BINARY),
        'packaged privacy manifest differs from source',
    )


def _icon_set(
    root: Path,
    rule: dict[str, Any],
) -> None:
    """
    Validate consumer-selected catalog slots, references, and PNG dimensions.

    Parameters
    ----------
    root : pathlib.Path
        Consumer boundary.
    rule : dict[str, Any]
        Explicit catalog path and exact required appearance/size slots.

    Raises
    ------
    OSError, ValueError, KeyError, TypeError, zlib.error
        Catalog, image data, references, or exact slots violate the contract.
    """
    folder = confined(root, rule['path'], directory=True)
    document = json_input(root, rule['path'] + '/Contents.json')
    checked(
        isinstance(document['images'], list) and bool(document['images']),
        'catalog has no image entries',
    )
    actual, referenced = set(), set()
    for entry in document['images']:
        slot = {key: value for key, value in entry.items() if key != 'filename'}
        checked(Draft202012Validator(SLOT).is_valid(slot), 'invalid icon slot')
        identity = _slot(slot)
        checked(identity not in actual, 'duplicate icon slot')
        actual.add(identity)
        name = entry['filename']
        checked(isinstance(name, str) and '/' not in name, 'invalid icon filename')
        scale = int(slot.get('scale', '1x')[:-1])
        dimensions = tuple(Fraction(value) * scale for value in slot['size'].split('x'))
        checked(
            all(value > 0 and value.denominator == 1 for value in dimensions),
            'icon size and scale must produce whole pixels',
        )
        checked(
            png_size(root, rule['path'] + '/' + name)
            == tuple(int(value) for value in dimensions),
            'icon pixel dimensions differ',
        )
        referenced.add(name)
    expected = {_slot(slot) for slot in rule['slots']}
    checked(len(expected) == len(rule['slots']), 'duplicate configured icon slots')
    checked(actual == expected, 'required icon slots differ')
    checked(
        referenced == {path.name for path in folder.glob('*.png')},
        'unreferenced or missing PNG assets',
    )


def _layered_icon(
    root: Path,
    rule: dict[str, Any],
) -> None:
    """
    Validate explicitly configured editable vector-layer references.

    Parameters
    ----------
    root : pathlib.Path
        Consumer boundary.
    rule : dict[str, Any]
        Package path, minimum layer count, canvas, and forbidden element names.

    Raises
    ------
    OSError, ValueError, KeyError, TypeError, ET.ParseError
        Composition, paths, resources, or SVG elements violate the contract.
    """
    composition = json_input(root, rule['path'] + '/icon.json')
    references = [
        layer['image-name']
        for group in composition['groups']
        for layer in group['layers']
    ]
    checked(
        len(references) >= rule['minimum-layers'],
        'not enough editable icon layers',
    )
    checked(
        all(
            isinstance(name, str) and '/' not in name and name.endswith('.svg')
            for name in references
        ),
        'invalid layered icon filename',
    )
    checked(len(references) == len(set(references)), 'duplicate layered icon asset')
    folder = confined(root, rule['path'] + '/Assets', directory=True)
    checked(
        set(references) == {path.name for path in folder.iterdir()},
        'missing or extra layered icon assets',
    )
    for name in references:
        svg = xml_input(root, rule['path'] + '/Assets/' + name)
        checked(
            svg.tag == '{http://www.w3.org/2000/svg}svg'
            and svg.get('viewBox') == rule['view-box'],
            'invalid SVG root or canvas',
        )
        checked(
            not any(
                node.tag.rsplit('}', 1)[-1] in rule['forbidden-elements']
                for node in svg.iter()
            ),
            'forbidden SVG element',
        )
        for node in svg.iter():
            for key, value in node.attrib.items():
                local = key.rsplit('}', 1)[-1].lower()
                checked(
                    not local.startswith('on'),
                    'SVG event handlers are not permitted',
                )
                checked(
                    local not in ('href', 'src') or value.startswith('#'),
                    'external SVG references are not permitted',
                )
                checked(
                    all(
                        item.strip(' "\'').startswith('#')
                        for item in re.findall(r'url\((.*?)\)', value, re.IGNORECASE)
                    ),
                    'external SVG resource URL',
                )


def _matches(
    actual: dict[str, Any],
    expected: dict[str, Any],
) -> bool:
    """
    Compare literal values without equating booleans and integers.

    Parameters
    ----------
    actual : dict[str, Any]
        Parsed app property-list mapping.
    expected : dict[str, Any]
        Schema-validated consumer field expectations.

    Returns
    -------
    bool
        True when each field has both its configured value and its exact type.
    """
    return all(
        type(actual.get(key)) is type(value) and actual.get(key) == value
        for key, value in expected.items()
    )


def _slot(
    value: dict[str, Any],
) -> str:
    """
    Normalize catalog identity independently of appearance ordering.

    Parameters
    ----------
    value : dict[str, Any]
        Schema-valid slot without a filename.

    Returns
    -------
    str
        Deterministic identity, treating absent appearances as an empty list.
    """
    normalized = dict(value)
    normalized['appearances'] = sorted(
        value.get('appearances', []),
        key=lambda item: (item['appearance'], item['value']),
    )
    return json.dumps(normalized, sort_keys=True)


# !SECTION


# SECTION: FUNCTIONS


def png_size(
    root: Path,
    relative: str,
) -> tuple[int, int]:
    """
    Validate bounded, opaque, noninterlaced 8-bit RGB PNG data.

    Parameters
    ----------
    root : pathlib.Path
        Consumer boundary.
    relative : str
        Confined PNG filename.

    Returns
    -------
    tuple[int, int]
        Positive pixel dimensions after complete chunk and row validation.

    Raises
    ------
    OSError, ValueError, struct.error, zlib.error
        PNG bytes are unsafe, corrupt, unsupported, or exceed 64 MiB decoded.
        Other PNG color formats are intentionally outside this contract.
    """
    data = read_bytes(root, relative)
    checked(data[:8] == b'\x89PNG\r\n\x1a\n', 'invalid PNG signature')
    offset, header, compressed, ended = 8, None, bytearray(), False
    while offset < len(data):
        checked(len(data) - offset >= 12, 'truncated PNG chunk')
        size = struct.unpack('>I', data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8]
        payload = data[offset + 8 : offset + 8 + size]
        crc = data[offset + 8 + size : offset + 12 + size]
        checked(
            len(crc) == 4
            and struct.unpack('>I', crc)[0]
            == binascii.crc32(kind + payload) & 0xFFFFFFFF,
            'corrupt PNG chunk',
        )
        if kind == b'IHDR':
            checked(
                len(payload) == 13 and header is None and offset == 8,
                'invalid PNG header',
            )
            header = struct.unpack('>IIBBBBB', payload)
        if kind == b'tRNS':
            raise ContractViolation('transparent PNG data is not permitted')
        if kind == b'IDAT':
            checked(header is not None, 'PNG image data precedes its header')
            compressed.extend(payload)
        if kind == b'IEND':
            checked(size == 0, 'invalid PNG end chunk')
            ended = True
            offset += size + 12
            break
        checked(
            kind in (b'IHDR', b'IDAT') or not 65 <= kind[0] <= 90,
            'unsupported critical PNG chunk',
        )
        offset += size + 12
    checked(
        ended and offset == len(data) and header is not None,
        'incomplete PNG input',
    )
    assert header is not None
    width, height, bits, color, compression, filtering, interlace = header
    checked(
        width > 0 and height > 0 and bits == 8 and color == 2,
        'expected opaque 8-bit RGB PNG',
    )
    checked(compression == filtering == interlace == 0, 'unsupported PNG encoding')
    length = height * (width * 3 + 1)
    checked(length <= 64 * 1024 * 1024, 'PNG decoded pixels exceed inspection limit')
    decoder = zlib.decompressobj()
    pixels = decoder.decompress(compressed, length + 1)
    checked(
        decoder.eof
        and not decoder.unused_data
        and not decoder.unconsumed_tail
        and len(pixels) == length,
        'corrupt PNG pixel rows',
    )
    checked(
        all(pixels[row * (width * 3 + 1)] <= 4 for row in range(height)),
        'invalid PNG row filter',
    )
    return width, height


def validate(
    config: AppleContractConfig,
    *,
    app: Path | None = None,
    variant: str | None = None,
) -> list[str]:
    """
    Inspect configured assets and optional explicit app artifacts read-only.

    Parameters
    ----------
    config : AppleContractConfig
        Schema-valid source and optional packaged-metadata contracts.
    app : pathlib.Path or None, optional
        Explicit app artifact boundary; never discovered or built implicitly.
    variant : str or None, optional
        Configured compiled variant to require; requires an app artifact.

    Returns
    -------
    list[str]
        Value-redacted findings. Metadata equality is not signature, sandbox,
        store-acceptance, runtime, or CloudKit verification.
    """
    scope = 'configured inputs'
    try:
        checked(
            variant is None or app is not None,
            'app variant requires an explicit app artifact',
        )
        checked(
            app is not None
            or bool(config.rules.get('icon-sets') or config.rules.get('layered-icons')),
            'app-only contract requires an explicit artifact',
        )
        for rule in config.rules.get('icon-sets', []):
            scope = rule['path']
            _icon_set(config.root, rule)
        for rule in config.rules.get('layered-icons', []):
            scope = rule['path']
            _layered_icon(config.root, rule)
        if 'app' in config.rules:
            source = plistlib.loads(
                read_bytes(config.root, config.rules['app']['privacy-manifest']),
            )
            checked(
                isinstance(source, dict),
                'source privacy manifest is not a mapping',
            )
        if app is not None:
            scope = '<app>'
            checked('app' in config.rules, 'app artifact contract is not configured')
            _app(config, app, variant)
    except ContractViolation as error:
        return [f'apple-resources: {scope}: {error}']
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        UnicodeError,
        RecursionError,
        struct.error,
        zlib.error,
        ET.ParseError,
        plistlib.InvalidFileException,
    ):
        return [
            'apple-resources: an input is missing, unsafe, malformed, or unreadable',
        ]
    return []


# !SECTION
