# Copyright 2026 dparv
# See LICENSE file for licensing details.

from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def mock_snap_lib(monkeypatch):
    """Stub out the snap library so tests don't need snapd."""
    snap_mod = MagicMock()
    monkeypatch.setattr("forgejo_runner.snap", snap_mod)
    return snap_mod


def test_docker_proxy_writes_drop_in(tmp_path, monkeypatch):
    """Proxy env vars are written to the systemd drop-in file."""
    import forgejo_runner

    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_DIR", tmp_path)
    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_FILE", tmp_path / "http-proxy.conf")

    with patch("subprocess.run") as mock_run:
        forgejo_runner._update_docker_proxy(
            "http://proxy.example.com:3128",
            "http://proxy.example.com:3128",
            "localhost,10.0.0.0/8",
        )

    content = (tmp_path / "http-proxy.conf").read_text()
    assert "[Service]" in content
    assert 'Environment="HTTP_PROXY=http://proxy.example.com:3128"' in content
    assert 'Environment="http_proxy=http://proxy.example.com:3128"' in content
    assert 'Environment="HTTPS_PROXY=http://proxy.example.com:3128"' in content
    assert 'Environment="https_proxy=http://proxy.example.com:3128"' in content
    assert 'Environment="NO_PROXY=localhost,10.0.0.0/8"' in content
    assert 'Environment="no_proxy=localhost,10.0.0.0/8"' in content

    calls = [c.args[0] for c in mock_run.call_args_list]
    assert ["systemctl", "daemon-reload"] in calls
    assert ["systemctl", "restart", "snap.docker.dockerd"] in calls


def test_docker_proxy_removes_drop_in_when_cleared(tmp_path, monkeypatch):
    """Drop-in file is removed and docker restarted when proxy is cleared."""
    import forgejo_runner

    proxy_file = tmp_path / "http-proxy.conf"
    proxy_file.write_text('[Service]\nEnvironment="HTTP_PROXY=http://old"\n')

    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_DIR", tmp_path)
    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_FILE", proxy_file)

    with patch("subprocess.run") as mock_run:
        forgejo_runner._update_docker_proxy(None, None, None)

    assert not proxy_file.exists()
    calls = [c.args[0] for c in mock_run.call_args_list]
    assert ["systemctl", "daemon-reload"] in calls
    assert ["systemctl", "restart", "snap.docker.dockerd"] in calls


def test_docker_proxy_noop_when_no_proxy_and_no_file(tmp_path, monkeypatch):
    """No systemctl calls when proxy is empty and no drop-in exists."""
    import forgejo_runner

    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_DIR", tmp_path)
    monkeypatch.setattr(forgejo_runner, "_DOCKER_PROXY_FILE", tmp_path / "http-proxy.conf")

    with patch("subprocess.run") as mock_run:
        forgejo_runner._update_docker_proxy(None, None, None)

    mock_run.assert_not_called()
