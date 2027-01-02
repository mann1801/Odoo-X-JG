# How the PashuMitra tables are connected

PashuMitra uses **22 main tables**: 9 that we wrote and 13 that Odoo already has.
Our tables are in `backend/addons/pashumitra/models/`, one file each.

- [The whole picture](#the-whole-picture)
- [How a foreign key works](#how-a-foreign-key-works)
- [What happens when you delete something](#what-happens-when-you-delete-something)
- [Our 9 tables](#our-9-tables)
- [The 13 Odoo tables](#the-13-odoo-tables)
- [Links that are not foreign keys](#links-that-are-not-foreign-keys)
- [Example: one pet from first call to payment](#example-one-pet-from-first-call-to-payment)
- [Rules the database checks](#rules-the-database-checks)
- [Adding a new link](#adding-a-new-link)

## The whole picture

Read `A ||--o{ B` as "one A has many B". The word on each line is the foreign key column, which is always in the "many" table.

### Clinic

```mermaid
erDiagram
    res_partner ||--o{ pashu_pet : owner_id
    res_partner ||--o{ res_users : partner_id
    res_partner |o--o{ crm_lead : partner_id
    pashu_pet |o--o{ crm_lead : pet_id
    pashu_pet ||--o{ pashu_appointment : pet_id
    product_product ||--o{ pashu_appointment : service_id
    hr_employee ||--o{ pashu_appointment : staff_id
    pashu_room ||--o{ pashu_appointment : room_id
    hr_employee ||--o{ hr_leave : employee_id
    pashu_appointment |o--o| pashu_visit : appointment_id
    pashu_pet ||--o{ pashu_visit : pet_id
    hr_employee ||--o{ pashu_visit : vet_id
    pashu_visit ||--o{ pashu_prescription : visit_id
    product_product ||--o{ pashu_prescription : product_id
    pashu_visit |o--o{ pashu_vaccination : visit_id
    pashu_pet ||--o{ pashu_vaccination : pet_id
    product_product ||--o{ pashu_vaccination : product_id
```

### Boarding

```mermaid
erDiagram
    pashu_pet ||--o{ pashu_boarding : pet_id
    pashu_kennel ||--o{ pashu_boarding : kennel_id
    pashu_boarding ||--o{ pashu_care_task : boarding_id
    res_users |o--o{ pashu_care_task : done_by_id
```

### Bills and stock

```mermaid
erDiagram
    res_partner ||--o{ sale_order : partner_id
    sale_order |o--o{ pashu_appointment : sale_order_id
    sale_order |o--o{ pashu_boarding : sale_order_id
    sale_order ||--o{ sale_order_line : order_id
    pashu_pet |o--o{ sale_order_line : pet_id
    pashu_appointment |o--o{ sale_order_line : appointment_id
    pashu_boarding |o--o{ sale_order_line : boarding_id
    product_product |o--o{ sale_order_line : product_id
    sale_order_line }o--o{ account_move : "through invoice lines"
    res_partner |o--o{ account_move : partner_id
    account_move }o--o{ account_payment : "through a link table"
    sale_order |o--o{ stock_picking : sale_id
    product_product ||--o{ stock_lot : product_id
```

## How a foreign key works

Every table has an `id` column, and every row has a different `id`. This is the **primary key**.

A **foreign key** is a column that holds the `id` of a row in another table. Bruno's owner is stored like this:

| `res_partner` | | | `pashu_pet` | | |
|---|---|---|---|---|---|
| **id** | **name** | | **id** | **name** | **owner_id** |
| 42 | Nisha Patel | | 7 | Bruno | **42** |

`owner_id = 42` means "the owner is row 42 in `res_partner`". We don't copy the owner's name or phone into the pet, so a change to the owner shows everywhere. PostgreSQL refuses an `owner_id` that doesn't exist.

In Odoo you write a field and Odoo creates the column and the foreign key:

```python
# models/pet.py: creates the column owner_id and its foreign key
owner_id = fields.Many2one('res.partner', required=True, ondelete='restrict')
```

| Odoo field | In the database | Use |
|---|---|---|
| `Many2one` | A foreign key column | "This pet has one owner" |
| `One2many` | Nothing. It reads the `Many2one` backwards | "This owner has many pets" (`pet_ids`) |
| `Many2many` | An extra link table with two foreign keys | One payment can cover many invoices |
| `related` | Usually nothing. It follows the links | `appointment.owner_id` is the pet's owner |

In Python, follow links with dots: `appointment.pet_id.owner_id.phone`. In SQL, the same thing is:

```sql
SELECT p.name AS pet, o.name AS owner, o.phone
FROM pashu_appointment a
JOIN pashu_pet p    ON p.id = a.pet_id
JOIN res_partner o  ON o.id = p.owner_id;
```

**Names:** Odoo writes a model with dots (`pashu.pet`), and PostgreSQL stores it with underscores (`pashu_pet`).

## What happens when you delete something

Each foreign key has a delete rule. It says what happens to this row when the row it points to is deleted.

| Rule | What happens | Example |
|---|---|---|
| `restrict` | The delete is refused | You can't delete an owner who has a pet |
| `cascade` | This row is deleted too | Deleting a vet visit deletes its medicines |
| `set null` | The link is emptied and the row stays | Deleting an enquiry keeps the appointment |

Pets, rooms and kennels can be **archived** instead (`active = False`). This hides them and keeps their history.

## Our 9 tables

"Required" means the column can't be empty. Odoo also adds `create_uid` and `write_uid` to every table. Both point to `res_users` and show who created and last changed the row.

### `pashu_pet`: pets

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `owner_id` | `res_partner` | Yes | restrict | The pet's owner |
| `usual_vet_id` | `hr_employee` | No | set null | The vet who usually sees this pet |

### `pashu_room`: consultation rooms and the grooming bay

No foreign keys of its own. Appointments point to it.

### `pashu_appointment`: vet and grooming bookings

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `pet_id` | `pashu_pet` | Yes | restrict | Who the booking is for |
| `service_id` | `product_product` | Yes | restrict | Consultation or grooming. Gives the price and duration |
| `staff_id` | `hr_employee` | Yes | restrict | The vet or groomer |
| `room_id` | `pashu_room` | Yes | restrict | Where it happens |
| `lead_id` | `crm_lead` | No | set null | The enquiry it came from |
| `sale_order_id` | `sale_order` | No | set null | The bill |

### `pashu_visit`: what the vet found

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `appointment_id` | `pashu_appointment` | No | restrict | The booking. Empty for a walk-in |
| `pet_id` | `pashu_pet` | Yes | restrict | The pet. Filled in from the appointment |
| `vet_id` | `hr_employee` | Yes | restrict | The vet. Filled in from the appointment |

`appointment_id` is also unique, so one appointment has at most one visit.

### `pashu_prescription`: medicines given in a visit

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `visit_id` | `pashu_visit` | Yes | cascade | The visit it belongs to |
| `product_id` | `product_product` | Yes | restrict | The medicine |

### `pashu_vaccination`: doses given and next due date

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `pet_id` | `pashu_pet` | Yes | restrict | The pet. Filled in from the visit |
| `visit_id` | `pashu_visit` | No | cascade | The visit. Empty for doses given elsewhere |
| `product_id` | `product_product` | Yes | restrict | The vaccine. Gives the dose schedule |

### `pashu_kennel`: dog and cat kennels

No foreign keys of its own. Boarding stays point to it.

### `pashu_boarding`: boarding stays

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `pet_id` | `pashu_pet` | Yes | restrict | The pet staying |
| `kennel_id` | `pashu_kennel` | Yes | restrict | Its kennel |
| `lead_id` | `crm_lead` | No | set null | The enquiry it came from |
| `sale_order_id` | `sale_order` | No | set null | The bill |

### `pashu_care_task`: meals, medicine, walks and photos

| Column | Points to | Required | On delete | Meaning |
|---|---|---|---|---|
| `boarding_id` | `pashu_boarding` | Yes | cascade | The stay. Tasks are created with it |
| `done_by_id` | `res_users` | No | set null | Who ticked the task |

## The 13 Odoo tables

These tables have many more columns. This lists the links that matter to us. **Bold** columns are ones we added.

| Table | Use | Column | Points to | Required | On delete |
|---|---|---|---|---|---|
| `res_users` | Logins | `partner_id` | `res_partner` | Yes | restrict |
| `res_partner` | Pet owners | `parent_id` | `res_partner` | No | set null |
| `crm_lead` | Enquiries | `partner_id` | `res_partner` | No | set null |
| `crm_lead` | | **`pet_id`** | `pashu_pet` | No | set null |
| `crm_lead` | | **`clinic_service_id`** | `product_product` | No | set null |
| `hr_employee` | Vets, groomers, caretakers | `user_id` | `res_users` | No | restrict |
| `hr_leave` | Staff leave | `employee_id` | `hr_employee` | Yes | restrict |
| `product_product` | Services, medicines, vaccines, food | `product_tmpl_id` | `product_template` | Yes | cascade |
| `stock_lot` | Medicine batches with expiry dates | `product_id` | `product_product` | Yes | restrict |
| `sale_order` | All charges for one owner | `partner_id` | `res_partner` | Yes | restrict |
| `sale_order` | | `opportunity_id` | `crm_lead` | No | set null |
| `sale_order_line` | One service or item charged | `order_id` | `sale_order` | Yes | cascade |
| `sale_order_line` | | `product_id` | `product_product` | No | restrict |
| `sale_order_line` | | **`pet_id`** | `pashu_pet` | No | restrict |
| `sale_order_line` | | **`appointment_id`** | `pashu_appointment` | No | set null |
| `sale_order_line` | | **`boarding_id`** | `pashu_boarding` | No | set null |
| `stock_picking` | Takes sold items out of stock | `sale_id` | `sale_order` | No | set null |
| `stock_picking` | | `partner_id` | `res_partner` | No | set null |
| `account_move` | Invoices | `partner_id` | `res_partner` | No | restrict |
| `account_payment` | Payments | `partner_id` | `res_partner` | No | restrict |
| `account_payment` | | `move_id` | `account_move` | No | set null |
| `ir_attachment` | Photos and certificates | See below | | | |

`account_payment.move_id` is the payment's own accounting entry, **not** the invoice it pays.

Some links go through Odoo's supporting tables:

| From | To | Through |
|---|---|---|
| `sale_order_line` | `account_move` | `sale_order_line_invoice_rel`, then `account_move_line` |
| `account_move` | `account_payment` | `account_move__account_payment` |
| `stock_picking` | `stock_lot` | `stock_move_line` |
| `product_product` | Name, price, `clinic_type`, `duration_min`, vaccine schedule | `product_template` |

Columns we added that are not links: `clinic_role` and `is_senior` on `hr_employee`; `clinic_type`, `duration_min` and the vaccine schedule on `product_template`; and the caller's pet details on `crm_lead`.

**One company for money and stock.** Bills, invoices, payments, stock, staff and clinic products all have a `company_id`
that points to `res_company`. Ours is called PashuMitra Pet Care. It uses rupees and Indian GST, and Odoo's sample company
uses dollars. Our 9 tables don't have a `company_id`.

**Low stock** comes from Odoo's reordering rules: `stock_warehouse_orderpoint` has a `product_id`, a minimum and a maximum quantity. **High stock** is more than the maximum. The manager's notifications are rows in Odoo's `mail_activity`.

## Links that are not foreign keys

**Attachments.** One file table serves every model, so `ir_attachment` can't have a normal foreign key. It uses two columns:

| `res_model` | `res_id` | Meaning |
|---|---|---|
| `pashu.pet` | 7 | This file belongs to pet 7 |

PostgreSQL doesn't check this link. Odoo does, and it deletes the files when the pet is deleted. Messages and activities on a record work the same way.

**Fields that follow links.** `owner_id` on appointments, visits, vaccinations and stays is a `related` field. It has no column. To find an appointment's owner in SQL, join through `pashu_pet`.

**Leave and appointments.** No column joins `hr_leave` to `pashu_appointment`. Both point to `hr_employee`. When you book, Odoo looks for approved leave for the same person on that day.

## Example: one pet from first call to payment

Yash calls about a puppy called Chiku.

| Step | New row | Links it stores |
|---|---|---|
| 1. Enquiry | `crm_lead` 1 | None yet. Yash's and Chiku's details are typed in |
| 2. Becomes a customer | `res_partner` 50 | None |
| | `pashu_pet` 20 | `owner_id = 50` |
| | `crm_lead` 1 is updated | `partner_id = 50`, `pet_id = 20` |
| 3. Appointment | `pashu_appointment` 30 | `pet_id = 20`, `staff_id`, `room_id`, `service_id`, `lead_id = 1` |
| 4. Vet visit | `pashu_visit` 40 | `appointment_id = 30`, `pet_id = 20`, `vet_id` |
| | `pashu_vaccination` 60 | `visit_id = 40`, `pet_id = 20`, `product_id` |
| 5. Bill | `sale_order` 70 | `partner_id = 50` |
| | `pashu_appointment` 30 is updated | `sale_order_id = 70` |
| | `sale_order_line` rows | `order_id = 70`, `product_id` |
| 6. Invoice and payment | `account_move`, `account_payment` | `partner_id = 50` |

Each step has an API. See [API.md](API.md): `convert`, `free_slots`, `create_bill`, `confirm_bill` and `pay`.

## Rules the database checks

| Table | Rule |
|---|---|
| `pashu_appointment` | The same staff member, pet or consultation room can't have two bookings at the same time |
| `pashu_boarding` | The same kennel or pet can't have two stays on the same dates. Check-out must be after check-in |
| `pashu_visit` | One visit per appointment |
| `pashu_vaccination` | The same vaccine only once a day for each pet. The next dose must be after this one |
| `pashu_prescription` | Quantity must be more than zero |
| `pashu_care_task` | The same task only once at each time |
| `pashu_room`, `pashu_kennel` | No two with the same name |

Cancelled bookings don't block anyone. Missed appointments don't either.

Odoo checks the rules that need more than one table:

- **Appointments:** the right staff and room for the service, opening hours (9 AM to 8 PM), staff leave, and a senior groomer for anxious or reactive pets.
- **Vet visits:** the same pet as the appointment, and a real vet.
- **Vaccinations:** a vaccine that suits the pet, and the same pet as the visit.
- **Boarding:** a dog kennel for dogs and a cat kennel for cats.

## Adding a new link

1. Add a `Many2one` in the model, and choose `ondelete`:
   - `restrict` if this row makes no sense without the other one
   - `cascade` if this row is only a part of the other one
   - `set null` if the link is just extra information
2. Add `index=True` so lookups stay fast.
3. To see the list from the other side, add a `One2many` there.
4. Run `./update.sh pashumitra` in `backend/`. Odoo creates the column and the foreign key.
5. Add it to this file.

To see the real foreign keys of a table:

```bash
cd backend && docker compose exec db psql -U odoo -d hackathon -c '\d pashu_appointment'
```
