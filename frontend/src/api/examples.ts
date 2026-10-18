import type { ExampleSentence, ExampleSentenceInput } from '../types/entry'
import { buildUrl, request } from './client'

export function addExample(
  expressionId: number,
  data: ExampleSentenceInput,
): Promise<ExampleSentence> {
  return request(buildUrl(`/api/expressions/${expressionId}/examples`), {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function updateExample(
  id: number,
  data: Partial<ExampleSentenceInput>,
): Promise<ExampleSentence> {
  return request(buildUrl(`/api/examples/${id}`), {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export function deleteExample(id: number): Promise<void> {
  return request(buildUrl(`/api/examples/${id}`), { method: 'DELETE' })
}
