# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models

from odoo.addons.queue_job.job import identity_exact


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        posted._enqueue_perf_obligation_reconcile()
        return posted

    def _enqueue_perf_obligation_reconcile(self):
        """Enqueue one job per (performance obligation, account) found on the
        lines of these moves, for the accrual/deferral accounts."""
        pairs = set()
        for move in self:
            accounts = move.company_id._get_perf_obligation_reconcile_accounts()
            if not accounts:
                continue
            for line in move.line_ids:
                if line.perf_obligation_id and line.account_id in accounts:
                    pairs.add((line.perf_obligation_id, line.account_id))
        for obligation, account in pairs:
            obligation.with_delay(
                identity_key=identity_exact,
                description=(
                    f"Reconcile {account.display_name} "
                    f"for {obligation.display_name}"
                ),
            )._reconcile_balanced_account(account)
