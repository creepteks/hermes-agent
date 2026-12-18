"""The pre-rename ``pet.*`` wire: every ``companion.*`` method and event under its old name.

Desktop and its runtime update on separate clocks (``apps/desktop/AGENTS.md``), and catalog plugins
(hermes-pets-all) call the gateway too, so a client built before the pet → companion rename still sends
``pet.info`` / ``pet.gallery`` / ``pet.select`` ... and listens for ``pet.changed``. Each legacy name
carries its companion twin's models; the two results whose key the rename changed keep the old key.
Kept for the same window as the ``agent.pet`` module move (plugin guide, § Moved modules kept for
pinned catalog plugins).
"""

from __future__ import annotations

from pydantic import Field

from . import billing_delegation_companions, projects_companions
from . import events  # noqa: F401 -- declares the companion events the loop below copies
from .base import JsonValue, Result
from .registry import EVENTS, METHODS, event, method

CURRENT_PREFIX = "companion."
LEGACY_PREFIX = "pet."

#: companion method → (key in its result, the key the pre-rename ``pet.*`` result used).
LEGACY_RESULT_KEYS: dict[str, tuple[str, str]] = {
    "companion.gallery": ("companions", "pets"),
    "companion.hatch": ("companion", "pet"),
}


def legacy_name(name: str) -> str:
    """``companion.info`` → ``pet.info`` (the same name for anything outside the companion namespace)."""
    return LEGACY_PREFIX + name.removeprefix(CURRENT_PREFIX) if name.startswith(CURRENT_PREFIX) else name


class PetGalleryResult(Result):
    enabled: bool
    active: str = ""
    pets: list[projects_companions.CompanionGalleryEntry] = Field(default_factory=list)


class PetHatchResult(Result):
    ok: bool
    slug: str
    displayName: str
    warnings: list[JsonValue] = Field(default_factory=list)
    pet: billing_delegation_companions.CompanionSpritePayload


_LEGACY_RESULTS: dict[str, type[Result]] = {"companion.gallery": PetGalleryResult, "companion.hatch": PetHatchResult}

for _name, _contract in [(n, c) for n, c in METHODS.items() if n.startswith(CURRENT_PREFIX)]:
    method(legacy_name(_name), params=_contract.params, result=_LEGACY_RESULTS.get(_name, _contract.result),
           doc=f"Deprecated pre-rename name of ``{_name}`` (clients built before the companion rename).")

for _name, _event in [(n, e) for n, e in EVENTS.items() if n.startswith(CURRENT_PREFIX)]:
    event(legacy_name(_name), _event.payload,
          doc=f"Deprecated pre-rename twin of ``{_name}``, sent alongside it for clients built before the rename.")
