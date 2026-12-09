"""
:mod:`tests.unit.checks.test_u_apple_resources_png` module.

Unit tests for :mod:`popo.checks.apple_resources`.

Notes
-----
Verify bounded PNG header inspection with isolated image inputs.
"""

import binascii
import struct
import zlib
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks import apple_resources
from tests.support.apple_contracts import png

# SECTION: TESTS


class TestAppleResourcePng:
    """Inspect PNG headers independently of projects and consumer policy."""

    @pytest.mark.parametrize(
        'dimensions,change,message',
        (
            *((dimensions, None, None) for dimensions in ((1, 1), (2, 3), (5, 2))),
            *(
                ((1, 1), change, message)
                for message, changes in (
                    (
                        'expected opaque 8-bit RGB PNG',
                        ((0, 0), (1, 0), (2, 16), (3, 6)),
                    ),
                    ('unsupported PNG encoding', ((4, 1), (5, 1), (6, 1))),
                    (
                        'PNG decoded pixels exceed inspection limit',
                        (
                            (0, 100_000_000),
                            (1, 100_000_000),
                            (0, 0xFFFFFFFF),
                            (1, 0xFFFFFFFF),
                        ),
                    ),
                )
                for change in changes
            ),
        ),
    )
    def test_png_dimensions_and_header_boundaries(
        self,
        tmp_path: Path,
        dimensions: tuple[int, int],
        change: tuple[int, int] | None,
        message: str | None,
    ) -> None:
        """
        Return rectangular RGB dimensions or reject headers before decoding.

        Validate header semantics and resource limits beyond CRC checking.
        Unsupported or oversized headers must not create a pixel decoder.
        Valid fixtures create one decoder and return exact positive dimensions.
        Preserve input bytes on acceptance and rejection.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated image directory, without project or consumer policy.
        dimensions : tuple[int, int]
            Independently selected positive fixture width and height.
        change : tuple[int, int] or None
            Header component index and unsupported/excessive replacement value,
            or None to retain a valid header. Recompute its CRC after mutation.
        message : str or None
            Exact trusted diagnostic, or None for accepted RGB dimensions.
        """
        data = bytearray(png(*dimensions))
        if change is not None:
            index, value = change
            header = list(struct.unpack('>IIBBBBB', data[16:29]))
            header[index] = value
            data[16:29] = struct.pack('>IIBBBBB', *header)
            data[29:33] = struct.pack('>I', binascii.crc32(data[12:29]) & 0xFFFFFFFF)
        path = tmp_path / 'icon.png'
        path.write_bytes(data)
        with patch(
            'popo.checks.apple_resources.zlib.decompressobj',
            wraps=zlib.decompressobj,
        ) as decoder:
            if message is None:
                assert apple_resources.png_size(tmp_path, 'icon.png') == dimensions
                decoder.assert_called_once_with()
            else:
                decoder.side_effect = AssertionError('must reject before decoding')
                with pytest.raises(ValueError) as raised:
                    apple_resources.png_size(tmp_path, 'icon.png')
                assert str(raised.value) == message
                decoder.assert_not_called()
        assert path.read_bytes() == data


# !SECTION
