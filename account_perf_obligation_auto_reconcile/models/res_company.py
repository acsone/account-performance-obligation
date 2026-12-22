# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class ResCompany(models.Model):
    _inherit = "res.company"

    def _get_perf_obligation_reconcile_accounts(self):
        """Return the balance sheet accounts configured for recognition that
        must be reconciled per performance obligation: deferred income,
        accrued income (not yet invoiced), deferred expense and accrued expense.

        Only reconcilable accounts are kept, which makes the feature opt-in per
        account.
        """
        self.ensure_one()
        return (
            self.po_income_debit_bs_account_id
            | self.po_income_credit_bs_account_id
            | self.po_expense_debit_bs_account_id
            | self.po_expense_credit_bs_account_id
        ).filtered("reconcile")
