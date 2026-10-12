const JAPAN_DATE = new Intl.DateTimeFormat('ja-JP', {
  timeZone: 'Asia/Tokyo',
  year: 'numeric',
  month: 'numeric',
  day: 'numeric',
})

/** "2026/10/12" for an ISO timestamp, in the same timezone the backend uses for days. */
export function formatJapanDate(iso: string): string {
  return JAPAN_DATE.format(new Date(iso))
}
