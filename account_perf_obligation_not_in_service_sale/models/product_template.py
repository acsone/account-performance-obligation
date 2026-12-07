# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    perf_obligation_sale_not_in_service = fields.Boolean(
        string="Create as Not in Service",
        default=False,
        tracking=True,
        help="If checked, the performance obligations automatically created "
        "from sale order lines of this product are flagged as not in service. "
        "They have to be put in service when the service really starts.",
    )
