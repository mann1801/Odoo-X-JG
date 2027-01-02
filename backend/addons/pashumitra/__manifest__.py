{
    'name': 'PashuMitra',
    'summary': 'Pet clinic, grooming and boarding',
    'version': '20.0.3.4.0',
    'author': 'Odoo X JG',
    'category': 'Services',
    'license': 'LGPL-3',
    'depends': [
        'web',
        'portal',           # logins for pet parents
        'auth_signup',      # the link where they choose a password
        'crm',              # enquiries
        'hr_holidays',      # staff and their leave
        'sale_management',  # bills
        'sale_stock',       # stock sold on a bill
        'product_expiry',   # medicine batches with expiry dates
        'l10n_in',          # GST
    ],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',
        'data/sequences.xml',
        'data/rooms_kennels.xml',
        'data/company.xml',
        'data/services.xml',
        'data/clinic_setup.xml',
        'data/stock_notifications.xml',
        'views/pet_views.xml',
        'views/appointment_views.xml',
        'views/visit_views.xml',
        'views/vaccination_views.xml',
        'views/boarding_views.xml',
        'views/setup_views.xml',
        'views/bill_views.xml',
        'views/odoo_app_views.xml',
        'views/menus.xml',
    ],
    'demo': [
        'demo/staff.xml',
        'demo/products.xml',
        'demo/pets.xml',
        'demo/bookings.xml',
        'demo/bills.xml',
    ],
    'application': True,
}
