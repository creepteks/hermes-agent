"""The core imports catalog plugins make through a module the storage refactor removed or emptied still resolve."""
from __future__ import annotations

import importlib
import sys

import pytest

from hermes_agent.compat.finder import Finder
from hermes_agent.compat.moves import MOVES

# (module, names) a catalog plugin imports at module top level, so without them it never registers:
# OpenViking 2.1.2 (plugin-catalog/openviking.yaml), hermes-council, Honcho 1.2.0 (plugin-catalog/honcho.yaml)
# and holographic 0.29.x (plugin-catalog/holographic.yaml); hermes-pets-all and syrinx call the pre-rename
# pet store names (plugin-catalog/hermes-pets-all.yaml, plugin-catalog/syrinx.yaml).
# Every MOVES key is checked as well.
_PLUGIN_IMPORTS = {
    "agent.pet": ("PetState", "derive_pet_state"),
    "agent.pet.generate": ("hatch_pet",),
    "agent.pet.render": ("PetRenderer",),
    "agent.pet.store": ("PetStoreError", "InstalledPet", "pets_dir", "load_pet", "installed_pets", "resolve_active_pet",
                        "install_pet", "register_local_pet", "export_pet", "remove_pet", "rename_pet"),
    "agent.message_content": ("flatten_message_text", "_text_from_part"),
    "agent.skill_commands": ("extract_user_instruction_from_skill_message",),
    "hermes_state_common": ("TITLE_SOURCE_DERIVED", "TITLE_SOURCE_LLM"),
    "hermes_state_wal": ("apply_wal_with_fallback",),
}


@pytest.mark.parametrize("old", sorted(MOVES.keys() | _PLUGIN_IMPORTS.keys()))
def test_old_import_paths_resolve_through_the_compat_finder(old, monkeypatch):
    for name in [n for n in sys.modules if n == old or n.startswith(f"{old}.")]:
        monkeypatch.delitem(sys.modules, name)
    # The finder hermes_agent.compat.install() puts in a running Hermes, not the strict one tests use.
    monkeypatch.setattr(sys, "meta_path", [Finder(MOVES), *(f for f in sys.meta_path if not isinstance(f, Finder))])

    module = importlib.import_module(old)

    if old in MOVES:
        assert module is importlib.import_module(MOVES[old])
    for name in _PLUGIN_IMPORTS.get(old, ()):
        assert hasattr(module, name), f"{old} has no {name!r}"


def test_the_plugin_title_constants_are_the_values_the_store_writes():
    """Honcho compares a session's stored ``title_source`` with them, so they must stay the store's values."""
    import hermes_state_common
    from persistence.sqlite._state import common as store

    assert (hermes_state_common.TITLE_SOURCE_DERIVED, hermes_state_common.TITLE_SOURCE_LLM) == (
        store.TITLE_SOURCE_DERIVED, store.TITLE_SOURCE_LLM)


def test_a_pinned_pet_plugin_lists_and_resolves_the_mascots_the_store_holds(tmp_path, monkeypatch):
    """hermes-pets-all reads the store through ``from agent.pet import store`` and the pre-rename names."""
    monkeypatch.setattr(sys, "meta_path", [Finder(MOVES), *(f for f in sys.meta_path if not isinstance(f, Finder))])
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    from agent.companion import store as companion_store
    sheet = (tmp_path / "pets" / "alpha")
    sheet.mkdir(parents=True)
    (sheet / "spritesheet.webp").write_bytes(b"sheet")

    from agent.pet import store

    assert store is companion_store
    assert [p.slug for p in store.installed_pets()] == ["alpha"]
    assert store.resolve_active_pet("alpha").slug == store.load_pet("alpha").slug == "alpha"
