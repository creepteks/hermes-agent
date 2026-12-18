"""Companion (petdex mascot) JSON-RPC handlers and helpers (``methods_session`` split).

Moved from ``tui_gateway/methods_session.py`` (file-line ratchet). Bodies are rebound onto server.py's globals at
install time (``method_ctx.bind_module``), so they use server helpers (``_ok``, ``_err``, ``_str_param``, ...) bare;
the parent's ``register()`` installs this module. Every handler is also served under its pre-rename ``pet.*``
name (``contracts/companions_legacy.py``).
"""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from utils import is_truthy_value

from .method_ctx import HandlerRegistry, bind_module

if TYPE_CHECKING:  # server.py helpers the bodies below reach once rebound onto its globals
    def _ok(rid: Any, result: dict) -> dict: ...
    def _err(rid: Any, code: int, msg: str, data: Any = None) -> dict: ...
    def _str_param(params: dict, key: str, default: str = "") -> str: ...  # methods_session.py
    def _int_param(params: dict, key: str, default: int) -> int: ...  # methods_session.py
    def _emit(event: str, sid: str, payload: dict | None = None) -> Any: ...  # bool; callbacks here ignore it
    def _companion_active_selection() -> tuple[bool, Any, float]: ...
    def _companion_cancel_arm(token: str) -> None: ...
    def _companion_cancel_release(token: str) -> None: ...
    def _companion_cancel_request(token: str) -> None: ...
    def _companion_config_scale() -> float: ...
    def _companion_gen_root() -> Path: ...
    def _companion_gen_sweep(root: Path, *, max_age_s: float = 3600.0) -> None: ...
    def _companion_is_cancelled(token: str) -> bool: ...
    def _companion_png_data_uri(path: Path, *, max_px: int = 160) -> str: ...
    def _companion_reference_images_from_data_url(ref_raw: str, stage: Path) -> list: ...
    def _companion_sheet_revision(path: Path) -> str: ...
    def _companion_sprite_payload(companion: Any, *, scale: float) -> dict: ...

logger = logging.getLogger(__name__)  # bind_module skips it (plumbing); rebound bodies log through server's

_registry = HandlerRegistry()
method = _registry.method
_profile_scoped = _registry.profile_scoped


def _companion_display_cfg() -> dict:
    """``display.companion`` config block, ``{}`` when config is unreadable."""
    try:
        from hermes_cli.config import load_config
        cfg = load_config()
        display = cfg.get("display", {}) if isinstance(cfg.get("display"), dict) else {}
        return display.get("companion", {}) if isinstance(display.get("companion"), dict) else {}
    except Exception:  # health: allow BLE001 -- blind catch carried over unchanged from the pre-rename pet code (upstream debt, only the unit name changed)
        return {}


def _companion_emit(event: str, payload: dict, what: str) -> None:
    """Best-effort progress emit (and its pre-rename ``pet.*`` twin): a transport hiccup must never abort generation."""
    from tui_gateway.contracts.companions_legacy import legacy_name
    try:
        _emit(event, "", payload)
        _emit(legacy_name(event), "", payload)
    except Exception:
        logger.debug("%s emit failed", what, exc_info=True)


def _companion_gen_abort(rid, token: str, code: int, message: str) -> dict:
    """Release the cancel arm for ``token`` and return ``_err``."""
    _companion_cancel_release(token)
    return _err(rid, code, message)


def _companion_method(name: str, *, fail_open=None, slug: bool = False, scoped: bool = True):
    """``@method`` (+ ``@_profile_scoped`` unless ``scoped=False``) whose exceptions never break the surface: logged
    at debug, then ``fail_open`` (payload or ``params -> payload``) or ``_err(5031)``. ``slug``: 3rd arg (4004)."""
    def deco(fn):
        def handler(rid, params: dict) -> dict:
            try:
                if slug and not (value := _str_param(params, "slug")):
                    return _err(rid, 4004, "missing slug")
                return fn(rid, params, value) if slug else fn(rid, params)
            except Exception as exc:
                logger.debug("%s failed: %s", name, exc)
                if fail_open is not None:
                    return _ok(rid, fail_open(params) if callable(fail_open) else dict(fail_open))
                return _err(rid, 5031, f"{name} failed: {exc}")

        def legacy(rid, params: dict) -> dict:
            return _legacy_companion_response(name, handler(rid, params))
        for registered, body in ((name, handler), (_legacy_companion_name(name), legacy)):
            method(registered)(_profile_scoped(body) if scoped else body)
        return handler
    return deco


