# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo.addons.queue_job.tests.common import trap_jobs

from .common import PerfObligationAutoReconcileCommon


class TestEnqueue(PerfObligationAutoReconcileCommon):
    """Posting a move enqueues one reconcile job per (obligation, account)."""

    def test_post_enqueues_job_for_the_account(self):
        po = self._create_obligation()
        with trap_jobs() as trap:
            self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
            trap.assert_jobs_count(1, only=po._reconcile_balanced_account)
            trap.assert_enqueued_job(
                po._reconcile_balanced_account, args=(self.inc_credit_bs,)
            )

    def test_all_four_accounts_enqueue(self):
        """Deferred/accrued income and deferred/accrued expense accounts."""
        cases = (
            ("income", self.inc_debit_bs),
            ("income", self.inc_credit_bs),
            ("expense", self.exp_debit_bs),
            ("expense", self.exp_credit_bs),
        )
        for perf_type, account in cases:
            with self.subTest(account=account.code), trap_jobs() as trap:
                po = self._create_obligation(perf_type=perf_type)
                self._post_recognition_move(po, account, 100, 0)
                trap.assert_jobs_count(1, only=po._reconcile_balanced_account)

    def test_move_with_two_accounts_enqueues_one_job_each(self):
        """A single move with a deferred income line and an accrued income
        line triggers the balance check once for each account."""
        po = self._create_obligation()
        with trap_jobs() as trap:
            self._create_and_post_move(
                self.reco_journal,
                [
                    (self.inc_credit_bs, 0, 100, po),
                    (self.inc_debit_bs, 100, 0, po),
                ],
            )
            trap.assert_jobs_count(2, only=po._reconcile_balanced_account)

    def test_same_pair_is_deduplicated(self):
        po = self._create_obligation()
        with trap_jobs() as trap:
            self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
            self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
            trap.assert_jobs_count(1, only=po._reconcile_balanced_account)

    def test_different_obligations_enqueue_distinct_jobs(self):
        po1 = self._create_obligation()
        po2 = self._create_obligation()
        with trap_jobs() as trap:
            self._post_recognition_move(po1, self.inc_credit_bs, 0, 100)
            self._post_recognition_move(po2, self.inc_credit_bs, 0, 100)
            self.assertEqual(len(trap.enqueued_jobs), 2)

    def test_no_job_when_account_is_not_reconcilable(self):
        self.inc_credit_bs.reconcile = False
        po = self._create_obligation()
        with trap_jobs() as trap:
            self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
            trap.assert_jobs_count(0)

    def test_no_job_for_draft_move(self):
        po = self._create_obligation()
        with trap_jobs() as trap:
            self._create_draft_recognition_move(po, self.inc_credit_bs, 0, 100)
            trap.assert_jobs_count(0)

    def test_no_job_for_line_without_obligation(self):
        with trap_jobs() as trap:
            self._create_and_post_move(
                self.reco_journal,
                [
                    (self.inc_credit_bs, 0, 100, False),
                    (self.income_account, 100, 0, False),
                ],
            )
            trap.assert_jobs_count(0)

    def test_no_job_for_unrelated_accounts(self):
        """Invoice lines (receivable, income) are not deferral/accrual
        accounts, even though the receivable account is reconcilable."""
        po = self._create_obligation(total_amount=1000)
        with trap_jobs() as trap:
            self._create_and_post_move(
                self.sale_journal,
                [
                    (self.receivable_account, 1000, 0, False),
                    (self.income_account, 0, 1000, po),
                ],
            )
            trap.assert_jobs_count(0)

    def test_company_helper_keeps_only_reconcilable_accounts(self):
        self.assertEqual(
            self.company._get_perf_obligation_reconcile_accounts(),
            self.reconcilable_accounts,
        )
        self.inc_credit_bs.reconcile = False
        self.assertNotIn(
            self.inc_credit_bs,
            self.company._get_perf_obligation_reconcile_accounts(),
        )
