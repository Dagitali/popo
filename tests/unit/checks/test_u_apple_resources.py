"""
:mod:`tests.unit.checks.test_u_apple_resources` module.

Unit tests for :mod:`popo.checks.apple_resources`.

Notes
-----
Verify configured PNG catalogs and editable SVG source assets.
"""

import json
from pathlib import Path

import pytest

from popo.checks import apple_resources
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import png
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


CATALOG_ERROR_PREFIX = 'apple-resources: Assets/Icon.appiconset: '


# !SECTION


# SECTION: TESTS


class TestAppleResources:
    """Validate source image dimensions, slots, and vector references."""

    @pytest.mark.parametrize(
        'data,message',
        (
            pytest.param(b'not PNG', 'invalid PNG signature', id='wrong-signature'),
            pytest.param(png(2, 1), 'icon pixel dimensions differ', id='wrong-size'),
            pytest.param(png()[:-1], 'truncated PNG chunk', id='truncated-end'),
            pytest.param(png() + b'extra', 'incomplete PNG input', id='trailing-data'),
            pytest.param(b'', 'invalid PNG signature', id='empty'),
        ),
    )
    def test_bad_png_fails(
        self,
        apple_consumer: Path,
        data: bytes,
        message: str,
    ) -> None:
        """
        Reject wrong dimensions, malformed chunks, and invalid image bytes.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured one-pixel catalog.
        data : bytes
            Corrupt or incorrectly sized image input.
        message : str
            Exact trusted diagnostic for the selected image defect.
        """
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(data)
        before = snapshot_files(apple_consumer)
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        ) == [f'{CATALOG_ERROR_PREFIX}{message}']
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'field,value,message',
        (
            *(
                (field, value, CATALOG_ERROR_PREFIX + message)
                for field, value, message in (
                    ('size', '2x2', 'icon pixel dimensions differ'),
                    ('scale', '2x', 'icon pixel dimensions differ'),
                    ('filename', '../outside.png', 'invalid icon filename'),
                    ('filename', '/outside.png', 'invalid icon filename'),
                    ('idiom', 'mac', 'required icon slots differ'),
                )
            ),
            (
                'filename',
                'C:\\outside.png',
                'apple-resources: an input is missing, unsafe, malformed, '
                'or unreadable',
            ),
        ),
    )
    def test_catalog_drift_fails(
        self,
        apple_consumer: Path,
        field: str,
        value: str,
        message: str,
    ) -> None:
        """
        Compare slots, dimensions, and confined image references.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic icon catalog.
        field : str
            Catalog entry field to change.
        value : str
            Invalid or mismatching value.
        message : str
            Complete owned diagnostic, including the catalog or generic input
            context, without inferring the error kind from the input value.
        """
        path = apple_consumer / 'Assets/Icon.appiconset/Contents.json'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['images'][0][field] = value
        path.write_text(json.dumps(document), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        ) == [message]
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'replacement,message',
        (
            ('<script/>', 'forbidden SVG element'),
            ('<image/>', 'forbidden SVG element'),
            ('<text>label</text>', 'forbidden SVG element'),
            ('<path onclick="run()"/>', 'SVG event handlers are not permitted'),
            ('<path oNcLiCk="run()"/>', 'SVG event handlers are not permitted'),
            (
                '<use xmlns:xlink="http://www.w3.org/1999/xlink" '
                'xlink:href="https://example.org/art.svg"/>',
                'external SVG references are not permitted',
            ),
            ('<path id="shape"/><use href="#shape"/>', None),
            (
                '<path id="shape"/>'
                '<use xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#shape"/>',
                None,
            ),
            ('<path fill="url(#paint)"/>', None),
            ('<path fill="url(&quot;#paint&quot;)"/>', None),
            ('<path fill="url(\'#paint\')"/>', None),
            (
                '<use href="https://example.org/art.svg"/>',
                'external SVG references are not permitted',
            ),
            (
                '<path fill="url(https://example.org/art.svg)"/>',
                'external SVG resource URL',
            ),
        ),
    )
    def test_svg_reference_and_element_contracts(
        self,
        apple_consumer: Path,
        replacement: str,
        message: str | None,
    ) -> None:
        """
        Keep editable icon layers self-contained without evaluating SVG.

        Reject forbidden elements, event attributes, and external references;
        retain local fragment hrefs and plain/quoted resource URLs. Namespaced
        references follow the same local-only policy as ordinary href fields.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable Icon Composer-style package.
        replacement : str
            Allowed or forbidden markup replacing the existing vector path.
        message : str or None
            Exact owned rejection diagnostic, or None for a local reference.
        """
        path = apple_consumer / 'Assets/Brand.icon/Assets/mark.svg'
        original = path.read_text(encoding='utf-8')
        marker = '<path d="M0 0L1 1"/>'
        assert original.count(marker) == 1
        path.write_text(original.replace(marker, replacement), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        ) == (
            []
            if message is None
            else [f'apple-resources: Assets/Brand.icon: {message}']
        )
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'scale,message',
        (
            ('2x', None),
            ('1x', 'icon size and scale must produce whole pixels'),
            ('3x', 'icon size and scale must produce whole pixels'),
            ('4x', 'icon pixel dimensions differ'),
        ),
    )
    def test_fractional_point_sizes_require_exact_pixels(
        self,
        apple_consumer: Path,
        scale: str,
        message: str | None,
    ) -> None:
        """
        Support fractional point sizes without floating-point rounding.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured synthetic icon catalog.
        scale : str
            Pixel scale applied to the fractional point dimensions.
        message : str or None
            Exact rejection diagnostic, or None for integral matching pixels.
        """
        policy = apple_consumer / 'popo.toml'
        original = policy.read_text(encoding='utf-8')
        marker = 'size = "1x1"'
        assert marker in original
        policy.write_text(
            original.replace(marker, f'size = "83.5x83.5", scale = "{scale}"'),
            encoding='utf-8',
        )
        path = apple_consumer / 'Assets/Icon.appiconset/Contents.json'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['images'][0].update(size='83.5x83.5', scale=scale)
        path.write_text(json.dumps(document), encoding='utf-8')
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(png(167, 167))
        before = snapshot_files(apple_consumer)
        failures = apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )
        assert failures == (
            [] if message is None else [f'{CATALOG_ERROR_PREFIX}{message}']
        )
        assert snapshot_files(apple_consumer) == before


# !SECTION
