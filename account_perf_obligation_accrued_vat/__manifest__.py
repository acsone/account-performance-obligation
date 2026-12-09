# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

{
    "name": "Performance Obligations - Accrued Income VAT",
    "summary": """VAT on accrued income (invoices to be issued) generated with the
    income recognition entries of performance obligations""",
    "version": "18.0.1.0.0",
    "category": "Accounting",
    "license": "LGPL-3",
    "author": "ACSONE SA/NV",
    "website": "https://github.com/acsone/account-performance-obligation",
    "depends": [
        "account_perf_obligation",
    ],
    "data": [
        "views/res_config_settings.xml",
        "views/perf_obligation.xml",
    ],
    "demo": [
        "demo/account_perf_obligation_accrued_vat_demo.xml",
    ],
}
