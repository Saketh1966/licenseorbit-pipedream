"""Native Pipedream Python component step executing reclaim/downgrade webhook."""

import os
import urllib.request


def handler(pd: "pipedream"):  # noqa: F821
    """Invoke LicenseOrbit health verification cleanly inside Pipedream workflow."""
    base_url = os.environ.get("LICENSEORBIT_API_URL", "http://licenseorbit-api:8000")
    req = urllib.request.Request(f"{base_url}/health", method="GET")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return {"status_code": resp.status}
