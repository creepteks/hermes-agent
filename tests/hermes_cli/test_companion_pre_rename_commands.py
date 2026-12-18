"""The pre-rename spellings of the companion commands keep working: ``/pet`` is an alias of ``/companion``,
``/generate-pet`` answers with a retired notice that names ``/companion hatch``, and ``hermes pets`` runs
``hermes companions``. Users' muscle memory and the Syrinx plugin's documented ``/pet argus`` depend on them.
"""

import argparse

import hermes_yaml as yaml


def test_slash_pet_resolves_to_the_companion_command():
    from hermes_cli.commands import resolve_command

    cmd = resolve_command("pet")
    assert cmd is not None and cmd.name == "companion"


def test_slash_generate_pet_points_at_companion_hatch():
    from hermes_cli.commands import retired_command_notice

    notice = retired_command_notice("generate-pet")
    assert notice is not None and "/companion hatch" in notice


def test_hermes_pets_select_activates_the_mascot(tmp_path, monkeypatch):
    from hermes_cli.subcommands.companions import build_companions_parser

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    sheet = tmp_path / "pets" / "alpha"
    sheet.mkdir(parents=True)
    (sheet / "spritesheet.webp").write_bytes(b"sheet")
    parser = argparse.ArgumentParser(prog="hermes")
    build_companions_parser(parser.add_subparsers(dest="command"))

    ns = parser.parse_args(["pets", "select", "alpha"])

    assert ns.func(ns) == 0
    companion = yaml.safe_load((tmp_path / "config.yaml").read_text(encoding="utf-8"))["display"]["companion"]
    assert (companion["enabled"], companion["slug"]) == (True, "alpha")
