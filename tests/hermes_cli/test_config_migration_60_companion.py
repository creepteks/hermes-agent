"""Migration 59→60: the pet mascot became the companion, so ``display.pet`` moves to ``display.companion``.

Contract: a home that had a mascot enabled before the rename still has it enabled and selected after
``hermes update`` migrates its config, read through the loader the CLI pane uses; a value the user
already set under ``display.companion`` wins over the legacy one. Seeded from real pre-rename state.
"""

import os
from unittest.mock import patch

import hermes_yaml as yaml


def _seed(home, display):
    home.mkdir()
    (home / "config.yaml").write_text(yaml.safe_dump({"_config_version": 59, "display": display}), encoding="utf-8")
    sheet = home / "pets" / "alpha"
    sheet.mkdir(parents=True)
    (sheet / "pet.json").write_text('{"id": "alpha", "displayName": "Alpha", "spritesheetPath": "spritesheet.webp"}')
    (sheet / "spritesheet.webp").write_bytes(b"sheet")


def _migrate_and_read(home):
    from agent.companion import store
    from hermes_cli.companions import _companion_config
    from hermes_cli.config import migrate_config

    with patch.dict(os.environ, {"HERMES_HOME": str(home)}):
        migrate_config(interactive=False, quiet=True)
        cfg = _companion_config()
        active = store.resolve_active_companion(cfg.get("slug")) if cfg.get("enabled") else None
        raw = yaml.safe_load((home / "config.yaml").read_text(encoding="utf-8"))
    return cfg, active, raw


def test_a_mascot_enabled_before_the_rename_is_still_shown_after_update(tmp_path):
    home = tmp_path / "home"
    _seed(home, {"pet": {"enabled": True, "slug": "alpha", "scale": 0.5}})

    cfg, active, raw = _migrate_and_read(home)

    assert (cfg["enabled"], cfg["slug"], cfg["scale"]) == (True, "alpha", 0.5)
    assert active is not None and active.slug == "alpha"
    assert "pet" not in raw["display"]


def test_a_companion_setting_already_present_wins_over_the_legacy_one(tmp_path):
    home = tmp_path / "home"
    _seed(home, {"pet": {"enabled": True, "slug": "alpha", "scale": 0.5}, "companion": {"scale": 1.25}})

    cfg, _active, _raw = _migrate_and_read(home)

    assert (cfg["enabled"], cfg["slug"], cfg["scale"]) == (True, "alpha", 1.25)
