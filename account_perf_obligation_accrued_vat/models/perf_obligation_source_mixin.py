# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import _, models
from odoo.exceptions import ValidationError


class PerfObligationSourceMixin(models.AbstractModel):
    _inherit = "perf.obligation.source.mixin"

    def _get_perf_obligation_accrued_vat_rate(self):
        """Return the VAT rate (in percent) to freeze on the performance
        obligation when it is created from this source.

        Override in source models.
        """
        self.ensure_one()
        return 0.0

    def _get_accrued_vat_rate_from_taxes(self, taxes):
        """Return the VAT rate (in percent) matching the given taxes.

        Only percentage taxes with a positive amount are considered. Several
        of them cannot be combined into a single rate (the second one would
        apply on an amount already including the first), so they are refused.
        """
        self.ensure_one()
        percent_taxes = taxes.filtered(
            lambda tax: tax.amount_type == "percent" and tax.amount > 0
        )
        if len(percent_taxes) > 1:
            raise ValidationError(
                _(
                    "Several percentage taxes (%(taxes)s) are set on "
                    "%(record)s: the VAT on accrued income of a performance "
                    "obligation supports only one.",
                    taxes=", ".join(percent_taxes.mapped("display_name")),
                    record=self._get_source_display_name(),
                )
            )
        return percent_taxes.amount if percent_taxes else 0.0
