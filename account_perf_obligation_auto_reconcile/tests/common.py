# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import Command

from odoo.addons.account_perf_obligation.tests.common import PerfObligationCommon


class PerfObligationAutoReconcileCommon(PerfObligationCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The recognition balance sheet accounts are not reconcilable by
        # default: the feature is opt-in per account.
        cls.reconcilable_accounts = (
            cls.inc_debit_bs + cls.inc_credit_bs + cls.exp_debit_bs + cls.exp_credit_bs
        )
        cls.reconcilable_accounts.write({"reconcile": True})

    def _get_recognition_specs(self, obligation, account, debit, credit):
        """Line specs of a balanced recognition entry: one line on ``account``
        and its counterpart on the P&L recognition account."""
        pl_account = self.inc_pl if obligation.perf_type == "income" else self.exp_pl
        return [
            (account, debit, credit, obligation),
            (pl_account, credit, debit, obligation),
        ]

    def _get_recognition_journal(self, obligation):
        if obligation.perf_type == "income":
            return self.reco_journal
        return self.exp_reco_journal

    def _post_recognition_move(
        self, obligation, account, debit, credit, date="2026-01-31"
    ):
        return self._create_and_post_move(
            self._get_recognition_journal(obligation),
            self._get_recognition_specs(obligation, account, debit, credit),
            date=date,
        )

    def _create_draft_recognition_move(
        self, obligation, account, debit, credit, date="2026-02-28"
    ):
        return self.env["account.move"].create(
            {
                "journal_id": self._get_recognition_journal(obligation).id,
                "date": date,
                "line_ids": [
                    Command.create(
                        {
                            "account_id": acc.id,
                            "debit": deb,
                            "credit": cre,
                            "name": "Test",
                            "perf_obligation_id": po.id if po else False,
                        }
                    )
                    for acc, deb, cre, po in self._get_recognition_specs(
                        obligation, account, debit, credit
                    )
                ],
            }
        )

    def _get_account_lines(self, obligation, account):
        return self.env["account.move.line"].search(
            [
                ("perf_obligation_id", "=", obligation.id),
                ("account_id", "=", account.id),
            ],
            order="id",
        )
