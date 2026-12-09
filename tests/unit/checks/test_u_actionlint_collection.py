# tests/unit/checks/test_u_actionlint_collection.py
# popo
#
# Responsibilities
# - Verify parsed-value normalization preserves scripts and YAML anchors.
#
# Maintainer Notes
# - Keep adaptation independent of tool installation and hosted execution.

"""
:mod:`tests.unit.checks.test_u_actionlint_collection` module.

Unit tests for :mod:`popo.checks.actionlint`.

Notes
-----
Unit coverage for the temporary actionlint source view.
"""

# pylint: disable=protected-access

from pathlib import Path
from unittest.mock import Mock, call, patch

import pytest
import yaml

from popo.checks import actionlint
from popo.checks.automation import _target
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestReferenceResolutionReuse:
    """Reuse reference resolution only inside one source collection."""

    @pytest.mark.parametrize(
        'reference',
        ('$/action.yml', './action.yml', 'example/repo/action.yml@revision'),
    )
    def test_repeated_targets_resolve_once_and_later_runs_revalidate(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
        reference: str,
    ) -> None:
        """
        Share resolutions across normalization and workflow dependencies.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        reference : str
            Automation reference resolved against the consumer repository.
        """
        target = write_file('action.yml', 'name: Local\nruns: {using: composite}')
        text = f'jobs: {{check: {{steps: [{{uses: "{reference}"}}]}}}}'
        selected = [write_file(name, text) for name in ('one.yml', 'two.yml')]
        config = AutomationConfig(tmp_path, local_repositories=('example/repo',))
        resolve = Mock(wraps=_target)
        monkeypatch.setattr(actionlint, '_target', resolve)
        before = snapshot_files(tmp_path)
        sources = actionlint._collect_sources(config, selected)
        assert set(sources) == {*selected, target}
        resolve.assert_called_once_with(config, reference)
        assert snapshot_files(tmp_path) == before
        target.unlink()
        before = snapshot_files(tmp_path)
        with pytest.raises(ValueError, match='missing local automation target'):
            actionlint._collect_sources(config, selected)
        assert resolve.call_count == 2
        assert snapshot_files(tmp_path) == before


class TestSourceCollection:
    """Keep source scheduling deterministic across repeated references."""

    @pytest.mark.parametrize('name', ('actionlint.yml', 'actionlint.yaml'))
    def test_already_collected_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        name: str,
    ) -> None:
        """
        Read selected implicit configuration once without normalizing it.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root containing implicit actionlint configuration.
        write_file : FileWriter
            Writer creating the selected configuration file.
        name : str
            Supported implicit configuration basename.
        """
        source = 'self-hosted-runner:\n  labels: [custom]\n'
        path = write_file(f'.github/{name}', source)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            sources = actionlint._collect_sources(AutomationConfig(tmp_path), [path])
        assert sources == {path: source}
        read.assert_called_once_with(path, encoding='utf-8')
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'selected,edges,expected',
        (
            (('a', 'b', 'a'), (), ('a', 'b')),
            (('entry',), (('entry', ('a', 'b', 'a')),), ('entry', 'a', 'b')),
            (
                ('a', 'b', 'entry'),
                (('entry', ('a', 'b', 'a')),),
                ('entry', 'a', 'b'),
            ),
            (
                ('entry',),
                (
                    ('entry', ('a', 'b', 'a')),
                    ('a', ('entry', 'b')),
                    ('b', ('a',)),
                ),
                ('entry', 'a', 'b'),
            ),
        ),
        ids=('duplicate-inputs', 'duplicate-edges', 'queued-targets', 'cycles'),
    )
    def test_collection_order_and_reads(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        selected: tuple[str, ...],
        edges: tuple[tuple[str, tuple[str, ...]], ...],
        expected: tuple[str, ...],
    ) -> None:
        """
        Preserve last-reference-first priority and read each source once.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root containing three isolated automation inputs.
        write_file : FileWriter
            Writer creating the selected reference graph.
        selected : tuple[str, ...]
            Initial source identifiers, including intentional duplicates.
        edges : tuple[tuple[str, tuple[str, ...]], ...]
            Per-source references in original YAML order.
        expected : tuple[str, ...]
            Required source read and insertion order after deduplication.
        """
        graph = dict(edges)
        for name in ('entry', 'a', 'b'):
            write_file(
                f'{name}.yml',
                yaml.safe_dump(
                    {
                        'steps': [
                            {'uses': f'./{child}.yml'} for child in graph.get(name, ())
                        ],
                    },
                ),
            )
        paths = [tmp_path / f'{name}.yml' for name in selected]
        order = [tmp_path / f'{name}.yml' for name in expected]
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            sources = actionlint._collect_sources(AutomationConfig(tmp_path), paths)
        assert list(sources) == order
        assert read.call_args_list == [call(path, encoding='utf-8') for path in order]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('reference', ('./', '$/'))
    def test_duplicate_references_preserve_first_error(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        reference: str,
    ) -> None:
        """
        Keep YAML failure priority ahead of an older undecodable pending file.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root containing independent malformed target inputs.
        write_file : FileWriter
            Writer creating repeated local or self references.
        reference : str
            Literal local or revision-free self-reference prefix.
        """
        entry = write_file(
            'entry.yml',
            yaml.safe_dump(
                {
                    'steps': [
                        {'uses': f'{reference}{name}.yml'} for name in ('a', 'b', 'a')
                    ],
                },
            ),
        )
        write_file('a.yml', '[')
        write_file('b.yml', '').write_bytes(b'PRIVATE\xff')
        before = snapshot_files(tmp_path)
        with pytest.raises(yaml.YAMLError):
            actionlint._collect_sources(AutomationConfig(tmp_path), [entry])
        assert snapshot_files(tmp_path) == before


# !SECTION
