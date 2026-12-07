# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import Command
from odoo.tests.common import TransactionCase, new_test_user


class TestSaleNotInService(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Test Customer"})
        cls.product_nis = cls.env["product.product"].create(
            {
                "name": "Not in Service Product",
                "type": "service",
                "perf_obligation_sale_auto_create": True,
                "perf_obligation_sale_recognition_method": "at_once",
                "perf_obligation_sale_not_in_service": True,
            }
        )
        cls.product_in_service = cls.env["product.product"].create(
            {
                "name": "In Service Product",
                "type": "service",
                "perf_obligation_sale_auto_create": True,
                "perf_obligation_sale_recognition_method": "at_once",
            }
        )

    def _make_order(self, *lines):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": p.id,
                            "product_uom_qty": qty,
                            "price_unit": price,
                        }
                    )
                    for p, qty, price in lines
                ],
            }
        )

    def test_product_flag_default_is_in_service(self):
        self.assertFalse(self.product_in_service.perf_obligation_sale_not_in_service)
        order = self._make_order((self.product_in_service, 1, 1000.0))
        order.action_confirm()
        self.assertFalse(order.order_line.perf_obligation_id.not_in_service)

    def test_product_flag_creates_not_in_service_obligation(self):
        order = self._make_order((self.product_nis, 1, 1000.0))
        order.action_confirm()
        po = order.order_line.perf_obligation_id
        self.assertEqual(po.state, "open")
        self.assertTrue(po.not_in_service)

    def test_mixed_lines(self):
        order = self._make_order(
            (self.product_nis, 1, 1000.0),
            (self.product_in_service, 1, 500.0),
        )
        order.action_confirm()
        nis_line, in_service_line = order.order_line
        self.assertTrue(nis_line.perf_obligation_id.not_in_service)
        self.assertFalse(in_service_line.perf_obligation_id.not_in_service)

    def test_confirm_by_non_accounting_user(self):
        order = self._make_order((self.product_nis, 1, 1000.0))
        salesman = new_test_user(
            self.env,
            login="perf_obligation_nis_salesman",
            groups="sales_team.group_sale_salesman_all_leads",
        )
        order.with_user(salesman).action_confirm()
        self.assertTrue(order.order_line.perf_obligation_id.not_in_service)

    def test_reconfirm_keeps_obligation_in_service(self):
        """Once put in service, a re-confirmation must not flag it again."""
        order = self._make_order((self.product_nis, 1, 1000.0))
        order.action_confirm()
        po = order.order_line.perf_obligation_id
        po._set_in_service()
        order.with_context(disable_cancel_warning=True).action_cancel()
        order.action_draft()
        order.action_confirm()
        self.assertFalse(po.not_in_service)

    def test_product_flag_change_does_not_affect_existing_obligation(self):
        order = self._make_order((self.product_nis, 1, 1000.0))
        order.action_confirm()
        po = order.order_line.perf_obligation_id
        self.product_nis.perf_obligation_sale_not_in_service = False
        order.order_line._create_or_update_perf_obligation()
        self.assertTrue(po.not_in_service)
