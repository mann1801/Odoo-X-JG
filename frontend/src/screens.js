// Every screen in the menu, and who can open it. Odoo checks the role again on each call.
const ALL = ['front_desk', 'vet', 'groomer', 'caretaker']

export const screens = [
  { to: '/', label: 'Enquiries', roles: ['front_desk'] },
  { to: '/bookings', label: 'Bookings', roles: ['front_desk'] },
  { to: '/appointments', label: 'Appointments', roles: ALL },
  { to: '/reminders', label: 'Reminders', roles: ['front_desk'] },
  { to: '/visit', label: 'Vet visit', roles: ['front_desk', 'vet'] },
  { to: '/boarding', label: 'Boarding', roles: ALL },
  { to: '/bills', label: 'Bills', roles: ['front_desk'] },
  { to: '/pets', label: 'Pets and owners', roles: ALL },
  { to: '/stock', label: 'Stock', roles: ['manager'] },
  { to: '/dashboard', label: 'Dashboard', roles: ['manager'] },
]

// The screen each role starts on
export function homeFor(can) {
  if (can('front_desk')) return '/'
  if (can('vet')) return '/visit'
  return can('caretaker') ? '/boarding' : '/appointments'
}
