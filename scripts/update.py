#!/usr/bin/env python3
"""Pin the OpenTubeX app to a published OpenTubeX release.

Usage: update.py [TAG]

Without a tag, the latest stable release is used. Nightly tags are ignored.
The web image is published by a separate job of the release workflow, so this
waits for it to appear.
"""

import json
from pathlib import Path
import re
import subprocess
import sys
import time


APP = Path(__file__).resolve().parents[1] / "opentubex-web"
COMPOSE = APP / "docker-compose.yml"
MANIFEST = APP / "umbrel-app.yml"
IMAGE = "ghcr.io/opentubex/opentubex-web"
RELEASES = "https://github.com/OpenTubeX/OpenTubeX/releases/tag/"
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)(-beta|-nightly-(\d+))?")
IMAGE_LINE = re.compile(rf"^([ \t]+image: ){re.escape(IMAGE)}:\S+$", re.MULTILINE)
VERSION_LINE = re.compile(r'^version: "([^"]+)"$', re.MULTILINE)
# The key's line plus any indented or blank continuation lines of a block scalar.
RELEASE_NOTES = re.compile(r"^releaseNotes:.*\n(?:(?:[ \t].*)?\n)*?(?=\S)", re.MULTILINE)
INDEX_TYPES = {
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}
PLATFORMS = {"linux/amd64", "linux/arm64"}


def version_key(version):
    match = TAG.fullmatch(f"v{version}")
    if match is None:
        raise ValueError(f"Unexpected version: {version}")
    major, minor, patch, suffix, nightly = match.groups()
    # Betas precede the final release. Nightlies follow the release they are numbered after.
    rank = (2, int(nightly)) if nightly else (0, 0) if suffix else (1, 0)
    return (int(major), int(minor), int(patch), *rank)


def release_version(release):
    """Return the image version of a stable release, or None for a nightly."""
    tag = release["tagName"]
    match = TAG.fullmatch(tag)
    if release["isDraft"] or match is None:
        raise ValueError(f"Unexpected release tag: {tag}")
    is_nightly = match[5] is not None
    if release["isPrerelease"] != is_nightly:
        raise ValueError(f"Release type does not match tag: {tag}")
    return None if is_nightly else tag[1:]


def index_digest(manifest):
    """Return the digest of a multi-arch index that covers amd64 and arm64."""
    digest = manifest.get("digest") or ""
    if manifest.get("mediaType") not in INDEX_TYPES:
        raise ValueError(f"Not a multi-platform image index: {manifest.get('mediaType')}")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError(f"Unexpected image digest: {digest}")
    platforms = {
        f"{entry['platform']['os']}/{entry['platform']['architecture']}"
        for entry in manifest.get("manifests", []) if "platform" in entry
    }
    missing = PLATFORMS - platforms
    if missing:
        raise ValueError(f"Image is missing platforms: {', '.join(sorted(missing))}")
    return digest


def inspect(reference):
    result = subprocess.run(
        ["docker", "buildx", "imagetools", "inspect", reference, "--format", "{{json .Manifest}}"],
        capture_output=True, text=True,
    )
    return json.loads(result.stdout) if result.returncode == 0 else None


def wait_for_digest(reference, timeout=30 * 60, interval=30, inspect=inspect, sleep=time.sleep):
    for attempt in range(timeout // interval + 1):
        manifest = inspect(reference)
        if manifest is not None:
            return index_digest(manifest)
        if attempt * interval < timeout:
            print(f"Waiting for {reference}", flush=True)
            sleep(interval)
    raise TimeoutError(f"{reference} was not published within {timeout // 60} minutes")


def check_version(manifest, version):
    """Return the app's current version, refusing to go back to an older release."""
    match = VERSION_LINE.search(manifest)
    if match is None:
        raise ValueError("App version is missing")
    if version_key(version) < version_key(match[1]):
        raise ValueError(f"Refusing to downgrade the app from {match[1]} to {version}")
    return match[1]


def replace_once(pattern, replacement, source, name):
    updated, count = pattern.subn(replacement, source)
    if count != 1:
        raise ValueError(f"Expected exactly one {name}")
    return updated


def update(compose, manifest, version, digest):
    """Return the compose file and manifest pinned to the release's image."""
    current = check_version(manifest, version)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError(f"Unexpected image digest: {digest}")

    compose = replace_once(IMAGE_LINE, lambda line: f"{line[1]}{IMAGE}:{version}@{digest}", compose, "web image")
    if version != current:
        manifest = replace_once(VERSION_LINE, lambda _: f'version: "{version}"', manifest, "version")
        manifest = replace_once(
            RELEASE_NOTES,
            lambda _: f"releaseNotes: >-\n  Full release notes can be found at {RELEASES}v{version}\n",
            manifest, "releaseNotes",
        )
    return compose, manifest


def main(args):
    result = subprocess.run(
        ["gh", "release", "view", *args[:1], "--repo", "OpenTubeX/OpenTubeX",
         "--json", "tagName,isDraft,isPrerelease"],
        check=True, capture_output=True, text=True,
    )
    release = json.loads(result.stdout)
    version = release_version(release)
    if version is None:
        print(f"Ignoring nightly release {release['tagName']}")
        return

    compose, manifest = COMPOSE.read_text(), MANIFEST.read_text()
    # Fail before waiting for the image of an older release.
    check_version(manifest, version)
    digest = wait_for_digest(f"{IMAGE}:{version}")
    updated = update(compose, manifest, version, digest)
    if updated == (compose, manifest):
        print(f"opentubex-web is current at {version}")
        return
    COMPOSE.write_text(updated[0])
    MANIFEST.write_text(updated[1])
    print(f"Updated opentubex-web to {version} ({digest})")


if __name__ == "__main__":
    main(sys.argv[1:])
