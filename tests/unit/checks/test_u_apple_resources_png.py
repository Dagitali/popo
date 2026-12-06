"""
:mod:`tests.unit.checks.test_u_apple_resources_png` module.

Verify bounded PNG header inspection with isolated image inputs.
"""

import binascii
import struct
from pathlib import Path

import pytest

from popo.checks import apple_resources
from tests.support.apple_contracts import png

# SECTION: TESTS


class TestAppleResourcePng:
    """Inspect PNG headers independently of projects and consumer policy."""

    @pytest.mark.parametrize('dimensions', ((1, 1), (2, 3), (5, 2)))
    def test_valid_png_dimensions(
        self,
        tmp_path: Path,
        dimensions: tuple[int, int],
    ) -> None:
        """
        Return exact rectangular RGB dimensions without modifying input bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated image directory, without project or consumer policy.
        dimensions : tuple[int, int]
            Independently selected positive width and height.
        """
        path = tmp_path / 'icon.png'
        data = png(*dimensions)
        path.write_bytes(data)
        assert apple_resources.png_size(tmp_path, 'icon.png') == dimensions
        assert path.read_bytes() == data

    @pytest.mark.parametrize(
        'index,value,message',
        [
            (0, 0, 'expected opaque 8-bit RGB PNG'),
            (1, 0, 'expected opaque 8-bit RGB PNG'),
            (2, 16, 'expected opaque 8-bit RGB PNG'),
            (3, 6, 'expected opaque 8-bit RGB PNG'),
            (4, 1, 'unsupported PNG encoding'),
            (5, 1, 'unsupported PNG encoding'),
            (6, 1, 'unsupported PNG encoding'),
            (0, 100_000_000, 'PNG decoded pixels exceed inspection limit'),
        ],
    )
    def test_png_headers_fail_before_unbounded_decode(
        self,
        tmp_path: Path,
        index: int,
        value: int,
        message: str,
    ) -> None:
        """
        Validate header semantics and resource limits beyond CRC checking.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated image directory, without project or consumer policy.
        index : int
            Header tuple component to replace.
        value : int
            Unsupported or excessive header field value.
        message : str
            Exact trusted diagnostic for the unsupported header.
        """
        data = bytearray(png())
        header = list(struct.unpack('>IIBBBBB', data[16:29]))
        header[index] = value
        data[16:29] = struct.pack('>IIBBBBB', *header)
        data[29:33] = struct.pack('>I', binascii.crc32(data[12:29]) & 0xFFFFFFFF)
        path = tmp_path / 'icon.png'
        path.write_bytes(data)
        with pytest.raises(ValueError) as raised:
            apple_resources.png_size(tmp_path, 'icon.png')
        assert str(raised.value) == message
        assert path.read_bytes() == data


# !SECTION