def _legacy_companion_name(name: str) -> str:
    """The pre-rename ``pet.*`` name every companion RPC is also served under (``contracts/companions_legacy.py``)."""
    from tui_gateway.contracts.companions_legacy import legacy_name
    return legacy_name(name)


def _legacy_companion_response(name: str, response: dict) -> dict:
    """``name``'s response with the result key the rename changed put back (``companions`` → ``pets``, ...)."""
    from tui_gateway.contracts.companions_legacy import LEGACY_RESULT_KEYS
    result = response.get("result")
    if (keys := LEGACY_RESULT_KEYS.get(name)) and isinstance(result, dict) and keys[0] in result:
        result[keys[1]] = result.pop(keys[0])
    return response


def _active_companion():
    """``(companion, scale)`` when the companion display is enabled and the companion exists, else None."""
    enabled, companion, scale = _companion_active_selection()
    return None if not enabled or companion is None or not companion.exists else (companion, scale)


# ── companion ──────────────────────────────────────────────────────────────
_COMPANION_OFF = {"enabled": False}


@_companion_method("companion.info", fail_open=_COMPANION_OFF)
def _(rid, params: dict) -> dict:
    """Active companion for sprite renderers: spritesheet (base64) + frame geometry + state-row taxonomy."""
    if (active := _active_companion()) is None:
        return _ok(rid, {"enabled": False})
    companion, scale = active
    payload = {"enabled": True, **_companion_sprite_payload(companion, scale=scale)}
    # Send-once for the multi-MB sheet: same revision → metadata only.
    if (known := str(params.get("knownRevision", "") or "")) and known == payload.get("spritesheetRevision"):
        # Send-once semantics for the multi-MB spritesheet (#54730): a caller that already holds the sheet
        # passes the revision it has, and an unchanged sheet comes back as metadata only
        # (spritesheetUnchanged).
        payload.pop("spritesheetBase64", None)
        payload["spritesheetUnchanged"] = True
    return _ok(rid, payload)


@_companion_method("companion.info.meta", fail_open=_COMPANION_OFF)
def _(rid, params: dict) -> dict:
    """Cheap active-companion metadata used to avoid full payload refreshes."""
    if (active := _active_companion()) is None:
        return _ok(rid, {"enabled": False})
    companion, scale = active
    return _ok(rid, {"enabled": True, "slug": companion.slug, "displayName": companion.display_name, "scale": scale,
                     "spritesheetRevision": _companion_sheet_revision(companion.spritesheet)})


def _companion_kitty_cells(companion, companion_cfg: dict, state: str, scale: float, terminal: str) -> dict | None:
    """kitty payload for a TTY that speaks it; only kitty is grid-safe in Ink. ``auto`` trusts the client's *terminal*."""
    from agent.companion import constants, render
    from agent.terminal_image import kitty_color_hex
    configured = str(companion_cfg.get("render_mode", "auto") or "auto").lower()
    if (terminal if configured in ("", "auto") else configured) != "kitty":
        return None
    image_id = render.kitty_image_id(companion.slug)
    # kitty sizes from scaled pixels, so unicode_cols is moot here.
    payload = render.CompanionRenderer(str(companion.spritesheet), mode="kitty", scale=scale).kitty_payload(state, image_id=image_id)
    if not payload:
        return None
    return {"graphics": "kitty", "imageId": image_id, "color": kitty_color_hex(image_id),
            "cols": payload["cols"], "rows": payload["rows"], "placeholder": payload["placeholder"],
            "frames": payload["frames"], "frameMs": constants.LOOP_MS / max(1, len(payload["frames"]) or 1),
            "scale": scale}


