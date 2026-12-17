# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo.addons.account_perf_obligation_auto_reconcile.tests.common import (
    PerfObligationAutoReconcileCommon,
)
from odoo.addons.queue_job.tests.common import trap_jobs


class TestAccruedVatAutoReconcile(PerfObligationAutoReconcileCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Account = cls.env["account.account"]
        cls.vat_account = Account.create(
            {
                "name": "VAT on accrued income",
                "code": "4458TST",
                "account_type": "liability_current",
                "reconcile": True,
            }
        )
        cls.vat_counterpart_account = Account.create(
            {
                "name": "VAT on accrued income counterpart",
                "code": "4182TST",
                "account_type": "asset_current",
                "reconcile": True,
            }
        )
        cls.vat_accounts = cls.vat_account + cls.vat_counterpart_account
        cls.company.write(
            {
                "po_income_accrued_vat_account_id": cls.vat_account.id,
                "po_income_accrued_vat_counterpart_account_id": (
                    cls.vat_counterpart_account.id
                ),
            }
        )

    def _create_taxed_obligation(self, rate=20.0):
        po = self._create_obligation()
        po.accrued_vat_rate = rate
        return po

    # =========================================================
    # Accounts to reconcile
    # =========================================================

    def test_company_helper_includes_vat_accounts(self):
        self.assertEqual(
            self.company._get_perf_obligation_reconcile_accounts(),
            self.reconcilable_accounts | self.vat_accounts,
        )

    def test_company_helper_excludes_non_reconcilable_vat_account(self):
        self.vat_account.reconcile = False
        accounts = self.company._get_perf_obligation_reconcile_accounts()
        self.assertNotIn(self.vat_account, accounts)
        self.assertIn(self.vat_counterpart_account, accounts)

    # =========================================================
    # Enqueueing
    # =========================================================

    def test_post_enqueues_jobs_for_vat_accounts(self):
        po = self._create_taxed_obligation()
        move = po._recognize(100, "2026-01-31", "Reco")
        self.assertIn(self.vat_account, move.line_ids.account_id)
        with trap_jobs() as trap:
            move.action_post()
            # accrual account + VAT account + VAT counterpart account
            trap.assert_jobs_count(3, only=po._reconcile_balanced_account)
            for account in (
                self.inc_debit_bs,
                self.vat_account,
                self.vat_counterpart_account,
            ):
                trap.assert_enqueued_job(
                    po._reconcile_balanced_account, args=(account,)
                )

    def test_no_vat_job_without_vat_rate(self):
        po = self._create_taxed_obligation(rate=0.0)
        move = po._recognize(100, "2026-01-31", "Reco")
        with trap_jobs() as trap:
            move.action_post()
            trap.assert_jobs_count(1, only=po._reconcile_balanced_account)
            trap.assert_enqueued_job(
                po._reconcile_balanced_account, args=(self.inc_debit_bs,)
            )

    # =========================================================
    # Reconciliation
    # =========================================================

    def _recognize_and_release(self, po):
        """Recognize 100 then bring the recognition back to 0: the accrued
        income, its VAT and the VAT counterpart all return to a zero balance."""
        po._recognize(100, "2026-01-31", "Reco").action_post()
        po._recognize(0, "2026-02-28", "Release").action_post()

    def test_reconcile_vat_accounts_when_balance_is_zero(self):
        po = self._create_taxed_obligation()
        self._recognize_and_release(po)
        for account in (self.vat_account, self.vat_counterpart_account):
            with self.subTest(account=account.code):
                lines = self._get_account_lines(po, account)
                self.assertEqual(len(lines), 2)
                self.assertFalse(any(lines.mapped("reconciled")))

                po._reconcile_balanced_account(account)

                self.assertTrue(all(lines.mapped("reconciled")))
                self.assertEqual(len(lines.full_reconcile_id), 1)

    def test_noop_while_vat_balance_is_not_zero(self):
        po = self._create_taxed_obligation()
        po._recognize(100, "2026-01-31", "Reco").action_post()
        for account in (self.vat_account, self.vat_counterpart_account):
            with self.subTest(account=account.code):
                po._reconcile_balanced_account(account)
                lines = self._get_account_lines(po, account)
                self.assertFalse(any(lines.mapped("reconciled")))
