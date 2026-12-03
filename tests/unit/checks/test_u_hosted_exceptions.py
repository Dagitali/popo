"""
:mod:`tests.unit.checks.test_u_hosted_exceptions` module.

Test repository-scoped approvals and ordered expiry findings.

Maintainer Notes
----------------
Exercise unavailable evidence separately from confirmed missing settings.
"""

from datetime import date

import pytest

from popo.checks.hosted import Response, audit
from popo.config.hosted import ExceptionPolicy, HostedConfig, RepositoryPolicy

# SECTION: TESTS


class TestHostedExceptionScopes:
    """Keep approval matching indexed by repository as well as check ID."""

    @pytest.mark.parametrize('repository', ['owner/one', 'owner/two'])
    @pytest.mark.parametrize('expired', [False, True])
    def test_independent_repositories_and_expiry_order(
        self,
        repository: str,
        expired: bool,
    ) -> None:
        """
        Keep repository scopes separate and expiry findings last.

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

        def get(
            endpoint: str,
            paginate: bool,
        ) -> Response:
            """
            Return empty API evidence without network access.

            Return empty paginated or mapping evidence without accessing the
            network.

            Parameters
            ----------
            endpoint : str
                GitHub API endpoint requested by the audit.
            paginate : bool
                Whether the fetcher requests paginated array evidence.

            Returns
            -------
            Response
                Empty array evidence for pagination, or empty mapping evidence
                otherwise.
            """
            return Response([] if paginate else {})

        result = audit(
            HostedConfig(policies, (exception,)),
            get,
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