@_companion_method("companion.cells", fail_open=_COMPANION_OFF)
def _(rid, params: dict) -> dict:
    """Half-block cell frames (``[tr,tg,tb,ta, br,bg,bb,ba]``) for one companion ``state``; ``cols``, ``graphics``."""
    from agent.companion import constants, store
    from agent.companion.render import CompanionRenderer
    companion_cfg = _companion_display_cfg()
    companion = None
    if is_truthy_value(companion_cfg.get("enabled"), default=False):
        companion = store.resolve_active_companion(str(companion_cfg.get("slug", "") or ""))
    if companion is None or not companion.exists:
        return _ok(rid, {"enabled": False})
    state = str(params.get("state") or constants.CompanionState.IDLE.value)
    scale = float(companion_cfg.get("scale", constants.DEFAULT_SCALE) or constants.DEFAULT_SCALE)
    cols = int(params.get("cols") or 0) or constants.resolve_cols(scale, companion_cfg.get("unicode_cols", 0))
    base = {"enabled": True, "slug": companion.slug, "displayName": companion.display_name, "state": state}
    if params.get("graphics") and (kitty := _companion_kitty_cells(companion, companion_cfg, state, scale, str(params.get("terminal")))):
        return _ok(rid, {**base, **kitty})
    renderer = CompanionRenderer(str(companion.spritesheet), mode="unicode", scale=scale, unicode_cols=cols)
    count = renderer.frame_count(state) or 1
    frames = [[[[*top, *bottom] for (top, bottom) in row] for row in renderer.cells(state, i, cols=cols)]
              for i in range(count)]
    return _ok(rid, {**base, "cols": cols, "frameMs": constants.LOOP_MS / max(1, count), "frames": frames,
                     "scale": scale})


@_companion_method("companion.gallery", fail_open={"enabled": False, "active": "", "companions": []})
def _(rid, params: dict) -> dict:
    """Petdex gallery + local install state (installed-only offline); ``localOnly`` skips the remote manifest."""
    local_only = bool(params.get("localOnly"))
    from agent.companion import store
    companion_cfg = _companion_display_cfg()
    installed = {p.slug: p for p in store.installed_companions()}
    gallery: list[dict] = []
    try:
        from agent.companion.manifest import fetch_manifest, prefetch
        # Local-only still warms the manifest cache in the background.
        if local_only:
            prefetch()
        for entry in [] if local_only else fetch_manifest():
            gallery.append({
                "slug": entry.slug, "displayName": entry.display_name, "installed": entry.slug in installed,
                "spritesheetUrl": entry.spritesheet_url,
                # No popularity metric; petdex's hand-picked set (by asset path) is closest.
                "curated": "/curated/" in entry.spritesheet_url,
                "generated": entry.slug in installed and installed[entry.slug].generated})
    except Exception:
        logger.debug("companion.gallery manifest fetch failed", exc_info=True)
    seen = {item["slug"] for item in gallery}
    gallery.extend(
        {"slug": slug, "displayName": companion.display_name, "installed": True, "spritesheetUrl": "",
         "generated": companion.generated}
        for slug, companion in installed.items() if slug not in seen)
    return _ok(rid, {"enabled": is_truthy_value(companion_cfg.get("enabled"), default=False),
                     "active": str(companion_cfg.get("slug", "") or ""), "companions": gallery})


@_companion_method("companion.select", slug=True)
def _(rid, params: dict, slug: str) -> dict:
    """Adopt a companion: install (if needed) + activate; writes ``display.companion.*`` to config."""
    from agent.companion import store
    from agent.companion.manifest import ManifestError
    from hermes_cli.companions import _set_active
    try:
        companion = store.install_companion(slug)
    except (store.CompanionStoreError, ManifestError) as exc:
        return _err(rid, 5031, f"could not adopt '{slug}': {exc}")
    _set_active(slug)
    return _ok(rid, {"ok": True, "slug": slug, "displayName": companion.display_name})


@_companion_method("companion.remove", slug=True)
def _(rid, params: dict, slug: str) -> dict:
    """Uninstall a companion (delete its directory); if it was active, turn the display off."""
    from agent.companion import store
    from hermes_cli.companions import _clear_active_if
    removed = store.remove_companion(slug)
    _companion_config_followup("companion.remove", _clear_active_if, slug)
    return _ok(rid, {"ok": removed, "slug": slug})


def _companion_config_followup(what: str, fn, *args) -> None:
    """Best-effort ``hermes_cli.companions`` active-slug update after a store op that already succeeded."""
    try:
        fn(*args)
    except Exception as exc:  # health: allow BLE001 -- blind catch carried over unchanged from the pre-rename pet code (upstream debt, only the unit name changed)
        logger.debug("%s config update failed: %s", what, exc)


def _b64(data: bytes) -> str:
    import base64
    return base64.standard_b64encode(data).decode("ascii")


