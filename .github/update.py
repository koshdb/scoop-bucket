"""Refresh one Kosh channel using the stable GitHub release and its checksum list."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


def version(value):
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", value):
        raise ValueError("Expected a stable release number")
    return tuple(map(int, value.split(".")))


def gh(*args):
    return subprocess.check_output(["gh", *args, "--repo", "koshdb/kosh"], timeout=60)


def update(release, checksums, file):
    tag = release["tagName"]
    if not tag.startswith("v") or release["isDraft"] or release["isPrerelease"]:
        raise ValueError("Expected a published stable release")
    number = tag[1:]
    target = version(number)
    assets = {item["name"]: item["digest"] for item in release["assets"]}
    if (len(assets) != len(release["assets"]) or
            assets["SHA256SUMS.txt"] != "sha256:" + sha256(checksums).hexdigest()):
        raise ValueError("Invalid checksum list")
    hashes = {}
    for line in checksums.decode("ascii").splitlines():
        digest, name = line.split()
        if (not re.fullmatch("[a-f0-9]{64}", digest) or name in hashes or
                assets[name] != "sha256:" + digest):
            raise ValueError("Invalid release digest")
        hashes[name] = digest
    original = file.read_text()
    if file.suffix == ".rb":
        previous = re.findall(r'^  version "([^"]+)"$', original, re.M)
        if len(previous) != 1:
            raise ValueError("Unexpected cask structure")
        old = previous[0]
        digest = hashes[f"Kosh-{number}-universal.dmg"]
        text = original.replace(f'version "{old}"', f'version "{number}"')
        text, count = re.subn(r'^  sha256 "[a-f0-9]{64}"$', f'  sha256 "{digest}"', text, flags=re.M)
        if count != 1:
            raise ValueError("Unexpected cask digest")
    else:
        manifest = json.loads(original)
        old = manifest["version"]
        manifest["version"] = number
        for architecture, cpu in [("64bit", "x86_64"), ("arm64", "aarch64")]:
            name = f"Kosh-{number}-{cpu}-windows.zip"
            entry = manifest["architecture"][architecture]
            entry["url"] = f"https://github.com/koshdb/kosh/releases/download/{tag}/{name}"
            entry["hash"] = hashes[name]
        if version(old) == target and manifest == json.loads(original):
            return
        text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if text != original:
        if target <= version(old):
            raise ValueError("Refusing downgrade or replacement of existing release")
        file.write_text(text)


if __name__ == "__main__":
    info = json.loads(gh("release", "view", "--json", "tagName,isDraft,isPrerelease,assets"))
    version(info["tagName"].removeprefix("v"))
    sums = gh("release", "download", info["tagName"], "-p", "SHA256SUMS.txt", "-O", "-")
    update(info, sums, Path(sys.argv[1]))
    print("Verified", info["tagName"])
