# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _prepare_perf_obligation_vals(self):
        vals = super()._prepare_perf_obligation_vals()
        # Only at creation: an update from the line must not reset it.
        if not self.perf_obligation_id:
            vals["not_in_service"] = self.product_id.perf_obligation_sale_not_in_service
        return vals
