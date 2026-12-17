# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import _, models
from odoo.exceptions import UserError


class PerfObligation(models.Model):
    _inherit = "perf.obligation"

    def _reconcile_balanced_account(self, account):
        """Reconcile all unreconciled posted lines of ``account`` linked to
        this obligation, if their balance is zero.

        Everything is recomputed at execution time: if the balance is no
        longer zero, nothing is done.
        """
        self.ensure_one()
        self = self.with_company(self.company_id)
        currency = self.company_id.currency_id
        lines = self.env["account.move.line"].search(
            [
                ("perf_obligation_id", "=", self.id),
                ("account_id", "=", account.id),
                ("parent_state", "=", "posted"),
            ]
        )
        if not currency.is_zero(sum(lines.mapped("balance"))):
            return
        to_reconcile = lines.filtered(lambda line: not line.reconciled)
        if len(to_reconcile) < 2:
            return
        # Partially reconciled lines count for their remaining amount. If a
        # line was partially reconciled against lines outside this obligation,
        # a full reconciliation is impossible: leave it to a human.
        if not currency.is_zero(sum(to_reconcile.mapped("amount_residual"))):
            raise UserError(
                _(
                    "Cannot fully reconcile account %(account)s for "
                    "performance obligation %(obligation)s: the residual "
                    "amount of the open lines is not zero (partial "
                    "reconciliation with lines outside the obligation?).",
                    account=account.display_name,
                    obligation=self.display_name,
                )
            )
        to_reconcile.reconcile()
