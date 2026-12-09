# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_is_zero, float_round


class PerfObligation(models.Model):
    _inherit = "perf.obligation"

    accrued_vat_rate = fields.Float(
        string="Accrued Income VAT Rate (%)",
        digits=(16, 4),
        tracking=True,
        help="VAT rate applied on the accrued income (invoices to be issued) "
        "balance of this performance obligation. It is set when the "
        "performance obligation is created from its source and is not "
        "updated afterwards: change it here if the VAT of the source changes. "
        "Without rate, no VAT is recorded.",
    )

    @api.constrains("accrued_vat_rate")
    def _check_accrued_vat_rate(self):
        for rec in self:
            if not 0.0 <= rec.accrued_vat_rate <= 100.0:
                raise ValidationError(
                    _(
                        "The accrued income VAT rate must be between 0 and 100 "
                        "on performance obligation %(name)s.",
                        name=rec.display_name,
                    )
                )

    def _get_recognition_trigger_fields(self):
        return [*super()._get_recognition_trigger_fields(), "accrued_vat_rate"]

    def _update_vals(self, vals, reason, auto_reopen=False):
        # The rate is frozen when the obligation is created: the values
        # synchronized from the sources never update it.
        vals = {k: v for k, v in vals.items() if k != "accrued_vat_rate"}
        return super()._update_vals(vals, reason, auto_reopen=auto_reopen)

    # ------------------------------------------------------------------
    # Accrued income VAT
    # ------------------------------------------------------------------

    def _get_accrued_vat_accounts(self):
        """Return the accrual VAT account and its counterpart account of
        the company, as a single recordset."""
        self.ensure_one()
        company = self.company_id
        return (
            company.po_income_accrued_vat_account_id
            | company.po_income_accrued_vat_counterpart_account_id
        )

    def _get_bs_balances_by_account(self, date):
        # The VAT lines are not part of the accrual / deferral amounts:
        # they must not be unwound with them.
        balances = super()._get_bs_balances_by_account(date)
        for account in self._get_accrued_vat_accounts():
            balances.pop(account.id, None)
        return balances

    def _get_balances_by_account(self, date, accounts):
        """Return {account_id: balance} of the draft and posted journal items
        of this obligation on the given accounts, up to the given date."""
        self.ensure_one()
        balance_per_account = self.env["account.move.line"]._read_group(
            domain=[
                ("perf_obligation_id", "=", self.id),
                ("parent_state", "in", ("draft", "posted")),
                ("date", "<=", date),
                ("account_id", "in", accounts.ids),
            ],
            groupby=["account_id"],
            aggregates=["balance:sum"],
        )
        return {account.id: balance for account, balance in balance_per_account}

    def _build_recognition_lines(self, amount_to_recognize, date, config, precision):
        lines = super()._build_recognition_lines(
            amount_to_recognize, date, config, precision
        )
        if self.perf_type != "income":
            return lines
        return lines + self._build_accrued_vat_lines(date, lines, precision)

    def _build_accrued_vat_lines(self, date, recognition_lines, precision):
        """Return the VAT on accrued income lines to add to the recognition
        entry made of *recognition_lines*.

        The VAT is computed in delta:
          F = accrual balance once the entry is taken into account
          expected VAT = F * rate (credit balance on the VAT account)
          to record = expected VAT - VAT already recorded

        The existing balances include the draft entries up to *date*, so that
        the entries of a schedule generated in advance do not ignore each
        other. The lines of the entry are balanced: the VAT account and its
        counterpart always get the same amount.
        """
        self.ensure_one()
        company = self.company_id
        vat_account = company.po_income_accrued_vat_account_id
        counterpart_account = company.po_income_accrued_vat_counterpart_account_id
        rate = self.accrued_vat_rate
        if not (vat_account and counterpart_account):
            if not rate:
                return []
            missing = [
                self.env["res.company"]._fields[field_name].string
                for field_name in (
                    "po_income_accrued_vat_account_id",
                    "po_income_accrued_vat_counterpart_account_id",
                )
                if not company[field_name]
            ]
            raise ValidationError(
                _(
                    "Missing accrued income VAT configuration on company "
                    "'%(company)s': %(fields)s",
                    company=company.name,
                    fields=", ".join(missing),
                )
            )
        # The accrual account holds a negative (credit) balance for a
        # negative obligation: the VAT is then the mirror image.
        accrual_account = company.po_income_debit_bs_account_id
        balances = self._get_balances_by_account(date, accrual_account | vat_account)
        accrual_balance = balances.get(accrual_account.id, 0.0) + sum(
            line["debit"] - line["credit"]
            for line in recognition_lines
            if line["account_id"] == accrual_account.id
        )
        expected_vat_balance = -float_round(
            accrual_balance * rate / 100.0, precision_rounding=precision
        )
        amount = float_round(
            expected_vat_balance - balances.get(vat_account.id, 0.0),
            precision_rounding=precision,
        )
        if float_is_zero(amount, precision_rounding=precision):
            return []
        debit, credit = (amount, 0.0) if amount > 0 else (0.0, -amount)
        return [
            self._make_line(vat_account.id, debit=debit, credit=credit),
            self._make_line(counterpart_account.id, debit=credit, credit=debit),
        ]