@_companion_method("companion.export", slug=True)
def _(rid, params: dict, slug: str) -> dict:
    """Export an installed companion as a re-importable ``.zip`` → ``{ok, filename, zipBase64}``."""
    from agent.companion import store
    filename, data = store.export_companion(slug)
    return _ok(rid, {"ok": True, "filename": filename, "zipBase64": _b64(data)})


@_companion_method("companion.rename", slug=True)
def _(rid, params: dict, slug: str) -> dict:
    """Rename a companion's display name + realign its slug/dir; follows the active slug in config."""
    if not (name := _str_param(params, "name")):
        return _err(rid, 4004, "missing name")
    from agent.companion import store
    if not (new_slug := store.rename_companion(slug, name)):
        return _err(rid, 5031, "companion.rename failed")
    if new_slug != slug:
        from hermes_cli.companions import _rename_active_if
        _companion_config_followup("companion.rename", _rename_active_if, slug, new_slug)
    return _ok(rid, {"ok": True, "slug": new_slug, "displayName": name})


@_companion_method("companion.thumb", slug=True, fail_open=lambda params: {"ok": False, "slug": _str_param(params, "slug")})
def _(rid, params: dict, slug: str) -> dict:
    """Idle-frame PNG data URI for the picker (desktop CSP breaks CDN ``<img>``); ``url``: not-yet-installed."""
    from agent.companion import store
    if not (data := store.thumbnail_png(slug, source_url=str(params.get("url") or ""))):
        return _ok(rid, {"ok": False, "slug": slug})
    return _ok(rid, {"ok": True, "slug": slug, "dataUri": "data:image/png;base64," + _b64(data)})


@_companion_method("companion.disable")
def _(rid, params: dict) -> dict:
    """``display.companion.enabled=false`` from the desktop picker."""
    from hermes_cli.companions import _set_enabled
    _set_enabled(False)
    return _ok(rid, {"ok": True})


@_companion_method("companion.scale")
def _(rid, params: dict) -> dict:
    """Persist ``display.companion.scale`` (clamped to engine bounds) from the desktop slider."""
    from hermes_cli.companions import set_companion_scale
    scale, err = set_companion_scale(params.get("scale"))
    return _err(rid, 4004, err) if err else _ok(rid, {"ok": True, "scale": scale})


@method("pet.cancel")  # the pre-rename name (contracts/companions_legacy.py)
@method("companion.cancel")
def _(rid, params: dict) -> dict:
    """Stop an in-flight generate/hatch by token (idempotent; off the pool so it lands mid-generation)."""
    if token := _str_param(params, "token"):
        _companion_cancel_request(token)
    return _ok(rid, {"ok": True})


@_companion_method("companion.generate.status", scoped=False, fail_open={"available": False, "providers": []})
def _(rid, params: dict) -> dict:
    """Whether companion generation is possible: a reference-capable image backend is configured."""
    from agent.companion.generate.imagegen import GenerationError, list_sprite_providers, resolve_provider
    available, providers = True, []
    try:
        resolve_provider(require_references=True)
    except GenerationError:
        available = False
    try:
        providers = list_sprite_providers()
    except Exception:
        logger.debug("companion provider list failed", exc_info=True)
    return _ok(rid, {"available": available, "providers": providers})


def _companion_pick_provider(params: dict, *, require_references: bool):
    """Picker-chosen ``params.provider`` resolved up front (a bad pick fails fast, not mid-fan-out)."""
    from agent.companion.generate.imagegen import resolve_provider
    name = _str_param(params, "provider")
    return resolve_provider(require_references=require_references, prefer=name) if name else None


