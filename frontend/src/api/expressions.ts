import { buildUrl, request } from './client'

export function deleteExpression(id: number): Promise<void> {
  return request(buildUrl(`/api/expressions/${id}`), { method: 'DELETE' })
}
