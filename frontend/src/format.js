// Dates travel as 'YYYY-MM-DD'. They are handled in UTC here so a computer's time zone can't shift them.
const asDate = (day) => new Date(`${day}T00:00:00Z`)
const show = (day, options) => (day ? asDate(day).toLocaleDateString('en-IN', { timeZone: 'UTC', ...options }) : '')

export const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })
export const addDays = (day, count) => new Date(asDate(day).getTime() + count * 86400000).toISOString().slice(0, 10)
// 3 Jan, or 3 Jan 2026 when it isn't this year
export const shortDay = (day) =>
  show(day, { day: 'numeric', month: 'short', ...(day && day.slice(0, 4) !== today().slice(0, 4) && { year: 'numeric' }) })
export const weekDay = (day) => show(day, { weekday: 'short', day: 'numeric', month: 'short' }) // Sun, 3 Jan
export const longDay = (day) => show(day, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

// ₹1,500 or ₹762.50
export const money = (amount) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(amount)

export const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`
export const capital = (text) => (text ? text[0].toUpperCase() + text.slice(1).replaceAll('_', ' ') : '')
