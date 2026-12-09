# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    po_income_accrued_vat_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Income Accrual VAT Account",
        domain="[('reconcile', '=', True), ('deprecated', '=', False)]",
        help="Balance sheet account on which the VAT on accrued income is "
        "recorded. It must allow reconciliation.",
    )
    po_income_accrued_vat_counterpart_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Income Accrual VAT Counterpart Account",
        domain="[('reconcile', '=', True), ('deprecated', '=', False)]",
        help="Balance sheet account used as counterpart of the VAT on "
        "accrued income. It must allow reconciliation.",
    )

    @api.constrains(
        "po_income_accrued_vat_account_id",
        "po_income_accrued_vat_counterpart_account_id",
    )
    def _check_po_income_accrued_vat_accounts(self):
        for company in self:
            vat_account = company.po_income_accrued_vat_account_id
            counterpart = company.po_income_accrued_vat_counterpart_account_id
            for account in vat_account | counterpart:
                if not account.reconcile:
                    raise ValidationError(
                        _(
                            "Account '%(account)s' must allow reconciliation to be "
                            "used for the VAT on accrued income.",
                            account=account.display_name,
                        )
                    )
            if vat_account and vat_account == counterpart:
                raise ValidationError(
                    _(
                        "The accrual VAT account and its counterpart account "
                        "must be different."
                    )
                )
