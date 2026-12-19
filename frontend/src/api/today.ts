import type { TodayMenu } from '../types/today'
import { buildUrl, request } from './client'

export function getTodayMenu(): Promise<TodayMenu> {
  return request(buildUrl('/api/today'))
}
