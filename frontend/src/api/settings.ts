import type { AppSettings, SettingsUpdate } from '../types/settings'
import { buildUrl, request } from './client'

export function getSettings(): Promise<AppSettings> {
  return request(buildUrl('/api/settings'))
}

export function updateSettings(data: SettingsUpdate): Promise<AppSettings> {
  return request(buildUrl('/api/settings'), { method: 'PATCH', body: JSON.stringify(data) })
}

export function backupUrl(): string {
  return buildUrl('/api/settings/backup')
}
