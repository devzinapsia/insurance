from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOdoo20(TransactionCase):
    def test_views_load(self):
        """Every view of the module loads."""
        data = self.env["ir.model.data"].search([("module", "=", "insurance_management_account_accountant"), ("model", "=", "ir.ui.view")])
        views = self.env["ir.ui.view"].browse(data.mapped("res_id"))
        self.assertTrue(views)
        for view in views.filtered("model"):
            root = view if view.mode == "primary" else view.inherit_id
            with self.subTest(view=view.name):
                self.assertTrue(self.env[view.model].get_view(root.id, root.type)["arch"])
