# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class AccountAccount(models.Model):
    _inherit = "account.account"

    def _performance_obligation_allowed(self):
        """The accrual VAT accounts are always allowed on a performance
        obligation, whatever their account type."""
        if super()._performance_obligation_allowed():
            return True
        # sudo: the user may have no access to every company
        return bool(
            self.env["res.company"]
            .sudo()
            .search_count(
                [
                    "|",
                    ("po_income_accrued_vat_account_id", "=", self.id),
                    ("po_income_accrued_vat_counterpart_account_id", "=", self.id),
                ]
            )
        )
