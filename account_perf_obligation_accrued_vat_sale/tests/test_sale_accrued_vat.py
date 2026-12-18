# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestSaleAccruedVat(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tax_model = cls.env["account.tax"].with_company(cls.company_data["company"])
        cls.vat_20 = tax_model.create(
            {
                "name": "VAT 20",
                "amount_type": "percent",
                "amount": 20.0,
                "type_tax_use": "sale",
            }
        )
        cls.vat_5 = tax_model.create(
            {
                "name": "VAT 5",
                "amount_type": "percent",
                "amount": 5.0,
                "type_tax_use": "sale",
            }
        )
        cls.vat_0 = tax_model.create(
            {
                "name": "VAT 0",
                "amount_type": "percent",
                "amount": 0.0,
                "type_tax_use": "sale",
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Service",
                "type": "service",
                "list_price": 100.0,
                "taxes_id": [Command.set(cls.vat_20.ids)],
                "perf_obligation_sale_auto_create": True,
                "perf_obligation_sale_recognition_method": "at_once",
            }
        )

    def _create_order(self, taxes=None):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner_a.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": 1.0,
                            "price_unit": 100.0,
                        }
                    )
                ],
            }
        )
        if taxes is not None:
            order.order_line.tax_id = taxes
        return order

    def test_rate_comes_from_the_order_line_tax(self):
        order = self._create_order()
        order.action_confirm()
        obligation = order.order_line.perf_obligation_id
        self.assertTrue(obligation)
        self.assertEqual(obligation.accrued_vat_rate, 20.0)

    def test_no_tax_means_no_rate(self):
        order = self._create_order(taxes=self.env["account.tax"])
        order.action_confirm()
        self.assertEqual(order.order_line.perf_obligation_id.accrued_vat_rate, 0.0)

    def test_zero_percent_tax_means_no_rate(self):
        order = self._create_order(taxes=self.vat_0)
        order.action_confirm()
        self.assertEqual(order.order_line.perf_obligation_id.accrued_vat_rate, 0.0)

    def test_several_percent_taxes_are_refused(self):
        order = self._create_order(taxes=self.vat_20 | self.vat_5)
        with self.assertRaises(ValidationError):
            order.action_confirm()

    def test_rate_is_frozen(self):
        order = self._create_order()
        order.action_confirm()
        line = order.order_line
        obligation = line.perf_obligation_id
        line.tax_id = self.vat_5
        line._create_or_update_perf_obligation()
        self.assertEqual(line.perf_obligation_id, obligation)
        self.assertEqual(obligation.accrued_vat_rate, 20.0)
