# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class ContractLine(models.Model):
    _inherit = "contract.line"

    def _prepare_perf_obligation_vals(self):
        vals = super()._prepare_perf_obligation_vals()
        # The rate is frozen when the obligation is created: it is not
        # computed again once the line is linked to an obligation (this
        # also covers the obligation taken over from a sale order line).
        if not self.perf_obligation_id:
            vals["accrued_vat_rate"] = self._get_perf_obligation_accrued_vat_rate()
        return vals

    def _get_perf_obligation_accrued_vat_rate(self):
        self.ensure_one()
        # Only sale contracts give income obligations.
        if self.contract_id.contract_type != "sale":
            return 0.0
        return self._get_accrued_vat_rate_from_taxes(self._get_perf_obligation_taxes())

    def _get_perf_obligation_fiscal_position(self):
        """Return the fiscal position of the contract, or else the one of
        the customer."""
        self.ensure_one()
        contract = self.contract_id
        if contract.fiscal_position_id:
            return contract.fiscal_position_id
        partner = contract.invoice_partner_id or contract.partner_id
        return (
            self.env["account.fiscal.position"]
            .with_company(contract.company_id)
            ._get_fiscal_position(partner)
        )

    def _get_perf_obligation_taxes(self):
        """Return the taxes the invoice line generated from this contract line
        gets: the sale taxes of the product, mapped by the fiscal position."""
        self.ensure_one()
        company = self.contract_id.company_id
        taxes = self.product_id.with_company(company).taxes_id._filter_taxes_by_company(
            company
        )
        fiscal_position = self._get_perf_obligation_fiscal_position()
        if fiscal_position:
            return fiscal_position.map_tax(taxes)
        return taxes
