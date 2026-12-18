/**
 * The companion feature on a backend from before the pet → companion rename.
 *
 * Desktop and its runtime update on separate clocks, so this client can meet a Hermes that serves the
 * feature as `pet.*` (`pet.info`, `pet.gallery`, ...) and broadcasts `pet.changed` /
 * `pet.generate.progress` / `pet.hatch.progress`. A current backend serves both names
 * (`tui_gateway/contracts/companions_legacy.py`); an older one answers a `companion.*` call with
 * `-32601`. Only then does a client switch that socket to the legacy names, so the fallback is tied to
 * a backend that proved it predates the rename.
 */

const CURRENT_PREFIX = 'companion.'
const LEGACY_PREFIX = 'pet.'

/** companion method → [its result key, the key the pre-rename `pet.*` result used]. */
const LEGACY_RESULT_KEYS: Record<string, readonly [string, string]> = {
  'companion.gallery': ['companions', 'pets'],
  'companion.hatch': ['companion', 'pet']
}

/** `companion.info` → `pet.info`; `null` for anything outside the companion namespace. */
export function legacyCompanionMethod(method: string): string | null {
  return method.startsWith(CURRENT_PREFIX) ? LEGACY_PREFIX + method.slice(CURRENT_PREFIX.length) : null
}

/** A pre-rename backend's `pet.*` result in the shape the `companion.*` caller expects. */
export function fromLegacyCompanionResult<T>(method: string, result: T): T {
  const keys = LEGACY_RESULT_KEYS[method]

  if (!keys || !result || typeof result !== 'object' || !(keys[1] in result)) {
    return result
  }

  const { [keys[1]]: value, ...rest } = result as Record<string, unknown>

  return { ...rest, [keys[0]]: value } as T
}

/** `pet.changed` → `companion.changed` (a pre-rename backend's event); `null` for every other event. */
export function fromLegacyCompanionEvent(type: string): string | null {
  return type.startsWith(LEGACY_PREFIX) ? CURRENT_PREFIX + type.slice(LEGACY_PREFIX.length) : null
}
