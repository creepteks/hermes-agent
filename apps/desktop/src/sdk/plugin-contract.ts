// The plugin authoring contract types; the SDK barrel re-exports them.

export type { ClearProfileBackendInput, SetProfileBackendInput } from './profile-backend'

export type {
  CompanionMessageTone,
  CompanionSayOptions,
  HermesPlugin,
  PluginAppActionId,
  PluginAppActionInfo,
  PluginCompanion,
  PluginContext,
  PluginContribution,
  PluginFileEntry,
  PluginFiles,
  PluginFilesResult,
  PluginFolder,
  PluginNativeNotificationInput,
  PluginNotificationAction,
  PluginOs,
  PluginPreview,
  PluginRequest,
  PluginRequestDeclined,
  PluginRequestHandler,
  PluginRestOptions,
  PluginRunActionResult,
  PluginSettingsPage,
  PluginSettingsSubpage,
  PluginStorage
} from '@/contrib/plugin'

export type { PluginWorkspaceOptions } from '@/contrib/types'

/** @deprecated Pre-rename names of the companion door types (`ctx.pet` is `ctx.companion`). */
export type {
  CompanionMessageTone as PetMessageTone,
  CompanionSayOptions as PetSayOptions,
  PluginCompanion as PluginPet
} from '@/contrib/plugin'
