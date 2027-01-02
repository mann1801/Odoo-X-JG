// How a bill's status looks on screen
export const BILL_STATES = {
  draft: { label: 'Draft', badge: 'draft', chip: 'warn' },
  advance_paid: { label: 'Advance paid', badge: 'draft', chip: 'warn' },
  to_pay: { label: 'To pay', badge: 'confirmed', chip: 'bad' },
  paid: { label: 'Paid', badge: 'paid', chip: 'ok' },
  cancelled: { label: 'Cancelled', badge: 'draft', chip: 'warn' },
}
