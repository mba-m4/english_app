import { buildUrl, request } from './client'

export interface ImportResult {
  created: number
  skipped: string[]
}

export function wordbookExportUrl(): string {
  return buildUrl('/api/wordbook/export')
}

/** Sends a parsed word book file; the server validates its shape. */
export function importWordbook(wordbook: unknown): Promise<ImportResult> {
  return request(buildUrl('/api/wordbook/import'), {
    method: 'POST',
    body: JSON.stringify(wordbook),
  })
}
