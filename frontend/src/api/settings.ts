import type { AppSettings, KeyCheck, Provider, SettingsUpdate } from '../types/settings'
import { buildUrl, request } from './client'

export function getSettings(): Promise<AppSettings> {
  return request(buildUrl('/api/settings'))
}

export function updateSettings(data: SettingsUpdate): Promise<AppSettings> {
  return request(buildUrl('/api/settings'), { method: 'PATCH', body: JSON.stringify(data) })
}

/** Tries the key the AI would use for the provider; spends no tokens. */
export function checkApiKey(provider: Provider): Promise<KeyCheck> {
  return request(buildUrl(`/api/settings/api-keys/${provider}/check`), { method: 'POST' })
}

export function backupUrl(): string {
  return buildUrl('/api/settings/backup')
}
