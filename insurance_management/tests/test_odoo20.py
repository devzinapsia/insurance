from freezegun import freeze_time

from odoo.tests import HttpCase, tagged

from .common import InsuranceCommon

BROWSER_CODE = """
(async () => {
    const until = async (check, what) => {
        for (let attempt = 0; attempt < 200; attempt++) {
            const result = check();
            if (result) {
                return result;
            }
            await new Promise((resolve) => setTimeout(resolve, 50));
        }
        throw new Error("Timeout: " + what);
    };
    const chatter = () => document.querySelector(".o-mail-Chatter")?.textContent.replaceAll("\\u00a0", " ") || "";
    try {
        %s
        console.log("test successful");
    } catch (error) {
        console.error("Scenario failed: " + error.message);
    }
})();
"""


@tagged("post_install", "-at_install")
@freeze_time("2026-06-01")
class TestOdoo20(InsuranceCommon):
    """What changed in Odoo 20 around this module."""

    def test_accounting_defaults_with_one_value_given(self):
        """Giving one of the defaults at creation keeps the other ones."""
        mode = self.env["insurance.payment.mode"].create(
            {"name": "Manual", "payment_type": "manual", "company_id": self.company.id}
        )
        self.company.write(
            {
                "insurance_billing_mode": "installment",
                "insurance_accrual_method": "none",
                "insurance_default_payment_mode_id": mode.id,
            }
        )
        expected = {"billing_mode": "installment", "accrual_method": "none", "payment_mode_id": mode}
        given = {"billing_mode": "policy", "accrual_method": "module", "payment_mode_id": False}
        for name, value in given.items():
            with self.subTest(given=name):
                policy = self._create_policy(policy_number=f"DEF-{name}", **{name: value})
                self.assertEqual(policy[name] or False, value)
                for other in set(expected) - {name}:
                    self.assertEqual(policy[other], expected[other], other)

    def test_import_finds_partner_by_cuil(self):
        """The CUIL of a person is no longer stored in the VAT field."""
        if "AR_CUIL" not in self.env["res.partner"]._get_all_additional_identifiers_metadata():
            self.skipTest("The CUIL needs the Argentine localization")
        self.producer.country_id = self.env.ref("base.ar")
        self.producer.additional_identifiers = {"AR_CUIL": "20123456786"}
        record = self.env["insurance.import"].create({"name": "Load", "company_id": self.company.id})
        line = self.env["insurance.import.line"].create({"import_id": record.id})
        for value in ("20123456786", "20-12345678-6"):
            self.assertEqual(line._find_partner(value, "is_insurance_producer", "producer"), self.producer)

    def test_company_rules_on_every_access(self):
        """The records of another company stay out of reach."""
        other = self.env["res.company"].create({"name": "Other company"})
        policy = self._create_policy(company_id=other.id, policy_number="OTHER")
        for user in (self.insurance_user, self.insurance_manager):
            self.assertFalse(self.env["insurance.policy"].with_user(user).search([("id", "=", policy.id)]))
        mine = self._create_policy(policy_number="MINE")
        self.assertTrue(self.env["insurance.policy"].with_user(self.insurance_user).search([("id", "=", mine.id)]))


@tagged("post_install", "-at_install")
class TestOdoo20Chatter(InsuranceCommon, HttpCase):
    """The amounts hidden to the users are not shown in the chatter either."""

    def test_amounts_in_the_chatter(self):
        policy = self._create_policy()
        policy.action_confirm()
        self.env.cr.flush()
        policy.with_context(insurance_endorsement_write=True).write({"premium_total": 98765, "renewal_type": "renew"})
        self.env.cr.flush()
        self.env.ref("insurance_management.group_insurance_user")._remove_group(
            self.env.ref("insurance_management.group_insurance_see_amounts")
        )
        action = self.env.ref("insurance_management.insurance_policy_action")
        for user, visible in ((self.insurance_user, "false"), (self.insurance_manager, "true")):
            with self.subTest(user=user.login):
                if "color_scheme" in user.res_users_settings_id:  # Enterprise only
                    user.res_users_settings_id.color_scheme = "light"
                self.browser_js(
                    f"/odoo/action-{action.id}/{policy.id}",
                    BROWSER_CODE % f"""
                        await until(() => chatter().includes("Renewal type"), "logged change");
                        if (chatter().includes("98,765.00") !== {visible}) {{
                            throw new Error("wrong amounts: " + chatter());
                        }}
                    """,
                    ready="!!document.querySelector('.o_form_view')",
                    login=user.login,
                )
