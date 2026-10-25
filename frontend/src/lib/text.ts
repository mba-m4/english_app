/** Same rule as the backend: NFKC with all whitespace removed. */
export function sameTextKey(text: string): string {
  return text.normalize('NFKC').replace(/\s+/g, '')
}

/** Same rule as the backend: any kana or kanji means the text is Japanese. */
export function containsJapanese(text: string): boolean {
  return /[぀-ヿ㐀-鿿ｦ-ﾟ]/.test(text)
}
