# Copyright 2026 dparv
# See LICENSE file for licensing details.
#
# To learn more about testing, see https://documentation.ubuntu.com/ops/latest/explanation/testing/

import pytest
from ops import testing

from charm import ForgejoRunnerCharmCharm


def mock_get_version():
    """Get a mock version string without executing the workload code."""
    return "1.0.0"


def test_start(monkeypatch: pytest.MonkeyPatch):
    """Test that the charm has the correct state after handling the start event."""
    # Arrange:
    ctx = testing.Context(ForgejoRunnerCharmCharm)
    monkeypatch.setattr("charm.forgejo_runner.get_version", mock_get_version)
    # Act:
    state_out = ctx.run(ctx.on.start(), testing.State())
    # Assert:
    assert state_out.workload_version is not None
    assert state_out.unit_status == testing.BlockedStatus(
        "forgejo-runner service not running; run 'register-runner' action to register the runner"
    )


def test_config_changed_proxy(monkeypatch: pytest.MonkeyPatch):
    """Test that proxy config options are passed to update_proxy."""
    update_proxy_calls = []
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: update_proxy_calls.append((http, https, no_proxy)),
    )

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state = testing.State(
        config={
            "proxy-http": "http://proxy.example.com:3128",
            "proxy-https": "http://proxy.example.com:3128",
            "proxy-no-proxy": "localhost,127.0.0.1",
        }
    )
    ctx.run(ctx.on.config_changed(), state)

    assert update_proxy_calls == [
        ("http://proxy.example.com:3128", "http://proxy.example.com:3128", "localhost,127.0.0.1")
    ]


def test_config_changed_proxy_empty(monkeypatch: pytest.MonkeyPatch):
    """Test that empty proxy config passes None values to update_proxy."""
    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    update_proxy_calls = []
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: update_proxy_calls.append((http, https, no_proxy)),
    )

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    ctx.run(ctx.on.config_changed(), testing.State())

    assert update_proxy_calls == [(None, None, None)]


def test_config_changed_proxy_failure_sets_blocked(monkeypatch: pytest.MonkeyPatch):
    """Test that a failure in update_proxy sets BlockedStatus."""
    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: (_ for _ in ()).throw(Exception("snap error")),
    )

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state_out = ctx.run(ctx.on.config_changed(), testing.State())

    assert isinstance(state_out.unit_status, testing.BlockedStatus)
    assert "failed to set proxy config" in state_out.unit_status.message
