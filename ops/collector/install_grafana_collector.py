"""Install the pinned official collector on Linux/Windows; verify its published asset digest."""
import hashlib
import json
import os
import platform
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

VERSION = "0.167.0"
HERE = Path(__file__).resolve().parent


def main():
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system not in ("linux", "windows") or machine not in ("amd64", "x86_64", "arm64", "aarch64"):
        raise SystemExit("This installer supports Linux/Windows amd64 and arm64.")
    arch = "amd64" if machine in ("amd64", "x86_64") else "arm64"
    name = f"otelcol-contrib_{VERSION}_{system}_{arch}.tar.gz"
    endpoint = f"https://api.github.com/repos/open-telemetry/opentelemetry-collector-releases/releases/tags/v{VERSION}"
    with urllib.request.urlopen(endpoint, timeout=30) as response:
        assets = json.load(response)["assets"]
    asset = next(a for a in assets if a["name"] == name)
    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise RuntimeError("Official release metadata has no SHA256 digest; refusing installation.")
    binary = "otelcol-contrib.exe" if system == "windows" else "otelcol-contrib"
    with tempfile.TemporaryDirectory(prefix="omni-collector-") as temp:
        archive = Path(temp) / name
        with urllib.request.urlopen(asset["browser_download_url"], timeout=120) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        with archive.open("rb") as downloaded:
            actual = hashlib.file_digest(downloaded, "sha256").hexdigest()
        if actual != digest.removeprefix("sha256:"):
            raise RuntimeError("Collector archive checksum mismatch.")
        with tarfile.open(archive, "r:gz") as tar:
            member = next(m for m in tar.getmembers() if Path(m.name).name == binary and m.isfile())
            pending = HERE / (binary + ".pending")
            with tar.extractfile(member) as src, pending.open("wb") as out:
                shutil.copyfileobj(src, out)
        pending.chmod(0o755)
        os.replace(pending, HERE / binary)
    print(f"Installed official otelcol-contrib {VERSION}; SHA256 verified.")


if __name__ == "__main__":
    main()
