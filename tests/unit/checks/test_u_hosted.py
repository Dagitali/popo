"""
:mod:`tests.unit.checks.test_u_hosted` module.

Test hosted observations without network access or credentials.

Maintainer Notes
----------------
Exercise unavailable evidence separately from confirmed missing settings.
"""

from copy import deepcopy
from datetime import date

import pytest

from popo.checks.hosted import Response, audit
from popo.config.hosted import ExceptionPolicy, HostedConfig, RepositoryPolicy
from tests.support.hosted import HOSTED_CHECKS, audit_statuses

# SECTION: TESTS


class TestHostedObservations:
    """Group isolated regression scenarios for hosted."""

    @pytest.mark.parametrize(
        'http_status',
        [401, 403, 404, 429, 500, None],
    )
    def test_access_failure(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        http_status: int | None,
    ) -> None:
        """
        Keep failed security requests inaccessible regardless of HTTP status.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        http_status : int | None
            Observed HTTP status, or None when unavailable.
        """
        github_responses['repos/example/library/private-vulnerability-reporting'] = (
            Response(
                error='GET failed',
                status=http_status,
            )
        )
        assert (
            audit_statuses(hosted_policy, github_responses)[
                'private-vulnerability-reporting'
            ]
            == 'inaccessible'
        )

    @pytest.mark.parametrize(
        ('enabled', 'error', 'expires', 'expected'),
        [
            (False, '', date(2026, 10, 5), 'excepted'),
            (False, '', date(2026, 10, 4), 'missing'),
            (True, '', date(2026, 10, 6), 'verified'),
            (False, 'denied', date(2026, 10, 6), 'inaccessible'),
        ],
    )
    def test_exceptions(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        enabled: bool,
        error: str,
        expires: date,
        expected: str,
    ) -> None:
        """
        Verify exceptions.

        Distinguish approved drift, expired exceptions, and unavailable
        evidence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        enabled : bool
            Whether the optional rule is enabled.
        error : str
            Error value or exception class injected by the scenario.
        expires : date
            Approval expiry date supplied to the policy.
        expected : str
            Expected result for the selected parameterized scenario.
        """
        github_responses['repos/example/library/private-vulnerability-reporting'] = (
            Response(
                {'enabled': enabled},
                error,
            )
        )
        exception = ExceptionPolicy(
            hosted_policy.name,
            'private-vulnerability-reporting',
            'owner',
            'migration',
            'reviewer',
            'https://example.com/approval',
            expires,
        )
        statuses = audit_statuses(hosted_policy, github_responses, (exception,))
        assert statuses['private-vulnerability-reporting'] == expected
        if expires < date(2026, 10, 5):
            assert statuses['exception:private-vulnerability-reporting'] == 'missing'

    def test_malformed_check_array(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
    ) -> None:
        """
        Reject scalar check contexts as inaccessible protection evidence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        """
        github_responses['repos/example/library/branches/main/protection'] = Response(
            {
                'required_status_checks': {'contexts': 'quality'},
            },
        )
        assert (
            audit_statuses(hosted_policy, github_responses)['branch:main:check:quality']
            == 'inaccessible'
        )

    @pytest.mark.parametrize(
        ('suffix', 'data', 'check', 'status'),
        [
            (
                '/private-vulnerability-reporting',
                {'enabled': False},
                'private-vulnerability-reporting',
                'missing',
            ),
            (
                '/private-vulnerability-reporting',
                {},
                'private-vulnerability-reporting',
                'inaccessible',
            ),
            (
                '/private-vulnerability-reporting',
                {'enabled': 1},
                'private-vulnerability-reporting',
                'inaccessible',
            ),
            ('/labels?per_page=100', [], 'label:bug', 'missing'),
            ('/labels?per_page=100', [{}], 'label:bug', 'inaccessible'),
            (
                '/git/trees/main?recursive=1',
                {'truncated': False, 'tree': []},
                'codeowners',
                'missing',
            ),
            (
                '/git/trees/main?recursive=1',
                {'truncated': True, 'tree': []},
                'codeowners',
                'inaccessible',
            ),
            ('/codeowners/errors?ref=main', {'errors': [{}]}, 'codeowners', 'missing'),
            ('/codeowners/errors?ref=main', {}, 'codeowners', 'inaccessible'),
            (
                '/branches/main',
                {'protected': False},
                'branch:main:protected',
                'missing',
            ),
            ('/branches/main/protection', {}, 'branch:main:check:quality', 'missing'),
            (
                '/rules/branches/main?per_page=100',
                [{}],
                'branch:main:check:quality',
                'inaccessible',
            ),
        ],
    )
    def test_observations(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        suffix: str,
        data: object,
        check: str,
        status: str,
    ) -> None:
        """
        Distinguish missing policy from malformed or incomplete API evidence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        suffix : str
            Suffix appended to the version or syntax input.
        data : object
            Input payload supplied to the operation.
        check : str
            Check identity used in policy selection or hosted evidence.
        status : str
            Expected CLI exit status or hosted response state.
        """
        github_responses['repos/example/library' + suffix] = Response(data)
        assert audit_statuses(hosted_policy, github_responses)[check] == status

    def test_omitted_security(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
    ) -> None:
        """
        Treat an omitted security field as inaccessible evidence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        """
        github_responses['repos/example/library'] = Response({'default_branch': 'main'})
        assert (
            audit_statuses(hosted_policy, github_responses)['secret-scanning']
            == 'inaccessible'
        )

    def test_repository_inaccessible(
        self,
        hosted_policy: RepositoryPolicy,
    ) -> None:
        """
        Report every configured expectation when repository access fails.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        """
        result = audit(
            HostedConfig((hosted_policy,), ()),
            lambda path, pages: Response(error='404'),
        )
        assert result.failed
        assert [(item.check, item.status) for item in result.findings] == [
            (check, 'inaccessible') for check in sorted(HOSTED_CHECKS)
        ]

    def test_rules_and_legacy_union(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
    ) -> None:
        """
        Accept effective-rule evidence when legacy protection is absent.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        """
        github_responses['repos/example/library/branches/main/protection'] = Response(
            'Branch not protected',
            '404',
            404,
        )
        github_responses['repos/example/library/rules/branches/main?per_page=100'] = (
            Response(
                [
                    {
                        'type': 'required_status_checks',
                        'parameters': {
                            'required_status_checks': [
                                {'context': 'quality', 'integration_id': 123},
                            ],
                        },
                    },
                ],
            )
        )
        assert (
            audit_statuses(hosted_policy, github_responses)['branch:main:check:quality']
            == 'verified'
        )

    def test_unknown_legacy_absence(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
    ) -> None:
        """
        Keep an ambiguous legacy 404 distinct from confirmed absence.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        """
        github_responses['repos/example/library/branches/main/protection'] = Response(
            error='404',
            status=404,
        )
        assert (
            audit_statuses(hosted_policy, github_responses)['branch:main:check:quality']
            == 'inaccessible'
        )

    def test_verified(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
    ) -> None:
        """
        Verify every expectation against complete deterministic observations.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        """
        before = deepcopy(github_responses)
        assert audit_statuses(hosted_policy, github_responses) == {
            check: 'verified' for check in HOSTED_CHECKS
        }
        assert github_responses == before


# !SECTION
