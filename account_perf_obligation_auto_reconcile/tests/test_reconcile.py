# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from unittest.mock import patch

from odoo.exceptions import UserError

from .common import PerfObligationAutoReconcileCommon


class TestReconcile(PerfObligationAutoReconcileCommon):
    """Behavior of the job: `_reconcile_balanced_account`."""

    def test_reconcile_when_balance_is_zero(self):
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        lines = self._get_account_lines(po, self.inc_credit_bs)
        self.assertEqual(len(lines), 2)
        self.assertFalse(any(lines.mapped("reconciled")))

        po._reconcile_balanced_account(self.inc_credit_bs)

        self.assertTrue(all(lines.mapped("reconciled")))
        self.assertEqual(len(lines.full_reconcile_id), 1)

    def test_reconcile_expense_accounts(self):
        po = self._create_obligation(perf_type="expense")
        self._post_recognition_move(po, self.exp_credit_bs, 0, 100)
        self._post_recognition_move(po, self.exp_credit_bs, 100, 0)
        po._reconcile_balanced_account(self.exp_credit_bs)
        lines = self._get_account_lines(po, self.exp_credit_bs)
        self.assertTrue(all(lines.mapped("reconciled")))

    def test_single_reconcile_for_all_open_lines(self):
        """All the open lines of the (obligation, account) pair are matched
        together, not by pairs."""
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 0, 50)
        self._post_recognition_move(po, self.inc_credit_bs, 150, 0)
        po._reconcile_balanced_account(self.inc_credit_bs)
        lines = self._get_account_lines(po, self.inc_credit_bs)
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(lines.mapped("reconciled")))
        self.assertEqual(len(lines.full_reconcile_id), 1)

    def test_noop_when_balance_is_not_zero(self):
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 40, 0)
        po._reconcile_balanced_account(self.inc_credit_bs)
        lines = self._get_account_lines(po, self.inc_credit_bs)
        self.assertFalse(any(lines.mapped("reconciled")))
        self.assertFalse(lines.full_reconcile_id)

    def test_draft_lines_are_ignored_in_balance(self):
        """Only posted lines count: a draft line that would balance the
        account does not trigger the reconciliation."""
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._create_draft_recognition_move(po, self.inc_credit_bs, 100, 0)
        po._reconcile_balanced_account(self.inc_credit_bs)
        posted_line = self._get_account_lines(po, self.inc_credit_bs).filtered(
            lambda line: line.parent_state == "posted"
        )
        self.assertFalse(posted_line.reconciled)

    def test_other_accounts_and_obligations_are_untouched(self):
        po = self._create_obligation()
        other_po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        # Balanced too, but on another account / another obligation.
        self._post_recognition_move(po, self.inc_debit_bs, 100, 0)
        self._post_recognition_move(po, self.inc_debit_bs, 0, 100)
        self._post_recognition_move(other_po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(other_po, self.inc_credit_bs, 100, 0)

        po._reconcile_balanced_account(self.inc_credit_bs)

        self.assertTrue(
            all(self._get_account_lines(po, self.inc_credit_bs).mapped("reconciled"))
        )
        self.assertFalse(
            any(self._get_account_lines(po, self.inc_debit_bs).mapped("reconciled"))
        )
        self.assertFalse(
            any(
                self._get_account_lines(other_po, self.inc_credit_bs).mapped(
                    "reconciled"
                )
            )
        )

    def test_partially_reconciled_lines_are_taken_for_remaining_amount(self):
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        self._post_recognition_move(po, self.inc_credit_bs, 0, 60)
        self._post_recognition_move(po, self.inc_credit_bs, 0, 40)
        line_debit, line_credit_60, line_credit_40 = self._get_account_lines(
            po, self.inc_credit_bs
        )
        (line_debit + line_credit_60).reconcile()
        self.assertFalse(line_debit.reconciled)
        self.assertAlmostEqual(line_debit.amount_residual, 40.0)

        po._reconcile_balanced_account(self.inc_credit_bs)

        lines = line_debit + line_credit_60 + line_credit_40
        self.assertTrue(all(lines.mapped("reconciled")))
        self.assertEqual(len(lines.full_reconcile_id), 1)

    def test_already_reconciled_is_noop(self):
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        po._reconcile_balanced_account(self.inc_credit_bs)
        lines = self._get_account_lines(po, self.inc_credit_bs)
        full_reconcile = lines.full_reconcile_id
        # Second run: nothing left to reconcile, no error, same matching.
        po._reconcile_balanced_account(self.inc_credit_bs)
        self.assertEqual(lines.full_reconcile_id, full_reconcile)

    def test_noop_without_lines(self):
        po = self._create_obligation()
        po._reconcile_balanced_account(self.inc_credit_bs)

    def test_error_when_residual_is_not_zero(self):
        """The obligation balance is zero but a line was partially reconciled
        with a line outside the obligation: a full reconciliation is
        impossible, the job must fail for a manual follow-up."""
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        outside_move = self._create_and_post_move(
            self.reco_journal,
            [
                (self.inc_credit_bs, 0, 30, False),
                (self.income_account, 30, 0, False),
            ],
        )
        line_debit = self._get_account_lines(po, self.inc_credit_bs)[0]
        outside_line = outside_move.line_ids.filtered(
            lambda line: line.account_id == self.inc_credit_bs
        )
        (line_debit + outside_line).reconcile()
        self.assertAlmostEqual(line_debit.amount_residual, 70.0)

        with self.assertRaisesRegex(UserError, "residual amount"):
            po._reconcile_balanced_account(self.inc_credit_bs)

    def test_error_when_account_is_not_reconcilable(self):
        """If the account is no longer reconcilable when the job runs, Odoo
        refuses the reconciliation and the job fails."""
        self.inc_credit_bs.reconcile = False
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        with self.assertRaisesRegex(UserError, "does not allow reconciliation"):
            po._reconcile_balanced_account(self.inc_credit_bs)

    def test_reconciliation_does_not_flag_obligation(self):
        """Reconciling does not change recognized amounts: it must not flag
        the schedule for regeneration."""
        po = self._create_obligation()
        self._post_recognition_move(po, self.inc_credit_bs, 0, 100)
        self._post_recognition_move(po, self.inc_credit_bs, 100, 0)
        self.assertFalse(po.schedule_needs_regeneration)
        with patch.object(type(po), "_supports_schedule", return_value=True):
            po._reconcile_balanced_account(self.inc_credit_bs)
        self.assertFalse(po.schedule_needs_regeneration)
