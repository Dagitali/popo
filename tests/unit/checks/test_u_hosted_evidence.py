"""
:mod:`tests.unit.checks.test_u_hosted_evidence` module.

Unit tests for :mod:`popo.checks.hosted`.

Notes
-----
Test hosted evidence parsing and unavailable-evidence boundaries.

Exercise unavailable evidence separately from confirmed missing settings.
"""

import pytest

from popo.checks.hosted import Response
from popo.config.hosted import RepositoryPolicy
from tests.support.hosted import audit_statuses

# SECTION: TESTS


class TestHostedCheckEvidence:
    """Check effective-rule availability and nonstring legacy contexts."""

    @pytest.mark.parametrize('context', ('quality', 'other'))
    @pytest.mark.parametrize('legacy_known', (False, True))
    def test_absence_requires_complete_evidence(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        context: str,
        legacy_known: bool,
    ) -> None:
        """
        Require complete evidence before confirming a missing context.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        context : str
            Required check context or source context under test.
        legacy_known : bool
            Whether legacy evidence establishes required-check absence.
        """
        github_responses['repos/example/library/rules/branches/main?per_page=100'] = (
            Response(
                [
                    {
                        'type': 'required_status_checks',
                        'parameters': {
                            'required_status_checks': [{'context': context}],
                        },
                    },
                ],
            )
        )
        github_responses['repos/example/library/branches/main/protection'] = (
            Response({})
            if legacy_known
            else Response(error='private evidence unavailable')
        )
        status = audit_statuses(hosted_policy, github_responses)[
            'branch:main:check:quality'
        ]
        expected = (
            'verified'
            if context == 'quality'
            else ('missing' if legacy_known else 'inaccessible')
        )
        assert status == expected

    @pytest.mark.parametrize(
        'rules,legacy,expected',
        (
            (None, {}, 'inaccessible'),
            ([], None, 'missing'),
            ([], {}, 'missing'),
            ([], False, 'inaccessible'),
            ([], [], 'inaccessible'),
            ([], 0, 'inaccessible'),
            ([], '', 'inaccessible'),
            ([], True, 'inaccessible'),
            ([], ['PRIVATE'], 'inaccessible'),
            (
                [
                    {
                        'type': 'required_status_checks',
                        'parameters': {
                            'required_status_checks': [{'context': 'quality'}],
                        },
                    },
                ],
                False,
                'inaccessible',
            ),
            (
                [
                    {
                        'type': 'required_status_checks',
                        'parameters': {
                            'required_status_checks': [{'context': 'quality'}],
                        },
                    },
                ],
                None,
                'verified',
            ),
            ([], {'contexts': [1]}, 'inaccessible'),
            (
                [{'type': 'pull_request'}],
                {'checks': [{'context': 'quality'}]},
                'verified',
            ),
        ),
    )
    def test_context_evidence(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        rules: object,
        legacy: object,
        expected: str,
    ) -> None:
        """
        Accept valid legacy checks while rejecting incomplete typed evidence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        rules : object
            Hosted branch-rule response supplied to the audit.
        legacy : object
            Legacy branch-protection response supplied to the audit.
        expected : str
            Expected result for the selected parameterized scenario.
        """
        github_responses['repos/example/library/rules/branches/main?per_page=100'] = (
            Response(
                rules,
            )
        )
        github_responses['repos/example/library/branches/main/protection'] = Response(
            {'required_status_checks': legacy},
        )
        assert (
            audit_statuses(hosted_policy, github_responses)['branch:main:check:quality']
            == expected
        )


class TestHostedEvidenceBoundaries:
    """
    Cover hosted evidence boundaries.

    Exercise malformed evidence and optional inventory without credentials.
    """

    @pytest.mark.parametrize(
        'path',
        ('.github/CODEOWNERS', 'CODEOWNERS', 'docs/CODEOWNERS'),
    )
    @pytest.mark.parametrize(
        'kind,malformed,status',
        (
            ('blob', False, 'verified'),
            ('tree', False, 'missing'),
            ('blob', True, 'inaccessible'),
        ),
    )
    def test_codeowners_search_validates_the_complete_tree(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        path: str,
        kind: str,
        malformed: bool,
        status: str,
    ) -> None:
        """
        Require a supported blob and reject malformed evidence after it.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        path : str
            Input path inspected by the operation.
        kind : str
            Native syntax kind or policy variant under test.
        malformed : bool
            Whether the scenario supplies malformed evidence.
        status : str
            Expected CLI exit status or hosted response state.
        """
        entries: list[dict[str, object]] = [
            {'path': 'unrelated.txt', 'type': 'blob'},
            {'path': path, 'type': kind},
        ]
        if malformed:
            entries.append({})
        github_responses['repos/example/library/git/trees/main?recursive=1'] = Response(
            {'truncated': False, 'tree': entries},
        )
        assert audit_statuses(hosted_policy, github_responses)['codeowners'] == status

    @pytest.mark.parametrize(
        'data',
        (
            None,
            {},
            {
                'type': 'required_status_checks',
                'parameters': {'required_status_checks': 'bad'},
            },
        ),
    )
    def test_malformed_rules(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        data: object,
    ) -> None:
        """
        Keep incomplete rule evidence distinct from a confirmed missing check.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        data : object
            Input payload supplied to the operation.
        """
        github_responses['repos/example/library/rules/branches/main?per_page=100'] = (
            Response(
                [data],
            )
        )
        assert (
            audit_statuses(hosted_policy, github_responses)['branch:main:check:quality']
            == 'inaccessible'
        )

    def test_optional_expectations(self) -> None:
        """Audit a bare branch expectation without fetching unused evidence."""
        hosted_policy = RepositoryPolicy('example/library', {}, (), False, {'main': ()})
        github_responses = {
            'repos/example/library': Response({}),
            'repos/example/library/branches/main': Response({'protected': True}),
        }
        assert audit_statuses(hosted_policy, github_responses) == {
            'branch:main:protected': 'verified',
        }

    @pytest.mark.parametrize(
        'data',
        (None, {}, {'protected': 'true'}),
    )
    def test_unavailable_branch(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        data: object,
    ) -> None:
        """
        Require a boolean observation before classifying branch protection.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        data : object
            Input payload supplied to the operation.
        """
        github_responses['repos/example/library/branches/main'] = Response(data)
        statuses = audit_statuses(hosted_policy, github_responses)
        assert statuses['branch:main:protected'] == 'inaccessible'
        assert statuses['branch:main:check:quality'] == 'inaccessible'


# !SECTION
