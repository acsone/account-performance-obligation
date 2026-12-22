# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class ResCompany(models.Model):
    _inherit = "res.company"

    def _get_perf_obligation_reconcile_accounts(self):
        """Also reconcile the accrued income VAT account and its counterpart
        account, as long as they allow reconciliation."""
        accounts = super()._get_perf_obligation_reconcile_accounts()
        vat_accounts = (
            self.po_income_accrued_vat_account_id
            | self.po_income_accrued_vat_counterpart_account_id
        ).filtered("reconcile")
        return accounts | vat_accounts
