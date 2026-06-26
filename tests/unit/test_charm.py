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


def test_config_changed_proxy_enabled_with_env_vars(monkeypatch: pytest.MonkeyPatch):
    """Test that proxy settings are applied when web-proxy-enable=true and env vars are set."""
    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    update_proxy_calls = []
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: update_proxy_calls.append((http, https, no_proxy)),
    )
    monkeypatch.setenv("JUJU_CHARM_HTTP_PROXY", "http://model-proxy.example.com:3128")
    monkeypatch.setenv("JUJU_CHARM_HTTPS_PROXY", "http://model-proxy.example.com:3128")
    monkeypatch.setenv("JUJU_CHARM_NO_PROXY", "localhost")

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state = testing.State(config={"web-proxy-enable": True})
    ctx.run(ctx.on.config_changed(), state)

    assert update_proxy_calls == [
        ("http://model-proxy.example.com:3128", "http://model-proxy.example.com:3128", "localhost")
    ]


def test_config_changed_proxy_disabled_ignores_env_vars(monkeypatch: pytest.MonkeyPatch):
    """Test proxy settings are cleared when web-proxy-enable=false, even if env vars are set."""
    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    update_proxy_calls = []
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: update_proxy_calls.append((http, https, no_proxy)),
    )
    monkeypatch.setenv("JUJU_CHARM_HTTP_PROXY", "http://model-proxy.example.com:3128")
    monkeypatch.setenv("JUJU_CHARM_HTTPS_PROXY", "http://model-proxy.example.com:3128")
    monkeypatch.setenv("JUJU_CHARM_NO_PROXY", "localhost")

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state = testing.State(config={"web-proxy-enable": False})
    ctx.run(ctx.on.config_changed(), state)

    assert update_proxy_calls == [(None, None, None)]


def test_config_changed_proxy_enabled_no_env_vars(monkeypatch: pytest.MonkeyPatch):
    """Test that proxy settings are empty when web-proxy-enable=true but env vars are unset."""
    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    update_proxy_calls = []
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: update_proxy_calls.append((http, https, no_proxy)),
    )
    monkeypatch.delenv("JUJU_CHARM_HTTP_PROXY", raising=False)
    monkeypatch.delenv("JUJU_CHARM_HTTPS_PROXY", raising=False)
    monkeypatch.delenv("JUJU_CHARM_NO_PROXY", raising=False)

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state = testing.State(config={"web-proxy-enable": True})
    ctx.run(ctx.on.config_changed(), state)

    assert update_proxy_calls == [(None, None, None)]


def test_upgrade_charm_installs_snap(monkeypatch: pytest.MonkeyPatch):
    """Test that upgrade-charm calls install() to refresh the snap."""
    install_calls = []
    monkeypatch.setattr("charm.forgejo_runner.install", lambda: install_calls.append(True))

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    ctx.run(ctx.on.upgrade_charm(), testing.State())

    assert install_calls == [True]


def test_config_changed_snap_not_found_is_not_blocked(monkeypatch: pytest.MonkeyPatch):
    """Test that a missing snap during config-changed does not set BlockedStatus."""
    from charms.operator_libs_linux.v2 import snap as snap_lib

    monkeypatch.setattr("charm.forgejo_runner.update_tls_ca", lambda ca: None)
    monkeypatch.setattr(
        "charm.forgejo_runner.update_proxy",
        lambda http, https, no_proxy: (_ for _ in ()).throw(
            snap_lib.SnapNotFoundError("Snap 'forgejo-runner' not found!")
        ),
    )

    ctx = testing.Context(ForgejoRunnerCharmCharm)
    state_out = ctx.run(ctx.on.config_changed(), testing.State())

    # Should NOT be blocked - snap will be installed by install/upgrade-charm.
    assert not isinstance(state_out.unit_status, testing.BlockedStatus)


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
