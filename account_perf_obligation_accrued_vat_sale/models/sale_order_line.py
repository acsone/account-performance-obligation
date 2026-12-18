# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _prepare_perf_obligation_vals(self):
        vals = super()._prepare_perf_obligation_vals()
        # The rate is frozen when the obligation is created: it is not
        # computed again once the line is linked to an obligation.
        if not self.perf_obligation_id:
            vals["accrued_vat_rate"] = self._get_perf_obligation_accrued_vat_rate()
        return vals

    def _get_perf_obligation_accrued_vat_rate(self):
        self.ensure_one()
        return self._get_accrued_vat_rate_from_taxes(self.tax_id)
