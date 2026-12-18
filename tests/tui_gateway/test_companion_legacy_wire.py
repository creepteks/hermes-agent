"""A client built before the pet → companion rename keeps working against this backend.

Desktop and its runtime update on separate clocks, and the pinned hermes-pets-all plugin calls the
gateway itself, so every ``companion.*`` method still answers under its ``pet.*`` name with the
pre-rename result keys, and companion events are also sent under their ``pet.*`` name.
"""

import hermes_yaml as yaml
import pytest

from tui_gateway import server


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "_hermes_home", tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    sheet = tmp_path / "pets" / "alpha"
    sheet.mkdir(parents=True)
    (sheet / "pet.json").write_text('{"id": "alpha", "displayName": "Alpha", "spritesheetPath": "spritesheet.webp"}')
    (sheet / "spritesheet.webp").write_bytes(b"sheet")
    (tmp_path / "config.yaml").write_text(yaml.safe_dump({"display": {"companion": {"enabled": True, "slug": "alpha"}}}))
    return tmp_path


def _call(method, **params):
    response = server.handle_request({"id": "1", "method": method, "params": params})
    assert "error" not in response, response
    return response["result"]


def test_the_pre_rename_gallery_answers_with_its_old_shape(home):
    old = _call("pet.gallery", localOnly=True)
    new = _call("companion.gallery", localOnly=True)

    assert [p["slug"] for p in old["pets"]] == [c["slug"] for c in new["companions"]] == ["alpha"]
    assert "companions" not in old and old["active"] == new["active"] == "alpha"


def test_the_pre_rename_select_adopts_the_mascot(home):
    (home / "config.yaml").write_text(yaml.safe_dump({"display": {"companion": {"enabled": False}}}))

    assert _call("pet.select", slug="alpha")["ok"] is True

    companion = yaml.safe_load((home / "config.yaml").read_text())["display"]["companion"]
    assert (companion["enabled"], companion["slug"]) == (True, "alpha")


def test_a_progress_frame_reaches_listeners_of_either_name(monkeypatch):
    sent = []
    monkeypatch.setattr(server, "_emit", lambda event, sid, payload: sent.append((event, payload)))

    server._companion_emit("companion.generate.progress", {"token": "t", "count": 4}, "test")

    assert sent == [("companion.generate.progress", {"token": "t", "count": 4}),
                    ("pet.generate.progress", {"token": "t", "count": 4})]
