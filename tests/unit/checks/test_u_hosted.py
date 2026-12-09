"""
:mod:`tests.unit.checks.test_u_hosted` module.

Unit tests for :mod:`popo.checks.hosted`.

Notes
-----
Test hosted observations without network access or credentials.

Exercise unavailable evidence separately from confirmed missing settings.
"""

from copy import deepcopy

import pytest

from popo.checks.hosted import Response, audit
from popo.config.hosted import HostedConfig, RepositoryPolicy
from tests.support.hosted import HOSTED_CHECKS, audit_statuses

# SECTION: TESTS


class TestHostedObservations:
    """Distinguish unavailable API evidence from confirmed policy drift."""

    @pytest.mark.parametrize(
        'suffix,response,overrides',
        (
            *(
                pytest.param(
                    '/private-vulnerability-reporting',
                    Response(error='GET failed', status=http_status),
                    {'private-vulnerability-reporting': 'inaccessible'},
                    id=f'access-{http_status}',
                )
                for http_status in (401, 403, 404, 429, 500, None)
            ),
            (
                '/private-vulnerability-reporting',
                Response({'enabled': False}),
                {'private-vulnerability-reporting': 'missing'},
            ),
            (
                '/private-vulnerability-reporting',
                Response({}),
                {'private-vulnerability-reporting': 'inaccessible'},
            ),
            (
                '/private-vulnerability-reporting',
                Response({'enabled': 1}),
                {'private-vulnerability-reporting': 'inaccessible'},
            ),
            ('/labels?per_page=100', Response([]), {'label:bug': 'missing'}),
            ('/labels?per_page=100', Response([{}]), {'label:bug': 'inaccessible'}),
            (
                '/git/trees/main?recursive=1',
                Response({'truncated': False, 'tree': []}),
                {'codeowners': 'missing'},
            ),
            (
                '/git/trees/main?recursive=1',
                Response({'truncated': True, 'tree': []}),
                {'codeowners': 'inaccessible'},
            ),
            (
                '/codeowners/errors?ref=main',
                Response({'errors': [{}]}),
                {'codeowners': 'missing'},
            ),
            (
                '/codeowners/errors?ref=main',
                Response({}),
                {'codeowners': 'inaccessible'},
            ),
            (
                '/branches/main',
                Response({'protected': False}),
                {
                    'branch:main:protected': 'missing',
                    'branch:main:check:quality': 'missing',
                },
            ),
            (
                '/branches/main/protection',
                Response({}),
                {'branch:main:check:quality': 'missing'},
            ),
            (
                '/rules/branches/main?per_page=100',
                Response([{}]),
                {'branch:main:check:quality': 'inaccessible'},
            ),
            (
                '/branches/main/protection',
                Response({'required_status_checks': {'contexts': 'quality'}}),
                {'branch:main:check:quality': 'inaccessible'},
            ),
            (
                '',
                Response({'default_branch': 'main'}),
                {
                    'secret-scanning': 'inaccessible',
                    'secret-scanning-push-protection': 'inaccessible',
                },
            ),
            (
                '/branches/main/protection',
                Response(error='404', status=404),
                {'branch:main:check:quality': 'inaccessible'},
            ),
        ),
    )
    def test_observations(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        suffix: str,
        response: Response,
        overrides: dict[str, str],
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
            API endpoint suffix relative to the representative repository.
        response : Response
            Missing, malformed, incomplete, or unavailable API evidence.
        overrides : dict[str, str]
            Complete deviations from otherwise verified policy findings.

        Notes
        -----
        Reject scalar check contexts and omitted security fields as
        inaccessible evidence. An ambiguous legacy 404 remains distinct from
        confirmed absence. Failed security requests stay inaccessible for
        every observed HTTP status, including an unavailable status. Preserve
        the policy and response object graphs.
        """
        github_responses['repos/example/library' + suffix] = response
        before = deepcopy((hosted_policy, github_responses))
        assert audit_statuses(hosted_policy, github_responses) == {
            **dict.fromkeys(HOSTED_CHECKS, 'verified'),
            **overrides,
        }
        assert (hosted_policy, github_responses) == before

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
