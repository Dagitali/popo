"""
:mod:`tests.unit.checks.test_u_dbt_package` module.

Unit tests for :mod:`popo.checks.dbt_package`.

Notes
-----
Reject dependency pin drift and altered installed source offline.
"""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
import yaml

from popo.checks.dbt_package import verify

# SECTION: CONSTANTS

REPOSITORY = 'https://example.com/analytics.git'


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _check(
    root: Path,
    *,
    metadata_only: bool = False,
) -> None:
    """
    Verify the fixture through the installed-source checker contract.

    Parameters
    ----------
    root : pathlib.Path
        Temporary consumer directory initialized by the helper.
    metadata_only : bool, optional
        Inspect acquisition metadata without requiring installed source.

    Raises
    ------
    ValueError, OSError
        Fixture metadata or installed bytes are invalid or cannot be read.
    """
    verify(
        root,
        repository=REPOSITORY,
        package_name='sample_analytics',
        manifest='config/package.json',
        project_directory='dbt',
        metadata_only=metadata_only,
    )


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='package')
def package_fixture(
    tmp_path: Path,
) -> Path:
    """
    Build a consumer with matching dbt metadata and installed source.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Isolated directory supplied by pytest for this scenario.

    Returns
    -------
    pathlib.Path
        Temporary consumer containing the policy and files under test.
    """
    root = tmp_path
    (root / 'config').mkdir()
    consumer = root / 'dbt'
    consumer.mkdir()
    source = consumer / 'dbt_packages/sample_analytics'
    (source / 'models').mkdir(parents=True)
    for name, content in {
        'LICENSE': 'Example license',
        'dbt_project.yml': 'name: sample_analytics\nversion: "1.0.0"\n',
        'models/schema.yml': 'version: 2\n',
        'models/fct_example.sql': 'select 0\n',
        'models/stg_example.sql': 'select 1\n',
    }.items():
        (source / name).write_text(content)
    package = {'git': REPOSITORY, 'revision': 'a' * 40}
    (consumer / 'packages.yml').write_text(yaml.safe_dump({'packages': [package]}))
    lock = consumer / 'package-lock.yml'
    lock.write_text(
        yaml.safe_dump({'packages': [{**package, 'name': 'sample_analytics'}]}),
    )
    pin = {
        'repository': REPOSITORY,
        'revision': 'a' * 40,
        'version': '1.0.0',
        'lock_sha256': hashlib.sha256(lock.read_bytes()).hexdigest(),
        'files': {
            f.relative_to(source).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in source.rglob('*')
            if f.is_file()
        },
    }
    (root / 'config/package.json').write_text(json.dumps(pin))
    return root


# !SECTION


# SECTION: TESTS


class TestDbtPackage:
    """Exercise observable contracts and rejection boundaries."""

    @pytest.mark.parametrize(
        'attack',
        [
            'repository',
            'revision',
            'declaration',
            'lock',
            'lock_hash',
            'hash_path',
            'dot_path',
            'source',
            'missing',
            'extra',
            'macro',
            'ignore',
            'symlink',
            'destination_link',
            'version',
        ],
    )
    def test_metadata_and_source_drift_fail(
        self,
        package: Path,
        attack: str,
    ) -> None:
        """
        Reject each altered metadata, path or installed-source contract.

        Parameters
        ----------
        package : pathlib.Path
            Consumer containing a pinned lock and reviewed installed dbt
            source.
        attack : str
            Metadata or installed-source mutation selected for this
            scenario.
        """
        pin_path = package / 'config/package.json'
        pin = json.loads(pin_path.read_text())
        source = package / 'dbt/dbt_packages/sample_analytics'
        sql = source / 'models/fct_example.sql'
        if attack == 'repository':
            pin['repository'] = 'https://example.com/unreviewed.git'
        elif attack == 'revision':
            pin['revision'] = 'main'
        elif attack == 'declaration':
            (package / 'dbt/packages.yml').write_text('packages: []\n')
        elif attack == 'lock':
            path = package / 'dbt/package-lock.yml'
            path.write_text(path.read_text().replace(pin['revision'], '0' * 40))
        elif attack == 'lock_hash':
            with (package / 'dbt/package-lock.yml').open('a') as stream:
                stream.write('# changed\n')
        elif attack == 'hash_path':
            pin['files']['models/../../escape'] = '0' * 64
        elif attack == 'dot_path':
            pin['files']['.'] = '0' * 64
        elif attack == 'source':
            sql.write_text('select 1\n')
        elif attack == 'missing':
            sql.unlink()
        elif attack == 'extra':
            (source / 'models/unreviewed.sql').write_text('select 1\n')
        elif attack == 'macro':
            (source / 'macros').mkdir()
            (source / 'macros/unreviewed.sql').write_text('select 1\n')
        elif attack == 'ignore':
            (source / '.dbtignore').write_text('models/*\n')
        elif attack == 'symlink':
            sql.unlink()
            sql.symlink_to(source / 'models/stg_example.sql')
        elif attack == 'destination_link':
            renamed = source.with_name('other')
            source.rename(renamed)
            source.symlink_to(renamed, target_is_directory=True)
        elif attack == 'version':
            pin['version'] = '0.0.0'
        pin_path.write_text(json.dumps(pin))
        with pytest.raises(ValueError):
            _check(package)

    def test_preflight_needs_no_installed_package(
        self,
        package: Path,
    ) -> None:
        """
        Validate acquisition metadata before installing the dbt package.

        Parameters
        ----------
        package : pathlib.Path
            Consumer containing a pinned lock and reviewed installed dbt
            source.
        """
        shutil.rmtree(package / 'dbt/dbt_packages')
        _check(package, metadata_only=True)
        with pytest.raises(ValueError, match='reviewed dbt package'):
            _check(package)

    def test_verification_never_writes(
        self,
        package: Path,
    ) -> None:
        """
        Verify installed source without modifying the consumer or its package.

        Parameters
        ----------
        package : pathlib.Path
            Consumer containing a pinned lock and reviewed installed dbt
            source.
        """
        before = {p: p.read_bytes() for p in package.rglob('*') if p.is_file()}
        _check(package)
        assert {p: p.read_bytes() for p in package.rglob('*') if p.is_file()} == before


# !SECTION
