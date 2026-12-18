// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'

// The companion's per-device preferences were saved under `pet` keys before the pet → companion
// rename. Those keys are kept, so an upgrade leaves the mascot roaming, popped out and on the
// provider the user picked instead of quietly resetting them.
describe('companion preferences saved by a build from before the rename', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.resetModules()
  })

  it('are still the ones in effect after the upgrade', async () => {
    localStorage.setItem('hermes.desktop.pet-roam.v1', 'true')
    localStorage.setItem('hermes.desktop.pet-overlay-active.v1', 'true')
    localStorage.setItem('hermes.desktop.petgen.provider', 'openrouter')
    localStorage.setItem('hermes.desktop.petgen.remixConfirmed', 'true')

    const { $companionRoam } = await import('./companion')
    const { $companionOverlayActive } = await import('./companion-overlay')
    const { $companionGenProvider, $companionGenRemixConfirmed } = await import('./companion-generate')

    expect($companionRoam.get()).toBe(true)
    expect($companionOverlayActive.get()).toBe(true)
    expect($companionGenProvider.get()).toBe('openrouter')
    expect($companionGenRemixConfirmed.get()).toBe(true)
  })
})
