"""
:mod:`tests.unit.checks.test_u_hosted_exceptions` module.

Unit tests for :mod:`popo.checks.hosted`.

Notes
-----
Test repository-scoped approvals and ordered expiry findings.

Exercise unavailable evidence separately from confirmed missing settings.
"""

from copy import deepcopy
from datetime import date

import pytest

from popo.checks.hosted import Response, audit
from popo.config.hosted import ExceptionPolicy, HostedConfig, RepositoryPolicy
from tests.support.hosted import HOSTED_CHECKS, audit_statuses

# SECTION: TESTS


class TestHostedExceptionScopes:
    """Cover approval expiry, evidence status, and repository/check scopes."""

    @pytest.mark.parametrize(
        'enabled,error,status',
        (
            (False, '', 'missing'),
            (True, '', 'verified'),
            (False, 'denied', 'inaccessible'),
            (True, 'denied', 'inaccessible'),
        ),
    )
    @pytest.mark.parametrize(
        'expires,expired',
        (
            (date(2026, 10, 4), True),
            (date(2026, 10, 5), False),
            (date(2026, 10, 6), False),
        ),
        ids=('expired', 'expires-today', 'future'),
    )
    def test_approval_preserves_evidence_status(
        self,
        hosted_policy: RepositoryPolicy,
        github_responses: dict[str, Response],
        enabled: bool,
        error: str,
        status: str,
        expires: date,
        expired: bool,
    ) -> None:
        """
        Distinguish approved drift, expired approvals, and unavailable
        evidence.

        Only confirmed missing settings can be excepted. The expiry date is
        inclusive; expired approvals add a failure even for corrected settings
        or inaccessible evidence. Preserve policy, response, and approval data.

        Parameters
        ----------
        hosted_policy : RepositoryPolicy
            Consumer-owned repository expectations for the audit.
        github_responses : dict[str, Response]
            Isolated endpoint-to-response mapping; no network is used.
        enabled : bool
            Observed private vulnerability reporting setting.
        error : str
            Adapter failure text, or empty for successful API evidence.
        status : str
            Independent evidence status before applying the approval.
        expires : datetime.date
            Approval expiry compared against the fixed 2026-10-05 audit date.
        expired : bool
            Whether the approval expired before that audit date.
        """
        check = 'private-vulnerability-reporting'
        github_responses[f'repos/example/library/{check}'] = Response(
            {'enabled': enabled},
            error,
        )
        exception = ExceptionPolicy(
            hosted_policy.name,
            check,
            'owner',
            'migration',
            'reviewer',
            'https://example.com/approval',
            expires,
        )
        before = deepcopy((hosted_policy, github_responses, exception))
        expected = dict.fromkeys(HOSTED_CHECKS, 'verified')
        expected[check] = 'excepted' if status == 'missing' and not expired else status
        if expired:
            expected[f'exception:{check}'] = 'missing'
        assert audit_statuses(hosted_policy, github_responses, (exception,)) == expected
        assert (hosted_policy, github_responses, exception) == before

    @pytest.mark.parametrize('repository', ('owner/one', 'owner/two'))
    @pytest.mark.parametrize('expired', (False, True))
    def test_independent_repositories_and_expiry_order(
        self,
        repository: str,
        expired: bool,
    ) -> None:
        """
        Keep repository scopes separate and expiry findings last.

        The isolated adapter returns empty arrays for paginated endpoints and
        empty mappings otherwise, without accessing the network.

        Parameters
        ----------
        repository : str
            Repository identity used in hosted policy or evidence.
        expired : bool
            Whether the approval has passed its inclusive expiry date.
        """
        policies = tuple(
            RepositoryPolicy(name, {}, ('bug',), False, {})
            for name in ('owner/one', 'owner/two')
        )
        exception = ExceptionPolicy(
            repository,
            'label:bug',
            'team',
            'reviewed',
            'reviewer',
            'https://example.com/review',
            date(2026, 10, 4) if expired else date(2026, 10, 5),
        )

        result = audit(
            HostedConfig(policies, (exception,)),
            lambda endpoint, paginate: Response([] if paginate else {}),
            today=date(2026, 10, 5),
        )
        expected = [
            (
                policy.name,
                'label:bug',
                'excepted' if policy.name == repository and not expired else 'missing',
            )
            for policy in policies
        ]
        if expired:
            expected.append((repository, 'exception:label:bug', 'missing'))
        assert [
            (item.repository, item.check, item.status) for item in result.findings
        ] == expected
        assert [item.evidence for item in result.findings] == [
            f'https://api.github.com/repos/{policy.name}/labels?per_page=100'
            for policy in policies
        ] + ([exception.approval] if expired else [])


# !SECTION
