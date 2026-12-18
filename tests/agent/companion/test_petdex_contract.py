"""The companion engine speaks the real Petdex service's contract and reads the store a pre-rename Hermes wrote.

"Companion" is Hermes' word; the public gallery is still Petdex (``petdex.dev``, a ``pets`` manifest of
``petJsonUrl`` entries, ``pet.json`` packages), and an existing home keeps its mascots under ``pets/``.
"""
from __future__ import annotations

import contextlib
import json

import pytest

from agent.companion import manifest, store

_SHEET = "https://assets.petdex.dev/pets/boba/spritesheet.webp"
_PET_JSON = "https://assets.petdex.dev/pets/boba/pet.json"
# The shape https://petdex.dev/api/manifest serves.
_PETDEX_MANIFEST = {"generatedAt": "2026-12-01T00:00:00Z", "total": 1, "pets": [{
    "slug": "boba", "displayName": "Boba", "kind": "pet", "submittedBy": "someone",
    "spritesheetUrl": _SHEET, "petJsonUrl": _PET_JSON, "zipUrl": ""}]}


class _Response:
    def __init__(self, body: bytes) -> None:
        self.content = body

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return json.loads(self.content)

    def iter_bytes(self):
        yield self.content


class _Client:
    """``create_ssrf_safe_client`` stand-in serving fixed bodies by URL (no network)."""

    bodies: dict[str, bytes] = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return None

    def get(self, url, headers=None):
        return _Response(self.bodies[url])

    @contextlib.contextmanager
    def stream(self, method, url, headers=None):
        yield _Response(self.bodies[url])


@pytest.fixture
def petdex(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    _Client.bodies = {
        manifest.MANIFEST_URL: json.dumps(_PETDEX_MANIFEST).encode(),
        _SHEET: b"RIFF-not-really-webp",
        _PET_JSON: json.dumps({"id": "boba", "displayName": "Boba Tea", "description": "a cat"}).encode(),
    }
    monkeypatch.setattr("utils.url_safety.is_safe_url", lambda url: True)
    monkeypatch.setattr("utils.url_safety.create_ssrf_safe_client", lambda **kw: _Client())
    manifest.clear_cache()
    yield
    manifest.clear_cache()


def test_the_gallery_reads_the_petdex_manifest_and_installs_from_its_hosts(petdex):
    assert manifest.MANIFEST_URL == "https://petdex.dev/api/manifest"
    entries = manifest.fetch_manifest(force=True)
    assert [(e.slug, e.spritesheet_url, e.pet_json_url) for e in entries] == [("boba", _SHEET, _PET_JSON)]

    installed = store.install_companion("boba")

    assert installed.exists and installed.display_name == "Boba Tea"
    assert json.loads((installed.directory / "pet.json").read_text())["spritesheetPath"] == installed.spritesheet.name


def test_a_mascot_installed_before_the_rename_is_still_installed_and_active(monkeypatch, tmp_path):
    home = tmp_path / "home"
    old = home / "pets" / "alpha"
    old.mkdir(parents=True)
    (old / "pet.json").write_text('{"id": "alpha", "displayName": "Alpha", "spritesheetPath": "spritesheet.webp"}')
    (old / "spritesheet.webp").write_bytes(b"sheet")
    monkeypatch.setenv("HERMES_HOME", str(home))

    assert store.load_companion("alpha").display_name == "Alpha"
    assert [c.slug for c in store.installed_companions()] == ["alpha"]
    assert store.resolve_active_companion("alpha").slug == "alpha"
