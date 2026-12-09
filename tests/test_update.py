import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("update", ROOT / "scripts/update.py")
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)

DIGEST = "sha256:" + "a" * 64


def release(tag="v99.0.0-beta", **fields):
    return {"tagName": tag, "isDraft": False, "isPrerelease": "-nightly-" in tag, **fields}


def index(media_type="application/vnd.oci.image.index.v1+json", platforms=("amd64", "arm64")):
    manifests = [{"platform": {"os": "linux", "architecture": arch}} for arch in platforms]
    # Attestations are listed as unknown/unknown entries.
    manifests.append({"platform": {"os": "unknown", "architecture": "unknown"}})
    return {"mediaType": media_type, "digest": DIGEST, "manifests": manifests}


class ReleaseTests(unittest.TestCase):
    def test_stable_release_version(self):
        self.assertEqual(updater.release_version(release()), "99.0.0-beta")
        self.assertEqual(updater.release_version(release("v99.0.0")), "99.0.0")

    def test_ignores_nightly_releases(self):
        self.assertIsNone(updater.release_version(release("v99.0.0-nightly-123")))

    def test_rejects_unpublished_or_mislabeled_releases(self):
        for data in (release(isDraft=True), release(isPrerelease=True),
                     release("v99.0.0-nightly-123", isPrerelease=False), release("99.0.0-beta")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                updater.release_version(data)


class ImageTests(unittest.TestCase):
    def test_accepts_multi_arch_index(self):
        self.assertEqual(updater.index_digest(index()), DIGEST)
        manifest_list = "application/vnd.docker.distribution.manifest.list.v2+json"
        self.assertEqual(updater.index_digest(index(manifest_list)), DIGEST)

    def test_rejects_single_platform_images(self):
        for manifest in (index(platforms=("amd64",)),
                         index("application/vnd.oci.image.manifest.v1+json"),
                         {**index(), "digest": "sha256:bad"}):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                updater.index_digest(manifest)

    def test_waits_for_image(self):
        responses = [None, None, index()]
        sleeps = []
        digest = updater.wait_for_digest("image:tag", timeout=60, interval=30,
                                         inspect=lambda _: responses.pop(0), sleep=sleeps.append)
        self.assertEqual(digest, DIGEST)
        self.assertEqual(sleeps, [30, 30])

    def test_gives_up_after_timeout(self):
        sleeps = []
        with self.assertRaises(TimeoutError):
            updater.wait_for_digest("image:tag", timeout=60, interval=30,
                                    inspect=lambda _: None, sleep=sleeps.append)
        self.assertEqual(sleeps, [30, 30])


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.compose = updater.COMPOSE.read_text()
        self.manifest = updater.MANIFEST.read_text()
        self.version = updater.VERSION_LINE.search(self.manifest)[1]

    def test_pins_image_version_and_release_notes(self):
        compose, manifest = updater.update(self.compose, self.manifest, "99.0.0-beta", DIGEST)
        self.assertIn(f"image: {updater.IMAGE}:99.0.0-beta@{DIGEST}\n", compose)
        self.assertIn('\nversion: "99.0.0-beta"\n', manifest)
        notes = ("\nreleaseNotes: >-\n  Full release notes can be found at "
                 "https://github.com/OpenTubeX/OpenTubeX/releases/tag/v99.0.0-beta\n")
        self.assertIn(notes, manifest)
        # Only the web image and these two fields change. The manifest may already
        # use the release notes format, so compare lines instead of counting them.
        self.assertEqual(len(set(compose.splitlines()) - set(self.compose.splitlines())), 1)
        self.assertLessEqual(set(manifest.splitlines()) - set(self.manifest.splitlines()), {
            'version: "99.0.0-beta"',
            "releaseNotes: >-",
            "  Full release notes can be found at https://github.com/OpenTubeX/OpenTubeX/releases/tag/v99.0.0-beta",
        })
        self.assertEqual(updater.update(compose, manifest, "99.0.0-beta", DIGEST), (compose, manifest))

        # Multi-line notes from a later edit are replaced too, without touching the next key.
        edited = manifest.replace(notes, "\nreleaseNotes: >-\n  First.\n\n\n  Second.\ndeveloper: X\n", 1)
        edited = edited.replace("\ndeveloper: OpenTubeX\n", "\n", 1)
        _, later = updater.update(compose, edited, "99.0.1-beta", DIGEST)
        self.assertIn("releaseNotes: >-\n  Full release notes can be found at "
                      "https://github.com/OpenTubeX/OpenTubeX/releases/tag/v99.0.1-beta\ndeveloper: X\n", later)
        self.assertNotIn("Second.", later)

    def test_same_version_only_moves_the_digest(self):
        compose, manifest = updater.update(self.compose, self.manifest, self.version, DIGEST)
        self.assertIn(f"{updater.IMAGE}:{self.version}@{DIGEST}", compose)
        self.assertEqual(manifest, self.manifest)

    def test_rejects_downgrade(self):
        with self.assertRaisesRegex(ValueError, "downgrade"):
            updater.update(self.compose, self.manifest, "0.0.1-beta", DIGEST)

    def test_rejects_changed_file_structure(self):
        for compose, manifest in ((self.compose.replace("opentubex-web:", "other:"), self.manifest),
                                  (self.compose + f"  extra:\n    image: {updater.IMAGE}:x\n", self.manifest),
                                  (self.compose, self.manifest.replace("releaseNotes:", "notes:"))):
            with self.assertRaises(ValueError):
                updater.update(compose, manifest, "99.0.0-beta", DIGEST)


if __name__ == "__main__":
    unittest.main()
