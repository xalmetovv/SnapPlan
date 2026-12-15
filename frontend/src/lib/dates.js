import { differenceInCalendarDays, format, formatDistanceToNowStrict, isSameYear, parseISO } from "date-fns"

export const toKey = (date) => format(date, "yyyy-MM-dd")
export const todayKey = () => toKey(new Date())
export const fromKey = (key) => parseISO(key)
export const daysUntil = (key) => differenceInCalendarDays(parseISO(key), new Date())
export const clock = (time) => time?.slice(0, 5) ?? ""

export function dayLabel(key) {
  const days = daysUntil(key)
  if (days === 0) return "Today"
  if (days === 1) return "Tomorrow"
  if (days === -1) return "Yesterday"
  const date = parseISO(key)
  return format(date, isSameYear(date, new Date()) ? "EEEE, d MMMM" : "EEE, d MMMM yyyy")
}

export function timeLabel(item) {
  if (!item.start_time) return "All day"
  return item.end_time ? `${clock(item.start_time)} – ${clock(item.end_time)}` : clock(item.start_time)
}

export function countdown(key) {
  const days = daysUntil(key)
  if (days < 0) return `${-days} ${days === -1 ? "day" : "days"} ago`
  if (days < 2) return dayLabel(key)
  return `in ${days} days`
}

export const ago = (iso) => formatDistanceToNowStrict(parseISO(iso), { addSuffix: true })
export const stamp = (iso) => format(parseISO(iso), "EEE d MMM, HH:mm")

export const LEADS = [
  [0, "At the time"], [15, "15 minutes"], [60, "1 hour"], [180, "3 hours"], [1440, "1 day"], [4320, "3 days"], [10080, "1 week"],
]

export function leadLabel(minutes) {
  const known = LEADS.find(([m]) => m === minutes)
  if (known) return known[1]
  if (minutes % 1440 === 0) return `${minutes / 1440} days`
  if (minutes % 60 === 0) return `${minutes / 60} hours`
  return `${minutes} minutes`
}

/** A link that opens Google Calendar with this item filled in. */
export function googleCalendarUrl(item, timezone) {
  const day = item.date.replaceAll("-", "")
  const at = (time) => `${day}T${clock(time).replace(":", "")}00`
  let dates
  if (item.start_time) {
    // Without an end time Google wants one anyway: use an hour, but stay within the day.
    const [h, m] = clock(item.start_time).split(":").map(Number)
    const fallback = h === 23 ? "23:59" : `${String(h + 1).padStart(2, "0")}:${String(m).padStart(2, "0")}`
    dates = `${at(item.start_time)}/${at(item.end_time ?? fallback)}`
  } else {
    const next = parseISO(item.date)
    next.setDate(next.getDate() + 1)
    dates = `${day}/${format(next, "yyyyMMdd")}`
  }
  const query = new URLSearchParams({
    action: "TEMPLATE", text: item.title, dates, details: item.description, location: item.location, ctz: timezone,
  })
  return `https://calendar.google.com/calendar/render?${query}`
}
