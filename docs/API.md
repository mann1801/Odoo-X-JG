# Backend APIs

React calls Odoo at one address, `/web/dataset/call_kw`. The helper in `frontend/src/odoo.js` does this for you.

- [Before you start](#before-you-start)
- [Every API at a glance](#every-api-at-a-glance)
- [Enquiries](#enquiries), [Appointments](#appointments), [Pets](#pets), [Boarding](#boarding), [Bills](#bills), [Dashboard](#dashboard)
- [Lists, adding and editing](#lists-adding-and-editing)
- [Dates and times](#dates-and-times)
- [Who can call what](#who-can-call-what)

## Before you start

1. Choose the Odoo to use. Create `frontend/.env.local` with its address, then restart `npm run dev`:

   ```
   ODOO_URL=http://localhost:8069
   ```

2. Log in at `/web/login` on the React address, for example `http://localhost:5173/web/login?redirect=/`.
3. Call an API:

   ```js
   import { call, list } from '../odoo'

   const card = await call('pashu.pet', 'health_card', [[petId]])
   ```

Arguments go in a list. When an API works on **one record**, its id comes first, in its own list: `[[petId]]`.
Optional arguments go last, by name: `{ method: 'upi' }`.

**Errors:** `call` throws an error with a message you can show as it is:

```js
try {
  await call('sale.order', 'pay', [[billId]], { method: 'cash', amount: 99999 })
} catch (error) {
  setMessage(error.message) // "The payment of ₹99999.00 is more than the ₹3236.00 still due."
}
```

## Every API at a glance

| Screen | Table | API | What it does |
|---|---|---|---|
| Enquiries | `crm.lead` | `convert` | Makes the owner and pet from an enquiry |
| Appointments | `pashu.appointment` | `free_slots` | One day's schedule and free times |
| Appointments | `pashu.appointment` | `leave_conflicts` | Bookings to move because staff are on leave |
| Pets | `pashu.pet` | `health_card` | Everything about one pet |
| Boarding | `pashu.kennel` | `free_kennels` | Kennels for some dates, and who is in them |
| Boarding | `pashu.care.task` | `mark_done` | Ticks or unticks a care task |
| Bills | `sale.order` | `create_bill` | Makes a bill from appointments, stays or shop items |
| Bills | `sale.order` | `get_bill` | Opens a bill |
| Bills | `sale.order` | `add_item`, `remove_item` | Changes a draft bill |
| Bills | `sale.order` | `pay_advance` | Takes 50% when a stay is booked |
| Bills | `sale.order` | `confirm_bill` | Gives the GST invoice and takes items out of stock |
| Bills | `sale.order` | `pay` | Records cash, card or UPI |
| Dashboard | `pashu.dashboard` | `dashboard` | All the numbers for some dates |
| Dashboard | `pashu.dashboard` | `alerts` | What needs attention now |

## Enquiries

### `convert`

```js
const result = await call('crm.lead', 'convert', [[leadId]])
```
```json
{
  "lead_id": 45, "owner_id": 96, "owner_name": "Yash Solanki", "pet_id": 11, "pet_name": "Chiku",
  "service_id": 56, "service_type": "consultation", "is_new_owner": true, "is_new_pet": true
}
```

An owner with the same phone number is used again. Calling it twice gives the same owner and pet.
Use `pet_id` and `service_id` to open the booking screen with everything filled in.

## Appointments

### `free_slots`

```js
const day = await call('pashu.appointment', 'free_slots', [serviceId, '2027-01-04', petId])
```
```json
{
  "day": "2027-01-04", "opens": "9:00 AM", "closes": "8:00 PM",
  "service": { "id": 56, "name": "Vet Consultation", "minutes": 20 },
  "staff": [{
    "id": 23, "name": "Dr. Asha Mehta", "role": "vet", "is_senior": false, "on_leave": false, "reason": false,
    "slots": [{ "start": "2027-01-04 03:30:00", "time": "9:00 AM", "room_id": 1, "room": "Consultation 1" }],
    "booked": [{
      "id": 2, "pet": "Bruno", "kind": "consultation", "room": "Consultation 1", "state": "booked",
      "is_emergency": false, "time": "10:00 AM", "end_time": "10:20 AM", "start": "2027-01-04 04:30:00"
    }]
  }]
}
```

Every vet and groomer is in the list, so this one call fills the whole schedule. `reason` says why someone
can't take this pet, such as "Only a senior groomer can take Rocky".

**To book**, send the slot back as it is:

```js
const [id] = await call('pashu.appointment', 'create', [[{
  pet_id: petId, service_id: serviceId, staff_id: staff.id,
  start: slot.start, room_id: slot.room_id, lead_id: leadId, // lead_id only if it came from an enquiry
}]])
```

**To move it:** `call('pashu.appointment', 'write', [[id], { start: slot.start, staff_id: staff.id, room_id: slot.room_id }])`

**To change its status:** `call('pashu.appointment', 'action_check_in', [[id]])`. Also `action_complete`, `action_no_show`,
`action_cancel` and `action_rebook`.

### `leave_conflicts`

```js
const conflicts = await call('pashu.appointment', 'leave_conflicts') // today and the next 14 days
```
```json
[{
  "id": 4, "pet": "Luna", "owner": "Anita Das", "phone": "+91 90000 00008", "service": "Full Grooming Session",
  "day": "2027-01-04", "time": "11:00 AM", "staff_id": 27, "staff": "Ravi",
  "can_move_to": [{ "id": 29, "name": "Imran" }, { "id": 26, "name": "Meena" }]
}]
```

For the "Move Luna to Imran" button: `call('pashu.appointment', 'write', [[4], { staff_id: 29 }])`.
For other dates, pass `['2027-01-10', '2027-01-20']`.

## Pets

### `health_card`

```js
const card = await call('pashu.pet', 'health_card', [[petId]])
```
```json
{
  "id": 11, "name": "Chiku", "photo_url": false, "species": "dog", "breed": "Indie", "age": "1 month",
  "birth_date": "2026-11-03", "weight_kg": 3.5, "allergies": false, "temperament": "calm",
  "owner": { "id": 96, "name": "Yash Solanki", "phone": "+91 90000 00099" },
  "usual_vet": false, "wellness_plan_until": false,
  "next_vaccine": { "vaccine": "7-in-1 Vaccine", "dose": "Dose 2 of 3", "due_on": "2027-01-23", "status": "ok" },
  "next_appointment": false,
  "vaccines": [{
    "id": 6, "vaccine": "7-in-1 Vaccine", "dose": "Dose 1 of 3",
    "given_on": "2027-01-02", "next_due_on": "2027-01-23", "status": "ok"
  }],
  "vaccines_not_given": ["Rabies Vaccine"],
  "visits": [{
    "id": 2, "day": "2027-01-02", "vet": "Dr. Asha Mehta", "symptoms": false, "diagnosis": "Healthy puppy",
    "notes": false, "weight_kg": 3.5, "medicines": [{ "name": "Deworming Tablet", "dosage": "1 today", "quantity": 2 }]
  }],
  "stays": [], "documents": []
}
```

Vaccine `status` is `ok`, `due_soon` (within 7 days), `overdue`, or `done` for older doses.

**To save a vet visit** with its medicines and vaccines in one call (`0` means "add a new row"):

```js
await call('pashu.visit', 'create', [[{
  appointment_id: id, symptoms: 'Itching', diagnosis: 'Skin allergy', weight_kg: 28.5,
  prescription_ids: [[0, 0, { product_id: medicineId, dosage: '1 tablet twice a day', quantity: 10 }]],
  vaccination_ids: [[0, 0, { product_id: vaccineId }]],
}]])
```

The next vaccine date is worked out for you, and the appointment becomes completed.

**To upload a certificate** (`base64` without the `data:...,` part):
`call('ir.attachment', 'create', [[{ name: 'rabies.pdf', res_model: 'pashu.pet', res_id: petId, raw: base64 }]])`

**To change the pet's photo:** `call('pashu.pet', 'write', [[petId], { image_1920: base64 }])`

## Boarding

### `free_kennels`

```js
const result = await call('pashu.kennel', 'free_kennels', ['2027-01-08', '2027-01-10', 'dog'])
```
```json
{
  "nights": 2, "free": { "dog": 7 },
  "kennels": [
    { "id": 1, "name": "D1", "species": "dog", "is_free": true, "stays": [] },
    { "id": 2, "name": "D2", "species": "dog", "is_free": false, "stays": [
      { "id": 2, "pet": "Goldie", "check_in": "2027-01-08", "check_out": "2027-01-11", "state": "booked" }
    ] }
  ]
}
```

Leave out the last argument for dogs and cats together. To fill the 8-day board, ask for all 8 days and draw the `stays`.
A kennel is free again on the check-out day.

**To book a stay** (the care checklist is created for you):

```js
await call('pashu.boarding', 'create', [[{
  pet_id: petId, kennel_id: kennelId, check_in: '2027-01-08', check_out: '2027-01-10',
  diet: 'Boiled rice, no dairy', medication: 'Antibiotic, 1 tablet', medication_time: 8, // 8 AM. 20.5 is 8:30 PM
}]])
```

**Status:** `action_check_in`, `action_check_out`, `action_cancel`, `action_rebook`.

### `mark_done`

```js
await call('pashu.care.task', 'mark_done', [[taskId]])        // tick
await call('pashu.care.task', 'mark_done', [[taskId], false]) // untick
```
```json
{ "id": 1, "done_at": "2027-01-02 06:02:35", "done_by": "Caretaker", "stay_progress": 6 }
```

To list a stay's tasks:
`list('pashu.care.task', ['name', 'kind', 'due_at', 'done_at'], [['boarding_id', '=', stayId]])`

## Bills

A bill goes through these states:

`draft` → `advance_paid` (boarding only) → `to_pay` → `paid`

### `create_bill`

```js
const bill = await call('sale.order', 'create_bill', [], { appointment_ids: [appointmentId] })
```

| Argument | Use |
|---|---|
| `appointment_ids` | Adds the service, and the medicines and vaccines from the vet visit |
| `boarding_ids` | Adds the nights of the stay |
| `items` | Anything else: `[{ product_id: 67, quantity: 2, pet_id: 11 }]` |
| `owner_id` | Needed only for a shop sale without an appointment or stay |
| `refresh: true` | Fills a draft again after the vet visit or stay changed |

Calling it again for the same appointment opens the same bill, so it is safe to call when the page loads.
The Wellness Plan is included: free consultations and boosters, and 10% off the pharmacy.

**Every bill API returns the whole bill:**

```json
{
  "id": 41, "number": "S00041", "state": "draft", "day": "2027-01-02",
  "owner": { "id": 96, "name": "Yash Solanki", "phone": "+91 90000 00099" }, "pets": ["Chiku"],
  "sections": [
    { "key": "medical", "title": "Medical and pharmacy", "subtotal": 1420, "items": [{
      "id": 96, "product_id": 63, "name": "Deworming Tablet", "details": "Deworming Tablet - Chiku", "type": "medicine",
      "pet": "Chiku", "quantity": 2, "price": 60, "discount_percent": 0, "gst_percent": 5, "amount": 120
    }] },
    { "key": "care", "title": "Grooming and boarding", "subtotal": 1500, "items": [] }
  ],
  "before_gst": 2920, "cgst": 158, "sgst": 158, "igst": 0, "gst": 316, "total": 3236, "paid": 0, "due": 3236,
  "payments": [{ "day": "2027-01-02", "method": "cash", "amount": 1000, "reference": "INV/26-27/0017" }],
  "stock": [{
    "product_id": 62, "product": "7-in-1 Vaccine", "left": 29, "batch": "SV-01", "batch_left": 4, "expires_on": "2027-01-08"
  }],
  "pdf_url": false
}
```

The example shows only one item and one payment. `amount` is before GST. `stock.batch` is the batch that will be used first.

### The other bill APIs

```js
await call('sale.order', 'get_bill', [[billId]])
await call('sale.order', 'add_item', [[billId], productId, quantity, petId])
await call('sale.order', 'remove_item', [[billId], itemId])
await call('sale.order', 'pay_advance', [[billId]], { method: 'upi' })          // 50%, or add percent: 30
await call('sale.order', 'confirm_bill', [[billId]])
await call('sale.order', 'pay', [[billId]], { method: 'cash', amount: 1000 })   // leave amount out to pay it all
```

- **`confirm_bill`** needs enough stock that hasn't expired. If one item is short, nothing changes.
- **`method`** is `cash`, `card` or `upi`. These record money you already received: they don't charge anyone.
- **`reference`** is optional, such as the UPI number.
- **`pdf_url`** is the GST invoice, ready after `confirm_bill`. Open it with `<a href={bill.pdf_url} target="_blank">`.

To list bills:

```js
await list('sale.order', ['name', 'partner_id', 'amount_total', 'bill_state'],
  [['company_id.name', '=', 'PashuMitra Pet Care']], { limit: 50 })
```

You can show `bill_state`, but you can't filter or sort by it, because Odoo works it out each time.

## Dashboard

### `dashboard`

```js
const numbers = await call('pashu.dashboard', 'dashboard', ['2026-12-04', '2027-01-02']) // or no dates: last 30 days
```
```json
{
  "date_from": "2026-12-04", "date_to": "2027-01-02",
  "income": 35600, "gst": 5515, "received": 33135, "owed": 7980,
  "income_by_service": [{ "type": "boarding", "name": "Boarding", "income": 9900 }],
  "received_by_method": [{ "method": "cash", "amount": 8319 }],
  "who_owes": [{
    "bill_id": 30, "number": "INV/26-27/0006", "owner_id": 75, "owner": "Arjun Desai", "phone": "+91 90000 00002",
    "for": "Wellness Plan", "day": "2026-12-14", "due": 4440
  }],
  "best_sellers": [{ "id": 65, "name": "Antibiotic 250mg", "sold": 30, "income": 750 }],
  "kennels_filled_percent": 0.3,
  "enquiries": { "total": 1, "paying": 0, "percent": 0 }
}
```

`income` is before GST and counts confirmed bills. `received` is money taken, including GST and advances.
`owed` covers all unpaid bills, whatever the dates.

### `alerts`

```js
const alerts = await call('pashu.dashboard', 'alerts')
```
```json
[{
  "kind": "low_stock", "level": "urgent", "title": "Low stock", "message": "Tick & Flea Spot-on: 4 left",
  "day": false, "model": "product.product", "ids": [64]
}]
```

- **`kind`**: `leave`, `vaccine`, `kennel`, `reminder` (tomorrow's appointments), `low_stock`, `expiry` (30 days).
- **`level`**: `urgent` or `soon`. Urgent ones come first.
- **`model` and `ids`** are the records it is about.

## Lists, adding and editing

Odoo already has these for every table:

```js
await list('pashu.pet', ['name', 'breed', 'owner_id'], [['name', 'ilike', 'bru']], { limit: 20, order: 'name' })
await call('pashu.pet', 'create', [[{ name: 'Max', species: 'dog', owner_id: ownerId }]]) // returns [id]
await call('pashu.pet', 'write', [[petId], { weight_kg: 12.5 }])
```

| To list | Table | Filter |
|---|---|---|
| Open enquiries | `crm.lead` | `[['enquiry_source', '!=', false], ['pet_id', '=', false]]` |
| Services to book | `product.product` | `[['clinic_type', 'in', ['consultation', 'grooming']]]` |
| Medicines | `product.product` | `[['clinic_type', '=', 'medicine']]` |
| Vaccines | `product.product` | `[['clinic_type', '=', 'vaccine']]` |
| Pets, by name, owner or phone | `pashu.pet` | `['\|', '\|', ['name', 'ilike', text], ['owner_id.name', 'ilike', text], ['owner_id.phone', 'ilike', text]]` |

A link to another table comes back as `[id, name]`, so an owner is `pet.owner_id[1]`.

To save an enquiry, set `enquiry_source` to `call`, `walk_in` or `whatsapp`:

```js
await call('crm.lead', 'create', [[{
  name: 'Chiku: first vaccinations', type: 'opportunity', enquiry_source: 'call',
  contact_name: 'Yash Solanki', phone: '+91 90000 00099', clinic_service_id: serviceId,
  pet_name: 'Chiku', pet_species: 'dog', pet_breed: 'Indie', pet_birth_date: '2026-11-03', pet_weight_kg: 3.2,
}]])
```

## Dates and times

- **Dates** are `YYYY-MM-DD`.
- **Times to show** (`time`, `end_time`) are already in India time.
- **`start`, `due_at` and `done_at`** are in UTC, which is how Odoo stores them. Send `slot.start` back without changing it.
  To show one: `new Date(value.replace(' ', 'T') + 'Z').toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })`
- **An empty value** is `false`, not `null`.

## Who can call what

Odoo checks the role on every call, so hiding a button in React is only for a cleaner screen.

| Screen | Front desk | Vet | Groomer | Caretaker | Manager |
|---|---|---|---|---|---|
| Enquiries | Full | No | No | No | Full |
| Appointments | Book and change | Book and change | See all, change own | See | Full |
| Vet visit | See | Write | No | No | Full |
| Pets | Add and edit | Add and edit | See | See | Full |
| Health card | See | See | See | See | See |
| Boarding stays | Book and change | See | See | Check in and out | Full |
| Care tasks | See | See | See | Tick | Full |
| Bills | Full | No | No | No | Full |
| Dashboard | No | No | No | No | Full |
| Alerts | See | See | See | See | See, with stock and expiry |
| Prices, rooms, kennels | See | See | See | See | Full |

To hide a menu item, ask Odoo for the role of the person who is logged in:

```js
const isVet = await call('res.users', 'has_group', [[userId], 'pashumitra.group_vet'])
```

The groups are `group_front_desk`, `group_vet`, `group_groomer`, `group_caretaker` and `group_manager`.
`userId` is `uid` in the answer of `/web/session/get_session_info`. The manager is in every group.
