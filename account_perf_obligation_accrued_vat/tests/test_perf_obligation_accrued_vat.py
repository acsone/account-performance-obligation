# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestPerfObligationAccruedVat(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.date = fields.Date.today()
        account_model = cls.env["account.account"].with_company(cls.company)
        cls.accrual_account = account_model.create(
            {
                "code": "418100",
                "name": "Accrual",
                "account_type": "asset_current",
                "reconcile": True,
            }
        )
        cls.deferral_account = account_model.create(
            {
                "code": "487000",
                "name": "Deferral",
                "account_type": "liability_current",
                "reconcile": True,
            }
        )
        cls.vat_account = account_model.create(
            {
                "code": "445870",
                "name": "VAT on accrued income",
                "account_type": "liability_current",
                "reconcile": True,
            }
        )
        cls.counterpart_account = account_model.create(
            {
                "code": "418200",
                "name": "VAT on accrued income counterpart",
                "account_type": "asset_current",
                "reconcile": True,
            }
        )
        cls.other_account = account_model.create(
            {"code": "411999", "name": "Other", "account_type": "asset_current"}
        )
        cls.pl_account = cls.company_data["default_account_revenue"]
        cls.invoice_journal = cls.env["account.journal"].create(
            {
                "name": "Simulated invoices",
                "code": "SIMI",
                "type": "general",
                "company_id": cls.company.id,
            }
        )
        cls.company.write(
            {
                "po_income_journal_id": cls.company_data["default_journal_misc"].id,
                "po_income_pl_account_id": cls.pl_account.id,
                "po_income_debit_bs_account_id": cls.accrual_account.id,
                "po_income_credit_bs_account_id": cls.deferral_account.id,
                "po_income_accrued_vat_account_id": cls.vat_account.id,
                "po_income_accrued_vat_counterpart_account_id": (
                    cls.counterpart_account.id
                ),
            }
        )

    def _create_obligation(self, total_amount=500.0, rate=20.0):
        return self.env["perf.obligation"].create(
            {
                "perf_type": "income",
                "total_amount": total_amount,
                "company_id": self.company.id,
                "accrued_vat_rate": rate,
            }
        )

    def _balances(self, move):
        balances = {}
        for line in move.line_ids:
            balances[line.account_id] = (
                balances.get(line.account_id, 0.0) + line.balance
            )
        return balances

    def _recognize(self, obligation, amount, post=True):
        move = obligation._recognize(amount, self.date, "Test")
        if post:
            move.action_post()
        return move

    def _post_invoice(self, obligation, amount):
        move = self.env["account.move"].create(
            {
                "move_type": "entry",
                "date": self.date,
                "journal_id": self.invoice_journal.id,
                "line_ids": [
                    Command.create(
                        {"account_id": self.other_account.id, "debit": amount}
                    ),
                    Command.create(
                        {
                            "account_id": self.pl_account.id,
                            "credit": amount,
                            "perf_obligation_id": obligation.id,
                        }
                    ),
                ],
            }
        )
        move.action_post()
        return move

    def test_vat_lines_added_to_recognition_entry(self):
        obligation = self._create_obligation()
        move = self._recognize(obligation, 100.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.accrual_account], 100.0)
        self.assertEqual(balances[self.pl_account], -100.0)
        self.assertEqual(balances[self.counterpart_account], 20.0)
        self.assertEqual(balances[self.vat_account], -20.0)
        self.assertEqual(len(move.line_ids), 4)
        move.action_post()
        self.assertEqual(move.state, "posted")

    def test_no_vat_without_rate(self):
        obligation = self._create_obligation(rate=0.0)
        move = self._recognize(obligation, 100.0, post=False)
        self.assertEqual(len(move.line_ids), 2)

    def test_no_vat_on_expense_obligation(self):
        obligation = self.env["perf.obligation"].create(
            {
                "perf_type": "expense",
                "total_amount": 500.0,
                "company_id": self.company.id,
                "accrued_vat_rate": 20.0,
            }
        )
        self.company.write(
            {
                "po_expense_journal_id": self.company_data["default_journal_misc"].id,
                "po_expense_pl_account_id": (
                    self.company_data["default_account_expense"].id
                ),
                "po_expense_debit_bs_account_id": self.other_account.id,
                "po_expense_credit_bs_account_id": self.deferral_account.id,
            }
        )
        move = obligation._recognize(100.0, self.date, "Test")
        self.assertNotIn(self.vat_account, move.line_ids.account_id)

    def test_vat_is_recorded_in_delta(self):
        obligation = self._create_obligation()
        self._recognize(obligation, 200.0)
        move = self._recognize(obligation, 300.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.accrual_account], 100.0)
        self.assertEqual(balances[self.vat_account], -20.0)
        self.assertEqual(balances[self.counterpart_account], 20.0)

    def test_draft_entries_are_counted(self):
        """The entries of a schedule generated in advance are all draft:
        the VAT must not be recorded twice."""
        obligation = self._create_obligation()
        self._recognize(obligation, 100.0, post=False)
        move = self._recognize(obligation, 200.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.vat_account], -20.0)

    def test_invoice_releases_vat(self):
        obligation = self._create_obligation()
        self._recognize(obligation, 200.0)
        self._post_invoice(obligation, 120.0)
        move = self._recognize(obligation, 200.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.accrual_account], -120.0)
        # 80 left to invoice: 16 of VAT instead of 40
        self.assertEqual(balances[self.vat_account], 24.0)
        self.assertEqual(balances[self.counterpart_account], -24.0)

    def test_vat_is_zero_when_accrual_is_zero(self):
        obligation = self._create_obligation()
        self._recognize(obligation, 200.0)
        self._post_invoice(obligation, 200.0)
        move = self._recognize(obligation, 200.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.vat_account], 40.0)
        self.assertEqual(balances[self.counterpart_account], -40.0)

    def test_negative_obligation_mirrors_vat(self):
        obligation = self._create_obligation(total_amount=-100.0)
        move = self._recognize(obligation, -100.0, post=False)
        balances = self._balances(move)
        self.assertEqual(balances[self.accrual_account], -100.0)
        self.assertEqual(balances[self.vat_account], 20.0)
        self.assertEqual(balances[self.counterpart_account], -20.0)

    def test_rate_change_adjusts_vat(self):
        obligation = self._create_obligation()
        self._recognize(obligation, 100.0)
        obligation.accrued_vat_rate = 10.0
        move = self._recognize(obligation, 100.0, post=False)
        balances = self._balances(move)
        self.assertEqual(len(move.line_ids), 2)
        self.assertEqual(balances[self.vat_account], 10.0)
        self.assertEqual(balances[self.counterpart_account], -10.0)

    def test_missing_accounts_block_taxed_obligation(self):
        self.company.po_income_accrued_vat_account_id = False
        obligation = self._create_obligation()
        with self.assertRaises(ValidationError):
            obligation._recognize(100.0, self.date, "Test")
        untaxed = self._create_obligation(rate=0.0)
        move = untaxed._recognize(100.0, self.date, "Test")
        self.assertEqual(len(move.line_ids), 2)

    def test_vat_accounts_are_not_unwound(self):
        obligation = self._create_obligation()
        self._recognize(obligation, 100.0)
        balances = obligation._get_bs_balances_by_account(self.date)
        self.assertEqual(balances, {self.accrual_account.id: 100.0})

    def test_update_vals_keeps_the_frozen_rate(self):
        obligation = self._create_obligation()
        obligation._update_vals(
            {"accrued_vat_rate": 5.0, "total_amount": 600.0}, "Source updated"
        )
        self.assertEqual(obligation.accrued_vat_rate, 20.0)
        self.assertEqual(obligation.total_amount, 600.0)

    def test_rate_must_be_a_percentage(self):
        with self.assertRaises(ValidationError):
            self._create_obligation(rate=120.0)

    def test_accounts_must_allow_reconciliation(self):
        with self.assertRaises(ValidationError):
            self.company.po_income_accrued_vat_account_id = self.other_account
        with self.assertRaises(ValidationError):
            self.company.po_income_accrued_vat_counterpart_account_id = self.vat_account

    def test_vat_accounts_allowed_whatever_their_type(self):
        account = (
            self.env["account.account"]
            .with_company(self.company)
            .create(
                {
                    "code": "418300",
                    "name": "Other type",
                    "account_type": "asset_receivable",
                    "reconcile": True,
                }
            )
        )
        self.assertFalse(account._performance_obligation_allowed())
        self.company.po_income_accrued_vat_counterpart_account_id = account
        self.assertTrue(account._performance_obligation_allowed())

    def test_rate_from_taxes(self):
        tax_model = self.env["account.tax"].with_company(self.company)
        vat_20 = tax_model.create(
            {
                "name": "VAT 20",
                "amount_type": "percent",
                "amount": 20.0,
                "type_tax_use": "sale",
            }
        )
        vat_0 = tax_model.create(
            {
                "name": "VAT 0",
                "amount_type": "percent",
                "amount": 0.0,
                "type_tax_use": "sale",
            }
        )
        fixed = tax_model.create(
            {
                "name": "Fixed",
                "amount_type": "fixed",
                "amount": 3.0,
                "type_tax_use": "sale",
            }
        )
        source = self.env["perf.obligation.source.mixin"].new({})
        self.assertEqual(source._get_accrued_vat_rate_from_taxes(vat_20 | vat_0), 20.0)
        self.assertEqual(source._get_accrued_vat_rate_from_taxes(fixed | vat_0), 0.0)
        self.assertEqual(source._get_accrued_vat_rate_from_taxes(vat_0.browse()), 0.0)
        vat_5 = vat_20.copy({"name": "VAT 5", "amount": 5.0})
        with self.assertRaises(ValidationError):
            source._get_accrued_vat_rate_from_taxes(vat_20 | vat_5)
