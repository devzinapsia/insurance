from datetime import date

from freezegun import freeze_time

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import InsuranceCommon


@tagged("post_install", "-at_install")
@freeze_time("2026-06-01")
class TestSettingsAndHideCosts(InsuranceCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.policy = cls._create_policy(
            object_ids=[(0, 0, {"name": "Truck", "sum_insured": 100000})],
            deductible_type="amount",
            deductible_amount=5000,
        )
        cls.see_amounts = cls.env.ref("insurance_management.group_insurance_see_amounts")
        cls.user_group = cls.env.ref("insurance_management.group_insurance_user")

    def _save_settings(self, user=None, **values):
        Settings = self.env["insurance.settings"].with_user(user or self.insurance_manager)
        settings = Settings.create(values)
        settings.action_save()
        return settings

    def test_users_see_amounts_by_default(self):
        self.assertIn(self.see_amounts, self.user_group.all_implied_ids)
        values = self.policy.with_user(self.insurance_user).read(["premium", "premium_total"])[0]
        self.assertEqual(values["premium_total"], 1210.0)

    def test_hide_costs_enforced_on_server(self):
        self._save_settings(hide_costs=True)
        self.assertNotIn(self.see_amounts, self.user_group.all_implied_ids)
        user = self.insurance_user
        self.assertFalse(user.has_group("insurance_management.group_insurance_see_amounts"))
        Policy = self.env["insurance.policy"].with_user(user)
        for fname in ("premium", "premium_total", "sum_insured_total", "deductible_amount", "deductible_percent"):
            with self.subTest(field=fname):
                with self.assertRaises(AccessError):
                    self.policy.with_user(user).read([fname])
                with self.assertRaises(AccessError):
                    Policy.search_read([("id", "=", self.policy.id)], [fname])
                with self.assertRaises(AccessError):
                    Policy.search([(fname, ">", 0)])
        with self.assertRaises(AccessError):
            self.policy.object_ids.with_user(user).read(["sum_insured"])
        with self.assertRaises(AccessError):
            self.policy.with_user(user).write({"premium_total": 1})
        # Other fields stay readable and editable, and views drop the amounts.
        self.policy.with_user(user).write({"note": "<p>ok</p>"})
        arch = Policy.get_view(view_type="form")["arch"]
        self.assertNotIn('name="premium_total"', arch)
        # The administrator always sees them.
        self.assertEqual(self.policy.with_user(self.insurance_manager).read(["premium_total"])[0]["premium_total"], 1210.0)

    def test_see_amounts_per_user_and_back(self):
        self._save_settings(hide_costs=True)
        trusted = new_test_user(
            self.env,
            login="trusted",
            groups="base.group_user,insurance_management.group_insurance_user,insurance_management.group_insurance_see_amounts",
        )
        self.assertEqual(self.policy.with_user(trusted).read(["premium_total"])[0]["premium_total"], 1210.0)
        self._save_settings(hide_costs=False)
        self.assertEqual(self.policy.with_user(self.insurance_user).read(["premium_total"])[0]["premium_total"], 1210.0)

    def test_hidden_amount_trackings(self):
        self.policy.action_confirm()
        self.env.cr.flush()
        self.policy.with_context(insurance_endorsement_write=True).write({"premium_total": 2000, "renewal_type": "renew"})
        self.env.cr.flush()
        self._save_settings(hide_costs=True)
        self.policy.invalidate_recordset(["message_ids"])
        message = self.policy.message_ids[0]
        # Neither the chatter nor a direct read gives the amount to the user.
        for text in (
            self._shown_body(message, self.insurance_user),
            str(message.with_user(self.insurance_user).read(["body"])[0]["body"]),
        ):
            self.assertNotIn("2,000.00", text)
            self.assertNotIn("Total premium", text)
            self.assertIn("(Renewal type)", text)
        self.assertNotIn("2,000.00", str(message.body))
        with self.assertRaises(AccessError):
            message.with_user(self.insurance_user).read(["insurance_restricted_trackings"])
        shown = self._shown_body(message, self.insurance_manager)
        self.assertIn("2,000.00", shown)
        self.assertIn("(Renewal type)", shown)

    def test_message_with_only_hidden_changes(self):
        self.policy.action_confirm()
        self.env.cr.flush()
        self.policy.with_context(insurance_endorsement_write=True).write({"premium_total": 2000})
        self.env.cr.flush()
        self._save_settings(hide_costs=True)
        self.policy.invalidate_recordset(["message_ids"])
        message = self.policy.message_ids[0]
        hidden = self._shown_body(message, self.insurance_user)
        self.assertIn("Restricted information updated", hidden)
        self.assertNotIn("2,000.00", hidden)
        shown = self._shown_body(message, self.insurance_manager)
        self.assertIn("2,000.00", shown)
        self.assertNotIn("Restricted information updated", shown)

    def test_hidden_object_amounts(self):
        self.policy.action_confirm()
        truck = self.policy.object_ids
        self._endorse(
            self.policy, "increase_sum",
            lines=[{"operation": "change", "object_id": truck.id, "sum_insured": 123456, "coverage": "All risks"}],
        )
        self.env.cr.flush()
        self._save_settings(hide_costs=True)
        self.policy.invalidate_recordset(["message_ids"])
        messages = self.policy.message_ids
        hidden = " ".join(self._shown_body(message, self.insurance_user) for message in messages)
        self.assertIn("All risks", hidden)
        self.assertNotIn("123,456.00", hidden)
        shown = " ".join(self._shown_body(message, self.insurance_manager) for message in messages)
        self.assertIn("123,456.00", shown)

    def test_restricted_tracked_fields_use_the_mixin(self):
        """Odoo 20 writes tracked changes in the body: every insurance model
        tracking a field with access groups must keep them apart."""
        for name, model in self.env.items():
            if not name.startswith("insurance.") or model._abstract:
                continue
            restricted = [f.name for f in model._fields.values() if getattr(f, "tracking", None) and f.groups]
            if restricted:
                self.assertTrue(hasattr(model, "_insurance_restricted_trackings"), (name, restricted))

    def test_user_without_amounts_can_still_work(self):
        """Renewing and adding objects copy / log amounts as superuser."""
        self._save_settings(hide_costs=True)
        user = self.insurance_user
        self.policy.action_confirm()
        self._endorse(self.policy, "add_object", user=user, lines=[{"operation": "add", "name": "Van"}])
        self.policy.with_context(insurance_lifecycle_write=True).write({"state": "expiring"})
        action = self.policy.with_user(user).action_renew()
        renewal = self.env["insurance.policy"].browse(action["res_id"])
        self.assertEqual(renewal.deductible_amount, 5000)
        self.assertEqual(sorted(renewal.object_ids.mapped("sum_insured")), [0.0, 100000.0])

    def test_settings_saved_per_company(self):
        self._save_settings(
            alert_days=" 7,30 ,15",
            notify_user_ids=[(6, 0, self.insurance_user.ids)],
            min_duration_months=2,
            max_duration_months=24,
            duration_check="warning",
            coverage_time="0",
            non_renewal_send_mode="automatic",
            non_renewal_days=25,
            batch_size=50,
        )
        company = self.company
        self.assertEqual(company.insurance_alert_days, "30,15,7")
        self.assertEqual(company.insurance_notify_user_ids, self.insurance_user)
        self.assertEqual(
            (company.insurance_min_duration_months, company.insurance_max_duration_months), (2, 24)
        )
        self.assertEqual(company.insurance_duration_check, "warning")
        self.assertEqual(company.insurance_coverage_time, "0")
        self.assertEqual(company.insurance_non_renewal_send_mode, "automatic")
        self.assertEqual(company.insurance_non_renewal_days, 25)
        self.assertEqual(
            self.env["ir.config_parameter"].sudo().get_int("insurance_management.cron_batch_size"), 50
        )
        # New policies take the non-renewal defaults of the company.
        new_policy = self._create_policy(policy_number="NEW")
        self.assertEqual((new_policy.non_renewal_send_mode, new_policy.non_renewal_days), ("automatic", 25))
        # The form reads them back.
        settings = self.env["insurance.settings"].with_user(self.insurance_manager).create({})
        self.assertEqual(settings.alert_days, "30,15,7")
        self.assertTrue(settings.duration_check == "warning" and not settings.hide_costs)

    def test_only_administrator_changes_settings(self):
        with self.assertRaises(AccessError):
            self._save_settings(user=self.insurance_user, alert_days="5")
        with self.assertRaises(AccessError):
            self.env["insurance.settings"].with_user(self.insurance_manager).create({}).with_user(
                self.insurance_user
            ).action_save()

    def test_coverage_time_in_emails(self):
        self.assertIn("12:00", self.policy._get_mail_validity())
        self.company.insurance_coverage_time = "0"
        text = self.policy.with_context(lang="en_US")._get_mail_validity()
        self.assertIn("0:00", text)
        self.assertEqual(self.policy.date_to, date(2026, 12, 31))
        self.assertIn("2027", text, "With 0:00 the coverage ends at 0:00 of the day after")
