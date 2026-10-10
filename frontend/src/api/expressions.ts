import type { Expression, ExpressionUpdate } from '../types/entry'
import { buildUrl, request } from './client'

export function updateExpression(id: number, data: ExpressionUpdate): Promise<Expression> {
  return request(buildUrl(`/api/expressions/${id}`), {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export function deleteExpression(id: number): Promise<void> {
  return request(buildUrl(`/api/expressions/${id}`), { method: 'DELETE' })
}
