import { describe, expect, it } from 'vitest'

import { apiBaseUrl } from './client'

describe('apiBaseUrl', () => {
  it('uses the configured API URL when one is set', () => {
    expect(apiBaseUrl('http://localhost:8001', 'http://192.168.0.5:5173')).toBe(
      'http://localhost:8001',
    )
  })

  it('falls back to the page origin so a phone on the same Wi-Fi reaches the API through the dev proxy', () => {
    expect(apiBaseUrl(undefined, 'http://192.168.0.5:5173')).toBe('http://192.168.0.5:5173')
    expect(apiBaseUrl('', 'http://192.168.0.5:5173')).toBe('http://192.168.0.5:5173')
  })
})