@_companion_method("companion.generate", scoped=False)
def _(rid, params: dict) -> dict:
    """Candidate base looks for a new companion (draft step; worker pool): ``prompt`` (or a ``referenceImage``
    data URL), ``count`` (≤4), ``style``, ``provider`` → ``{ok, token, drafts:[{index, dataUri}]}``."""
    prompt = _str_param(params, "prompt")
    ref_raw = _str_param(params, "referenceImage")
    if not prompt and not ref_raw:
        return _err(rid, 4004, "missing prompt")
    count = max(1, min(4, _int_param(params, "count", 4) or 4))
    import shutil
    from agent.companion.generate import generate_base_drafts
    from agent.companion.generate.imagegen import GenerationError
    root = _companion_gen_root()
    _companion_gen_sweep(root)
    # Token up front so each draft is staged + streamed the moment it lands.
    token = uuid.uuid4().hex[:12]
    _companion_cancel_arm(token)
    stage = root / token
    stage.mkdir(parents=True, exist_ok=True)
    reference_images = None
    if ref_raw:
        try:
            reference_images = _companion_reference_images_from_data_url(ref_raw, stage)
        except ValueError as exc:
            return _companion_gen_abort(rid, token, 4004, str(exc))
    try:
        sprite = _companion_pick_provider(params, require_references=bool(reference_images))
    except GenerationError as exc:
        return _companion_gen_abort(rid, token, 5031, str(exc))
    out: list[dict] = []
    # Token-only init event so a Stop fired before the first draft can target this run.
    _companion_emit("companion.generate.progress", {"token": token, "count": count}, "companion.generate init")

    def _on_draft(index: int, src) -> None:
        dest = stage / f"draft-{index}.png"
        try:
            shutil.copyfile(src, dest)
            data_uri = _companion_png_data_uri(dest)
        except Exception:
            logger.debug("companion.generate draft %d failed", index, exc_info=True)
            return
        out.append({"index": index, "dataUri": data_uri})
        _companion_emit("companion.generate.progress", {"token": token, "index": index, "dataUri": data_uri, "count": count},
                  "companion.generate progress")
    try:
        generate_base_drafts(prompt or "a companion based on the reference image", n=count,
                             style=_str_param(params, "style", "auto"), reference_images=reference_images,
                             provider=sprite, on_draft=_on_draft, is_cancelled=lambda: _companion_is_cancelled(token))
    except GenerationError as exc:
        return _companion_gen_abort(rid, token, 5031, str(exc))
    cancelled = _companion_is_cancelled(token)
    _companion_cancel_release(token)
    if cancelled or not out:
        return _err(rid, 5031, "generation cancelled" if cancelled else "generation produced no usable drafts")
    return _ok(rid, {"ok": True, "token": token, "drafts": sorted(out, key=lambda d: d["index"])})


@_companion_method("companion.hatch", scoped=False)
def _(rid, params: dict) -> dict:
    """Turn a base draft (``token`` + ``index``) into a full companion — installed but NOT active (``companion.select``
    adopts, ``companion.remove`` discards) → ``{ok, slug, displayName, warnings, companion}``."""
    token, name = _str_param(params, "token"), _str_param(params, "name")
    if not token or not name:
        return _err(rid, 4004, "missing token" if not token else "missing name")
    # Own cancel key: companion.generate may still be releasing `token`. Falls back for old clients.
    cancel_token = _str_param(params, "cancelToken") or token
    from agent.companion import store
    from agent.companion.generate import hatch_companion
    from agent.companion.generate.imagegen import GenerationError
    base = _companion_gen_root() / token / f"draft-{_int_param(params, 'index', 0)}.png"
    if not base.is_file():
        return _err(rid, 4004, "draft expired — generate again")
    try:
        sprite = _companion_pick_provider(params, require_references=True)  # rows always need reference grounding
    except GenerationError as exc:
        return _err(rid, 5031, str(exc))
    _companion_cancel_arm(cancel_token)
    slug = store.unique_slug(name)

    def _on_progress(event: str, detail: str) -> None:
        # Row progress "<state>:<done>:<total>" → "Drawing <state>… (n/total)".
        payload: dict = {"event": event, "detail": detail}
        if event == "row" and detail.count(":") == 2:
            state, done, total = detail.split(":")
            payload = {"event": "row", "state": state, "done": done, "total": total}
        _companion_emit("companion.hatch.progress", payload, "companion.hatch progress")
    try:
        result = hatch_companion(
            base_image=base, slug=slug, display_name=name, description=str(params.get("description") or ""),
            concept=str(params.get("prompt") or name), style=_str_param(params, "style", "auto"), provider=sprite,
            on_progress=_on_progress, is_cancelled=lambda: _companion_is_cancelled(cancel_token))
    except GenerationError as exc:
        return _err(rid, 5031, str(exc))
    finally:
        _companion_cancel_release(cancel_token)
    companion = store.load_companion(result.slug)
    return _ok(rid, {"ok": True, "slug": result.slug, "displayName": result.display_name,
                     "warnings": result.validation.get("warnings", []),
                     "companion": _companion_sprite_payload(companion, scale=_companion_config_scale()) if companion else {}})


def register(server) -> None:
    """Publish this module's helpers onto ``server`` (rebound to its globals) and install handlers."""
    bind_module(globals(), server, skip=("_",))
