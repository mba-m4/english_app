/** Same rule as the backend: NFKC with all whitespace removed. */
export function sameTextKey(text: string): string {
  return text.normalize('NFKC').replace(/\s+/g, '')
}
