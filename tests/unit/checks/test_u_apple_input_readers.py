"""
:mod:`tests.unit.checks.test_u_apple_input_readers` module.

Verify bounded byte reads and XML declaration rejection with minimal inputs.
"""

from pathlib import Path
from unittest.mock import Mock
from xml.etree import ElementTree as ET

import pytest

from popo.checks._apple_inputs import read_bytes, xml_input

# SECTION: TESTS


class TestAppleByteInputs:
    """Keep the eight-MiB boundary inclusive and input bytes unchanged."""

    @pytest.mark.parametrize('size', (0, 8 * 1024 * 1024 - 1, 8 * 1024 * 1024))
    def test_bounded_reads_accept_boundary_sizes(
        self,
        tmp_path: Path,
        size: int,
    ) -> None:
        """
        Return exact bytes for empty, below-limit, and limit-sized files.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        size : int
            Selected byte count within the documented inclusive limit.
        """
        path = tmp_path / 'input.bin'
        data = b'x' * size
        path.write_bytes(data)
        assert read_bytes(tmp_path, path.name) == data
        assert path.read_bytes() == data

    def test_oversized_read_fails(self, tmp_path: Path) -> None:
        """
        Bound byte reads before parsing and preserve rejected input bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        """
        path = tmp_path / 'input.bin'
        data = b'x' * (8 * 1024 * 1024 + 1)
        path.write_bytes(data)
        with pytest.raises(ValueError) as raised:
            read_bytes(tmp_path, path.name)
        assert str(raised.value) == 'input exceeds eight MiB inspection limit'
        assert path.read_bytes() == data


class TestAppleXmlInputs:
    """
    Reject declarations before XML parsing and retain encoding boundaries.
    """

    @pytest.mark.parametrize('encoding', ('utf-8', 'utf-8-sig'))
    @pytest.mark.parametrize(
        'text',
        (
            '<!DOCTYPE x><x/>',
            '<!ENTITY y "value"><x/>',
            '<!DOCTYPE x [<!ENTITY y "value">]><x>&y;</x>',
        ),
    )
    def test_declarations_fail_before_parsing(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        encoding: str,
        text: str,
    ) -> None:
        """
        Reject document-type and entity declarations before invoking XML.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        monkeypatch : pytest.MonkeyPatch
            Fixture replacing the XML parser to detect premature parsing.
        encoding : str
            Supported UTF-8 encoding, with or without its byte-order mark.
        text : str
            Forbidden declaration text, independent of XML well-formedness.
        """
        path = tmp_path / 'input.xml'
        data = text.encode(encoding)
        path.write_bytes(data)
        parser = Mock(side_effect=AssertionError('XML parser must not run'))
        with monkeypatch.context() as patcher:
            patcher.setattr(ET, 'fromstring', parser)
            with pytest.raises(ValueError) as raised:
                xml_input(tmp_path, path.name)
        parser.assert_not_called()
        assert str(raised.value) == 'XML declarations are not permitted'
        assert path.read_bytes() == data

    @pytest.mark.parametrize('encoding', ('utf-16', 'utf-32'))
    def test_non_utf8_entities_fail_decoding(
        self,
        tmp_path: Path,
        encoding: str,
    ) -> None:
        """
        Reject encoded entity declarations before parsing unsupported text.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable ordinary input directory, without consumer policy.
        encoding : str
            Unsupported Unicode encoding with a byte-order mark.
        """
        path = tmp_path / 'input.xml'
        data = '<!DOCTYPE x [<!ENTITY y "value">]><x>&y;</x>'.encode(encoding)
        path.write_bytes(data)
        with pytest.raises(UnicodeDecodeError):
            xml_input(tmp_path, path.name)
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
