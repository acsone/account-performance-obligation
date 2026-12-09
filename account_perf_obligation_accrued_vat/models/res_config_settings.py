# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    po_income_accrued_vat_account_id = fields.Many2one(
        related="company_id.po_income_accrued_vat_account_id",
        readonly=False,
    )
    po_income_accrued_vat_counterpart_account_id = fields.Many2one(
        related="company_id.po_income_accrued_vat_counterpart_account_id",
        readonly=False,
    )
