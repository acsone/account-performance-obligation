# Copyright 2026 ACSONE SA/NV
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestContractAccruedVat(AccountTestInvoicingCommon):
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
        cls.product = cls.env["product.product"].create(
            {
                "name": "Service",
                "type": "service",
                "list_price": 100.0,
                "taxes_id": [Command.set(cls.vat_20.ids)],
            }
        )
        # Export: the 20 % VAT is removed
        cls.export_position = cls.env["account.fiscal.position"].create(
            {
                "name": "Export",
                "tax_ids": [Command.create({"tax_src_id": cls.vat_20.id})],
            }
        )

    def _create_contract(self, **contract_vals):
        vals = {
            "name": "Test contract",
            "partner_id": self.partner_a.id,
            "line_recurrence": True,
            "contract_line_ids": [
                Command.create(
                    {
                        "product_id": self.product.id,
                        "name": "Service",
                        "quantity": 1.0,
                        "uom_id": self.product.uom_id.id,
                        "price_unit": 100.0,
                        "recurring_rule_type": "monthly",
                        "recurring_interval": 1,
                        "date_start": "2026-01-01",
                        "date_end": "2026-12-31",
                        "perf_obligation_auto_create": True,
                    }
                )
            ],
        }
        vals.update(contract_vals)
        return self.env["contract.contract"].create(vals)

    def test_rate_comes_from_the_product_taxes(self):
        contract = self._create_contract()
        obligation = contract.contract_line_ids.perf_obligation_id
        self.assertTrue(obligation)
        self.assertEqual(obligation.accrued_vat_rate, 20.0)

    def test_contract_fiscal_position_is_applied(self):
        contract = self._create_contract(fiscal_position_id=self.export_position.id)
        obligation = contract.contract_line_ids.perf_obligation_id
        self.assertEqual(obligation.accrued_vat_rate, 0.0)

    def test_customer_fiscal_position_is_the_fallback(self):
        self.partner_a.property_account_position_id = self.export_position
        contract = self._create_contract()
        self.assertFalse(contract.fiscal_position_id)
        obligation = contract.contract_line_ids.perf_obligation_id
        self.assertEqual(obligation.accrued_vat_rate, 0.0)

    def test_several_percent_taxes_are_refused(self):
        self.product.taxes_id = self.vat_20 | self.vat_5
        with self.assertRaises(ValidationError):
            self._create_contract()

    def test_purchase_contract_has_no_rate(self):
        contract = self._create_contract(contract_type="purchase")
        obligation = contract.contract_line_ids.perf_obligation_id
        self.assertEqual(obligation.perf_type, "expense")
        self.assertEqual(obligation.accrued_vat_rate, 0.0)

    def test_rate_is_frozen(self):
        contract = self._create_contract()
        line = contract.contract_line_ids
        obligation = line.perf_obligation_id
        self.product.taxes_id = self.vat_5
        line.price_unit = 150.0
        self.assertEqual(line.perf_obligation_id, obligation)
        self.assertEqual(obligation.accrued_vat_rate, 20.0)
