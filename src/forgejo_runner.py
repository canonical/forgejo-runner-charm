# Copyright 2026 dparv
# See LICENSE file for licensing details.

"""Functions for managing and interacting with the workload.

The intention is that this module could be used outside the context of a charm.
"""

import base64
import logging
import subprocess
from pathlib import Path

from charms.operator_libs_linux.v1.systemd import service_running
from charms.operator_libs_linux.v2 import snap

logger = logging.getLogger(__name__)

SYSTEMD_SERVICE = "snap.forgejo-runner-vm.forgejo-runner.service"
CA_CERT_PATH = Path("/usr/local/share/ca-certificates/trusted_ca.crt")


def _get_runner_snap() -> snap.Snap:
    cache = snap.SnapCache()
    return cache["forgejo-runner-vm"]


def install() -> None:
    """Install the forgejo-runner snap and connect to docker intrefaces."""
    runner = _get_runner_snap()
    runner.ensure(snap.SnapState.Latest, channel="edge")
    runner.connect(plug="docker", service="docker", slot="docker-daemon")
    runner.connect(plug="docker-executables", service="docker", slot="docker-executables")


def get_version() -> str | None:
    """Get the running version of the workload."""
    try:
        runner = _get_runner_snap()
        if runner.present and runner.version:
            # Keep the previous behaviour: return without a leading "v".
            return runner.version.lstrip("v")
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to get forgejo-runner version: {e}")
    except snap.Error as e:
        logger.error(f"Failed to query forgejo-runner snap: {e}")

    # Fallback: call the workload binary directly (the snap library may not have version
    # populated, depending on snapd response).
    try:
        result = subprocess.run(
            ["/snap/forgejo-runner-vm/current/bin/forgejo-runner", "--version"],
            check=True,
            capture_output=True,
            text=True,
        )
        version = result.stdout.strip()
        version = version.replace("forgejo-runner version v", "")
        return version
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to get forgejo-runner version from binary: {e}")
    return None


def register_runner(params) -> bool:
    """Register the runner to a forgejo instance."""
    host = params["host"]
    secret = params["secret"]
    runner = _get_runner_snap()
    runner.set({"host": host, "secret": secret})
    return is_service_running()


def is_service_running() -> bool:
    """Check if the forgejo-runner service has failed."""
    return service_running(SYSTEMD_SERVICE)


def get_host() -> str:
    """Get the configured host for the runner."""
    runner = _get_runner_snap()
    return runner.get("host")


def update_proxy(
    proxy_http: str | None, proxy_https: str | None, proxy_no_proxy: str | None
) -> None:
    """Configure proxy settings on the forgejo-runner snap.

    Args:
        proxy_http: HTTP proxy URL, or None/empty to clear.
        proxy_https: HTTPS proxy URL, or None/empty to clear.
        proxy_no_proxy: Comma-separated no-proxy list, or None/empty to clear.
    """
    runner = _get_runner_snap()
    runner.set(
        {
            "proxy.http": proxy_http or "",
            "proxy.https": proxy_https or "",
            "proxy.no-proxy": proxy_no_proxy or "",
        }
    )


def update_tls_ca(tls_ca_b64: str | None) -> None:
    """Install or remove a trusted CA certificate from the system store.

    Args:
        tls_ca_b64: Base64-encoded PEM certificate(s), or None/empty to remove.
    """
    if tls_ca_b64:
        try:
            cert_data = base64.b64decode(tls_ca_b64)
        except Exception as e:
            raise ValueError(f"tls-ca is not valid base64: {e}") from e
        CA_CERT_PATH.parent.mkdir(parents=True, exist_ok=True)
        CA_CERT_PATH.write_bytes(cert_data)
        logger.info("Wrote CA certificate to %s", CA_CERT_PATH)
    else:
        if CA_CERT_PATH.exists():
            CA_CERT_PATH.unlink()
            logger.info("Removed CA certificate %s", CA_CERT_PATH)
        else:
            return  # Nothing to do; skip update-ca-certificates.

    subprocess.run(["update-ca-certificates"], check=True)
