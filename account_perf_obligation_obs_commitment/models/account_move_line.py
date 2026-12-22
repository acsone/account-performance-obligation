# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _get_obligations_to_mark(self):
        # Off-balance sheet lines have no impact on recognition
        return self.filtered(
            lambda line: line.account_id.account_type != "off_balance"
        ).perf_obligation_id
