"""
:mod:`tests.support.hosted` module.

Shared test support for hosted scenarios.

Notes
-----
Function-scoped hosted-policy and API evidence fixtures shared across layers,
plus shared single-repository status assertions.

Keep each consumer's mutable observations isolated; never contact GitHub.
"""

from datetime import date

import pytest

from popo.checks.hosted import Response, audit
from popo.config.hosted import ExceptionPolicy, HostedConfig, RepositoryPolicy

# SECTION: CONSTANTS


# Independent expected identities for the representative hosted_policy fixture.
HOSTED_CHECKS = (
    'private-vulnerability-reporting',
    'secret-scanning',
    'secret-scanning-push-protection',
    'label:bug',
    'codeowners',
    'branch:main:protected',
    'branch:main:check:quality',
)


# !SECTION


# SECTION: FUNCTIONS


def audit_statuses(
    hosted_policy: RepositoryPolicy,
    github_responses: dict[str, Response],
    exceptions: tuple[ExceptionPolicy, ...] = (),
) -> dict[str, str]:
    """
    Return check statuses from deterministic API fixtures.

    Parameters
    ----------
    hosted_policy : RepositoryPolicy
        Consumer-owned repository expectations for the audit.
    github_responses : dict[str, Response]
        Isolated endpoint-to-response mapping; no network is used.
    exceptions : tuple[ExceptionPolicy, ...]
        Exception evidence or policy selected for the scenario.

    Returns
    -------
    dict[str, str]
        Observed finding statuses indexed by check identity.

    Raises
    ------
    AssertionError
        The single-repository audit returns duplicate finding identities.
    KeyError
        The audit requests an endpoint missing from the in-memory responses.
    """
    result = audit(
        HostedConfig((hosted_policy,), exceptions),
        lambda endpoint, paginate: github_responses[endpoint],
        today=date(2026, 10, 5),
    )
    checks = [item.check for item in result.findings]
    assert len(checks) == len(set(checks)), 'duplicate audit findings'
    return {item.check: item.status for item in result.findings}


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='github_responses')
def github_responses_fixture() -> dict[str, Response]:
    """
    Return complete, successful API evidence for the policy.

    Returns
    -------
    dict[str, Response]
        Fresh successful endpoint responses matching the representative policy.
    """
    base = 'repos/example/library'
    return {
        base: Response(
            {
                'default_branch': 'main',
                'security_and_analysis': {
                    'secret_scanning': {'status': 'enabled'},
                    'secret_scanning_push_protection': {'status': 'enabled'},
                },
            },
        ),
        base + '/private-vulnerability-reporting': Response({'enabled': True}),
        base + '/labels?per_page=100': Response([{'name': 'bug'}]),
        base + '/git/trees/main?recursive=1': Response(
            {
                'truncated': False,
                'tree': [{'path': '.github/CODEOWNERS', 'type': 'blob'}],
            },
        ),
        base + '/codeowners/errors?ref=main': Response({'errors': []}),
        base + '/branches/main': Response({'protected': True}),
        base + '/branches/main/protection': Response(
            {
                'required_status_checks': {'contexts': ['quality'], 'checks': []},
            },
        ),
        base + '/rules/branches/main?per_page=100': Response([]),
    }


@pytest.fixture(name='hosted_exception_config')
def hosted_exception_config_fixture() -> str:
    """
    Return an explicit valid policy and approval attestation.

    Returns
    -------
    str
        TOML containing the representative policy and explicit expiring
        approval.
    """
    return """
[[tool.popo.hosted.repositories]]
name = "example/library"
labels = ["bug"]
[[tool.popo.hosted.exceptions]]
repository = "example/library"
check = "label:bug"
owner = "owner"
reason = "Migration"
approved-by = "reviewer"
approval = "https://example.com/review"
expires = "2026-10-31"
"""


@pytest.fixture(name='hosted_policy')
def hosted_policy_fixture() -> RepositoryPolicy:
    """
    Return a representative consumer-owned inventory.

    Returns
    -------
    RepositoryPolicy
        Fresh repository expectations for security, labels, ownership and
        checks.
    """
    return RepositoryPolicy(
        'example/library',
        {
            'private-vulnerability-reporting': True,
            'secret-scanning': True,
            'secret-scanning-push-protection': True,
        },
        ('bug',),
        True,
        {'main': ('quality',)},
    )


# !SECTION
