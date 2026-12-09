"""
:mod:`tests.unit.checks.test_u_apple_inputs` module.

Unit tests for :mod:`popo.checks._apple_inputs`.

Notes
-----
Verify bounded byte reads and XML declaration rejection with minimal inputs.
"""

from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

import pytest

from popo.checks._apple_inputs import read_bytes, xml_input

# SECTION: CONSTANTS


BYTE_LIMIT = 8 * 1024 * 1024
XML_DECLARATION_ERROR = 'XML declarations are not permitted'


# !SECTION


# SECTION: TESTS


class TestAppleByteInputs:
    """Keep the eight-MiB boundary inclusive and input bytes unchanged."""

    @pytest.mark.parametrize('read_failure', (False, True))
    @pytest.mark.parametrize(
        'size,accepted',
        (
            (0, True),
            (BYTE_LIMIT - 1, True),
            (BYTE_LIMIT, True),
            (BYTE_LIMIT + 1, False),
        ),
    )
    def test_bounded_reads_preserve_inputs_and_close_streams(
        self,
        tmp_path: Path,
        size: int,
        accepted: bool,
        read_failure: bool,
    ) -> None:
        """
        Bound byte reads and close streams on both acceptance and rejection.

        Return exact empty, below-limit, and limit-sized bytes. Reject larger
        inputs before parsing, requesting only the inclusive limit plus one
        byte needed to detect overflow. Preserve every input byte.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        size : int
            Byte count below, at, or immediately beyond the inspection limit.
        accepted : bool
            Independent expectation for the inclusive eight-MiB boundary.
        read_failure : bool
            Whether the bounded stream read raises an independent OSError.

        Notes
        -----
        Read failures propagate as the original exception even for oversized
        inputs. Streams close after success, size rejection, and read failure;
        every path preserves the original fixture bytes.
        """
        path = tmp_path / 'input.bin'
        data = b'x' * size
        path.write_bytes(data)
        stream = BytesIO(data)
        failure = OSError('PRIVATE read failure') if read_failure else None
        result: bytes | None = None
        with (
            patch.object(
                stream,
                'read',
                wraps=stream.read,
                side_effect=failure,
            ) as read,
            patch.object(Path, 'open', autospec=True, return_value=stream) as opened,
            nullcontext()
            if accepted and failure is None
            else pytest.raises(OSError if failure is not None else ValueError) as error,
        ):
            result = read_bytes(tmp_path, path.name)
        if error is None:
            assert result == data
        elif failure is not None:
            assert error.value is failure
        else:
            assert str(error.value) == 'input exceeds eight MiB inspection limit'
        opened.assert_called_once_with(path, 'rb')
        read.assert_called_once_with(BYTE_LIMIT + 1)
        assert stream.closed
        assert path.read_bytes() == data


class TestAppleXmlInputs:
    """
    Reject declarations before XML parsing and retain encoding boundaries.
    """

    @pytest.mark.parametrize(
        'encoding,error_type,message',
        (
            ('utf-8', ValueError, XML_DECLARATION_ERROR),
            ('utf-8-sig', ValueError, XML_DECLARATION_ERROR),
            ('utf-16', UnicodeDecodeError, None),
            ('utf-32', UnicodeDecodeError, None),
        ),
    )
    @pytest.mark.parametrize(
        'text',
        (
            '<!DOCTYPE x><x/>',
            '<!ENTITY y "value"><x/>',
            '<!DOCTYPE x [<!ENTITY y "value">]><x>&y;</x>',
            '<!dOcTyPe x><x/>',
        ),
    )
    def test_declarations_fail_before_parsing(
        self,
        tmp_path: Path,
        encoding: str,
        error_type: type[ValueError],
        message: str | None,
        text: str,
    ) -> None:
        """
        Reject declarations and unsupported encodings before invoking XML.

        Detect document-type/entity declarations case-insensitively in UTF-8
        with or without its byte-order mark. UTF-16/32 declarations fail at
        decoding, before XML parsing; rejected input bytes remain unchanged.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        encoding : str
            UTF-8, optional UTF-8 BOM, or unsupported UTF-16/32 encoding.
        error_type : type[ValueError]
            Owned declaration rejection or native Unicode decoding exception.
        message : str or None
            Complete declaration diagnostic, or None for native decode errors.
        text : str
            Forbidden declaration text, independent of XML well-formedness.
        """
        path = tmp_path / 'input.xml'
        data = text.encode(encoding)
        path.write_bytes(data)
        with (
            patch.object(
                ET,
                'fromstring',
                autospec=True,
                side_effect=AssertionError('XML parser must not run'),
            ) as parser,
            pytest.raises(error_type) as raised,
        ):
            xml_input(tmp_path, path.name)
        parser.assert_not_called()
        if message is not None:
            assert str(raised.value) == message
        assert path.read_bytes() == data

    @pytest.mark.parametrize('encoding', ('utf-8', 'utf-8-sig'))
    def test_plain_xml_preserves_unicode(
        self,
        tmp_path: Path,
        encoding: str,
    ) -> None:
        """
        Parse supported XML without losing attributes, text, or input bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        encoding : str
            Supported UTF-8 encoding, with or without its byte-order mark.
        """
        path = tmp_path / 'input.xml'
        data = '<x label="Café">日本語<child/></x>'.encode(encoding)
        path.write_bytes(data)
        root = xml_input(tmp_path, path.name)
        assert root.tag == 'x'
        assert root.attrib == {'label': 'Café'}
        assert root.text == '日本語'
        assert [child.tag for child in root] == ['child']
        assert path.read_bytes() == data


# !SECTION
