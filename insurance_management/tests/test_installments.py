from datetime import date

from dateutil.relativedelta import relativedelta

from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger

from .common_accounting import InsuranceAccountingCommon


@tagged("post_install", "-at_install")
class TestInstallments(InsuranceAccountingCommon):
    def test_equal_installments_last_absorbs_rounding(self):
        policy = self._policy(premium=1000.0, premium_total=1000.0)
        installments = self._installments(policy, count=3)
        self.assertEqual(installments.mapped("amount"), [333.33, 333.33, 333.34])
        self.assertEqual(installments.mapped("name"), ["1/3", "2/3", "3/3"])
        self.assertEqual(
            installments.mapped("due_date"),
            [date(self.year, 1, 1), date(self.year, 2, 1), date(self.year, 3, 1)],
        )
        self.assertEqual(set(installments.mapped("state")), {"pending"})
        self.assertEqual(installments.payment_mode_id, self.debit_mode, "Payment mode of the policy")
        self.assertEqual(policy.installment_count, 3)
        self.assertEqual(policy.installment_difference, 0.0)

    def test_installments_editable_until_billed(self):
        policy = self._policy()
        installments = self._installments(policy, count=2)
        # The insurer billed pro rata: the amounts are edited by hand.
        installments[0].amount = 700000.0
        installments[1].amount = 500000.0
        self.assertEqual(policy.installment_difference, 0.0)
        installments[0].amount = 600000.0
        self.assertEqual(policy.installment_difference, 100000.0, "The difference shows until it is fixed")
        with self.assertRaises(ValidationError):
            installments[0].amount = 0.0
        # Regenerating replaces the installments not billed yet.
        installments = self._installments(policy, count=4)
        self.assertEqual(policy.installment_count, 4)
        self._post_bill(policy)
        self.assertTrue(all(installments.mapped("is_locked")))
        with self.assertRaises(UserError):
            installments[0].amount = 1.0
        with self.assertRaises(UserError):
            installments[0].due_date = date(self.year, 6, 1)
        with self.assertRaises(UserError):
            self._installments(policy, count=12)
        with self.assertRaises(UserError):
            installments[0].unlink()
        # The payment mode can still change.
        installments[1].payment_mode_id = self.manual_mode

    def test_generator_wizard_defaults(self):
        policy = self._policy()
        action = policy.action_open_installment_generator()
        wizard = self.env[action["res_model"]].with_context(action["context"]).create({})
        self.assertEqual(wizard.count, 12)
        self.assertEqual(wizard.first_due_date, policy.date_from)
        self.assertEqual(wizard.total_amount, 1200000.0)
        self.assertEqual(wizard.payment_mode_id, self.debit_mode)
        wizard.count = 6
        wizard.action_generate()
        self.assertEqual(policy.installment_ids.mapped("amount"), [200000.0] * 6)

    def test_bill_per_policy_one_due_date_per_installment(self):
        policy = self._policy()
        installments = self._installments(policy, count=12)
        bill = self._post_bill(policy)
        self.assertEqual(len(bill), 1)
        self.assertEqual(bill.partner_id, self.insurer)
        self.assertEqual(bill.insurance_policy_id, policy)
        self.assertEqual(bill.amount_total, 1200000.0)
        payable = bill.line_ids.filtered(lambda l: l.display_type == "payment_term").sorted("date_maturity")
        self.assertEqual(len(payable), 12)
        self.assertEqual(payable.mapped("date_maturity"), installments.mapped("due_date"))
        self.assertEqual(installments.move_line_id, payable)
        for installment in installments:
            self.assertEqual(-installment.move_line_id.amount_currency, installment.amount)
        self.assertEqual(policy.invoice_count, 1)
        self.assertEqual(policy.amount_invoiced, 1200000.0)
        self.assertEqual(policy.amount_due, 1200000.0)

    def test_bill_per_installment(self):
        policy = self._policy(billing_mode="installment")
        installments = self._installments(policy, count=3)
        bills = self._post_bill(policy)
        self.assertEqual(len(bills), 3)
        for installment in installments:
            self.assertEqual(installment.move_id.insurance_installment_id, installment)
            self.assertEqual(installment.move_id.amount_total, installment.amount)
            self.assertEqual(installment.move_id.invoice_date_due, installment.due_date)
            self.assertTrue(installment.move_line_id)
        with self.assertRaises(UserError):
            policy.action_create_bill()

    def test_bill_line_premium_net_of_taxes(self):
        tax = self.env["account.tax"].create({"name": "VAT 21", "amount": 21.0, "type_tax_use": "purchase"})
        self.product.supplier_taxes_id = tax
        policy = self._policy(premium=1000.0, premium_total=1210.0)
        self._installments(policy, count=2)
        bill = self._post_bill(policy)
        self.assertEqual(bill.invoice_line_ids.price_unit, 1000.0)
        self.assertEqual(bill.amount_total, 1210.0)
        self.assertEqual(bill.line_ids.filtered(lambda l: l.display_type == "payment_term").mapped(lambda l: -l.amount_currency), [605.0, 605.0])

    def test_historical_installments(self):
        policy = self._policy()
        installments = self._installments(policy, count=12, continue_from=4)
        self.assertEqual(installments.filtered("historical").mapped("number"), [1, 2, 3])
        self.assertEqual(set(installments.filtered("historical").mapped("state")), {"paid"})
        bill = self._post_bill(policy)
        self.assertEqual(bill.amount_total, 900000.0, "Historical installments are not billed")
        self.assertEqual(len(bill.line_ids.filtered(lambda l: l.display_type == "payment_term")), 9)

    def test_insurance_user_without_accounting_rights(self):
        policy = self._policy()
        installments = self._installments(policy, count=2)
        self._post_bill(policy)
        user = new_test_user(
            self.env, login="ins_user_no_acc", groups="base.group_user,insurance_management.group_insurance_user",
            company_id=self.company.id, company_ids=[self.company.id],
        )
        values = policy.with_user(user).read(["invoice_count", "installment_count", "has_debt", "amount_due"])[0]
        self.assertEqual((values["invoice_count"], values["installment_count"], values["amount_due"]), (1, 2, 1200000.0))
        rows = installments.with_user(user).read(["name", "state", "amount_residual", "payment_mode_id"])
        self.assertEqual([row["state"] for row in rows], ["pending", "pending"])
        with Form(policy.with_user(user)) as form:
            self.assertEqual(len(form.installment_ids), 2)
        # Cost report: amounts yes, the bill (accounting) not.
        Report = self.env["insurance.cost.report"].with_user(user)
        rows = Report.search_read([("policy_id", "=", policy.id)], ["amount", "branch_id", "insurer_id"])
        self.assertEqual(sum(row["amount"] for row in rows), 1200000.0)
        self.assertNotIn("move_id", Report.get_views([(False, "list")])["views"]["list"]["arch"])

    def test_bill_reset_to_draft_and_posted_again(self):
        policy = self._policy(payment_mode_id=self.transfer_mode.id)
        installments = self._installments(policy, count=3)
        bill = self._post_bill(policy)
        installments[0].payment_id.action_post()
        self.assertEqual(installments[0].state, "paid")
        plan = policy.accrual_line_ids
        self.assertEqual(len(plan), 12)
        bill.button_draft()
        self.assertFalse(installments.move_line_id, "Payable lines are rebuilt when posted again")
        self.assertEqual(installments.move_id, bill, "Still billed by the same bill")
        bill.action_post()
        self.assertEqual(len(installments.move_line_id), 3)
        self.assertTrue(installments[0].move_line_id.reconciled, "The posted payment is reconciled again")
        self.assertEqual(installments[0].state, "paid")
        self.assertEqual(len(installments.payment_id), 3, "No payment generated twice")
        self.assertEqual(policy.accrual_line_ids, plan, "Same amount: plan kept")
        # Corrected amount: the plan is rebuilt with it, never duplicated.
        bill.button_draft()
        bill.invoice_line_ids.price_unit = 1260000.0
        bill.action_post()
        self.assertEqual(len(policy.accrual_line_ids), 12)
        self.assertEqual(sum(policy.accrual_line_ids.mapped("amount")), 1260000.0)
        self.assertEqual(installments[0].payment_id.state, "in_process", "Payment kept, partially reconciled")

    def test_bill_cancelled_releases_installments(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        installments = self._installments(policy, count=3)
        bill = self._post_bill(policy)
        bill.button_draft()
        bill.button_cancel()
        self.assertFalse(installments.move_id)
        self.assertFalse(installments.move_line_id)
        self.assertFalse(policy.accrual_line_ids, "No accrual for a cancelled bill")
        self.assertEqual(set(installments.mapped("state")), {"pending"})
        installments[0].amount = 300000.0
        installments[1].amount = 500000.0
        new_bill = self._post_bill(policy)
        self.assertEqual(new_bill.amount_total, 1200000.0, "Billed again")
        self.assertEqual(installments.move_id, new_bill)

    def test_bill_with_posted_accrual_cannot_be_cancelled(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=3)
        bill = self._post_bill(policy)
        self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids[:1])
        bill.button_draft()
        with self.assertRaises(UserError):
            bill.button_cancel()
        bill.action_post()
        self.assertEqual(len(policy.accrual_line_ids), 12, "Plan kept when months are already accrued")

    def test_reset_to_draft_blocked_by_posted_bill(self):
        policy = self._policy()
        self._installments(policy, count=2)
        self._post_bill(policy)
        with self.assertRaises(UserError):
            policy.action_reset_to_draft()


@tagged("post_install", "-at_install")
class TestInstallmentPayments(InsuranceAccountingCommon):
    def _today_after(self, installment):
        return installment.due_date + relativedelta(days=1)

    def test_automatic_debit_posted_and_reconciled(self):
        policy = self._policy()
        installments = self._installments(policy, count=3)
        self._post_bill(policy)
        first = installments[0]
        Installment = self.env["insurance.installment"]
        # Not due yet: nothing happens.
        Installment._process_daily_batch(installments, first.due_date - relativedelta(days=1))
        self.assertFalse(installments.payment_id)
        Installment._process_daily_batch(installments, first.due_date)
        self.assertTrue(first.payment_id)
        # Posted on the outstanding account: "in process" until the bank
        # statement is reconciled.
        self.assertIn(first.payment_id.state, ("in_process", "paid"))
        self.assertEqual(first.payment_id.amount, first.amount)
        self.assertFalse(
            {"insurance_installment_id", "insurance_policy_id"} & set(first.payment_id._fields),
            "Payments keep no insurance fields: the link lives on the installment",
        )
        self.assertTrue(first.move_line_id.reconciled)
        self.assertEqual(first.state, "paid")
        self.assertFalse(installments[1].payment_id, "Only the installment due")
        # Idempotent: a second run does not pay twice.
        payment = first.payment_id
        Installment._process_daily_batch(installments, first.due_date)
        self.assertEqual(first.payment_id, payment)
        self.assertEqual(self.env["insurance.installment"].search_count([("payment_id", "=", payment.id)]), 1)
        # Debit (automatic debit, section 8.4): payable against the bank outstanding account.
        self.assertEqual(self._amls(payment.move_id, self.outstanding), (0.0, first.amount))

    def _rejected_debit_setup(self):
        policy = self._policy()
        installments = self._installments(policy, count=3)
        self._post_bill(policy)
        first = installments[0]
        self.env["insurance.installment"]._process_daily_batch(installments, first.due_date)
        self.assertEqual(first.state, "paid")
        return policy, installments, first

    def test_rejected_debit_cancelled_and_debited_again(self):
        policy, installments, first = self._rejected_debit_setup()
        rejected = first.payment_id
        # Debit rejected for lack of funds: the payment is cancelled.
        rejected.action_draft()
        rejected.action_cancel()
        self.assertEqual(rejected.state, "canceled")
        self.assertFalse(first.move_line_id.reconciled)
        self.assertEqual(first.state, "pending")
        # The daily process never debits it again: the bank did not.
        Installment = self.env["insurance.installment"]
        Installment._process_daily_batch(installments, first.due_date + relativedelta(days=3))
        self.assertEqual(first.payment_id, rejected)
        self.assertEqual(first.state, "overdue")
        # The insurer debits it again: "Generate payments" replaces it.
        later = policy.with_context(insurance_today=first.due_date + relativedelta(days=10))
        later.action_generate_payments()
        retry = first.payment_id
        self.assertNotEqual(retry, rejected)
        self.assertIn(retry.state, ("in_process", "paid"))
        self.assertEqual(retry.amount, first.amount)
        self.assertTrue(first.move_line_id.reconciled)
        self.assertEqual(first.state, "paid")
        self.assertTrue(
            policy.message_ids.filtered(lambda m: rejected.display_name in (m.body or "")),
            "The replacement is logged on the policy",
        )
        # Only the installment with the rejected debit: the others are not due.
        self.assertFalse(installments[1:].payment_id)
        # Nothing left to replace: a second run does not pay twice.
        with self.assertRaises(UserError):
            later.action_generate_payments()

    def test_rejected_debit_reject_button(self):
        policy, installments, first = self._rejected_debit_setup()
        rejected = first.payment_id
        move = rejected.move_id
        rejected.action_reject()
        self.assertEqual(rejected.state, "rejected")
        self.assertEqual(move.state, "cancel", "A rejected debit paid nothing")
        self.assertFalse(first.move_line_id.reconciled)
        self.assertEqual(first.state, "pending")
        # Paid by hand with the installment action (same replacement).
        action = first.action_generate_payment()
        retry = first.payment_id
        self.assertEqual(action["domain"], [("id", "in", retry.ids)])
        self.assertNotEqual(retry, rejected)
        self.assertEqual(first.state, "paid")

    def test_reject_other_payment_keeps_core_behaviour(self):
        payment = self.env["account.payment"].create(
            {
                "payment_type": "outbound",
                "partner_type": "supplier",
                "partner_id": self.insurer.id,
                "amount": 100.0,
                "journal_id": self.debit_mode.journal_id.id,
                "payment_method_line_id": self.debit_mode.payment_method_line_id.id,
            }
        )
        payment.action_post()
        payment.action_reject()
        self.assertEqual(payment.state, "rejected")
        self.assertEqual(payment.move_id.state, "posted")

    def test_draft_payment_reconciled_when_posted(self):
        policy = self._policy(payment_mode_id=self.draft_debit_mode.id)
        installments = self._installments(policy, count=2)
        self._post_bill(policy)
        first = installments[0]
        self.env["insurance.installment"]._process_daily_batch(first, first.due_date)
        payment = first.payment_id
        self.assertEqual(payment.state, "draft")
        self.assertEqual(first.state, "scheduled")
        payment.action_post()
        self.assertTrue(first.move_line_id.reconciled)
        self.assertEqual(first.state, "paid")
        self.assertEqual(installments[1].state, "pending")

    def test_generate_payments_button_pays_due_debits(self):
        policy = self._policy()
        installments = self._installments(policy, count=3)
        self._post_bill(policy)
        first = installments[0]
        policy.with_context(insurance_today=first.due_date).action_generate_payments()
        self.assertEqual(first.state, "paid")
        self.assertFalse(installments[1:].payment_id, "Debits not due yet wait for their due date")
        with self.assertRaisesRegex(UserError, "daily process"):
            policy.with_context(insurance_today=first.due_date).action_generate_payments()

    def test_scheduled_transfer_generated_when_bill_posted(self):
        policy = self._policy(payment_mode_id=self.transfer_mode.id)
        installments = self._installments(policy, count=3)
        self._post_bill(policy)
        self.assertEqual(len(installments.payment_id), 3)
        self.assertEqual(installments.payment_id.mapped("date"), installments.mapped("due_date"))
        self.assertEqual(set(installments.mapped("state")), {"scheduled"})
        with self.assertRaises(UserError):
            policy.action_generate_payments()

    def test_manual_installment_never_paid_automatically(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        installments = self._installments(policy, count=2)
        self._post_bill(policy)
        self.env["insurance.installment"]._process_daily_batch(installments, installments[0].due_date)
        self.assertFalse(installments.payment_id)
        with self.assertRaises(UserError):
            installments.action_generate_payment()

    def test_manual_payment_from_the_bill_marks_installment_paid(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        installments = self._installments(policy, count=2)
        bill = self._post_bill(policy)
        self.env["account.payment.register"].with_context(
            active_model="account.move.line", active_ids=installments[0].move_line_id.ids
        ).create({"journal_id": self.bank_journal.id, "payment_method_line_id": self.method_line.id})._create_payments()
        self.assertEqual(installments[0].state, "paid")
        self.assertEqual(installments[1].state, "pending")
        self.assertEqual(policy.amount_paid, 600000.0)
        self.assertEqual(policy.amount_due, 600000.0)
        self.assertEqual(bill.payment_state, "partial")

    def test_overdue_installment_notified_once(self):
        accountant = self.env["res.users"].create(
            {"name": "Accountant", "login": "ins_acc_notify", "email": "accountant@example.com", "group_ids": [(4, self.env.ref("base.group_user").id)]}
        )
        self.company.insurance_unpaid_notify_user_ids = accountant
        policy = self._policy(payment_mode_id=self.manual_mode.id, user_id=accountant.id)
        installments = self._installments(policy, count=2)
        self._post_bill(policy)
        first = installments[0]
        Mail = self.env["mail.mail"]
        domain = [("model", "=", "insurance.policy"), ("res_id", "=", policy.id), ("is_notification", "=", False)]
        before = Mail.search_count(domain)
        self.env["insurance.installment"]._process_daily_batch(installments, first.due_date)
        self.assertEqual(first.state, "pending", "Due today: not overdue yet")
        self.assertFalse(policy.has_debt)
        today = self._today_after(first)
        self.env["insurance.installment"]._process_daily_batch(installments, today)
        self.assertEqual(first.state, "overdue")
        self.assertTrue(first.overdue_notified)
        self.assertTrue(policy.has_debt)
        self.assertIn(policy, self.env["insurance.policy"].search([("has_debt", "=", True)]))
        self.assertEqual(Mail.search_count(domain), before + 1, "One email per user (responsible and accountant are the same)")
        mail = Mail.search(domain, order="id desc", limit=1)
        self.assertIn(accountant.partner_id, mail.recipient_ids)
        self.assertIn(first.name, mail.body_html)
        self.env["insurance.installment"]._process_daily_batch(installments, today)
        self.assertEqual(Mail.search_count(domain), before + 1, "Never notified twice")
        # Paid late: no more debt.
        self.env["account.payment.register"].with_context(
            active_model="account.move.line", active_ids=first.move_line_id.ids
        ).create({"journal_id": self.bank_journal.id, "payment_method_line_id": self.method_line.id})._create_payments()
        self.assertEqual(first.state, "paid")
        self.assertFalse(policy.has_debt)

    def test_unpaid_email_in_recipient_language(self):
        self.env["res.lang"]._activate_lang("es_AR")
        self.env.ref("base.module_insurance_management")._update_translations(["es_AR"])
        accountant = self.env["res.users"].create(
            {
                "name": "Contadora",
                "login": "ins_acc_es",
                "email": "contadora@example.com",
                "lang": "es_AR",
                "group_ids": [(4, self.env.ref("insurance_management.group_insurance_user").id)],
            }
        )
        policy = self._policy(payment_mode_id=self.manual_mode.id, user_id=accountant.id)
        installments = self._installments(policy, count=2)
        self._post_bill(policy)
        self.env["insurance.installment"]._process_daily_batch(installments, self._today_after(installments[0]))
        mail = self.env["mail.mail"].search(
            [("model", "=", "insurance.policy"), ("res_id", "=", policy.id), ("is_notification", "=", False)], limit=1
        )
        self.assertIn("vencida e impaga", mail.subject)
        self.assertIn("La siguiente cuota", mail.body_html)
        self.assertIn("600.000,00", mail.body_html, "Amount in the recipient format")
        for english in ("Installment", "What to do", "Due date", "You receive"):
            self.assertNotIn(english, mail.body_html)

    def test_cron_runs_in_batches(self):
        policy = self._policy()
        installments = self._installments(policy, count=2, first_due_date=date.today() - relativedelta(months=2))
        self._post_bill(policy, invoice_date=date.today() - relativedelta(months=2))
        # The commits of the cron are not allowed in tests: call the batch.
        failed = self.env["insurance.installment"]._process_daily_batch(installments, date.today())
        self.assertFalse(failed)
        self.assertEqual(set(installments.mapped("state")), {"paid"})


@tagged("post_install", "-at_install")
class TestAccrual(InsuranceAccountingCommon):
    def test_module_accrual_entries_section_8_4(self):
        """Bill 1,200,000 to prepaid insurance / payable, 100,000 per month
        expense / prepaid insurance."""
        policy = self._policy()
        self._installments(policy, count=12)
        bill = self._post_bill(policy)
        self.assertEqual(self._amls(bill, self.prepaid), (1200000.0, 0.0))
        self.assertEqual(self._amls(bill, self.payable), (0.0, 1200000.0))
        plan = policy.accrual_line_ids
        self.assertEqual(len(plan), 12)
        self.assertEqual(set(plan.mapped("amount")), {100000.0})
        self.assertEqual(plan[0].date, date(self.year, 1, 31))
        self.assertEqual(plan[-1].date, date(self.year, 12, 31))
        self.assertEqual(plan.source_move_id, bill)
        # Posting the same bill twice never duplicates the plan.
        policy._generate_accrual_plan(bill)
        self.assertEqual(len(policy.accrual_line_ids), 12)
        failed = self.env["insurance.accrual.line"]._process_accrual_batch(plan[:2])
        self.assertFalse(failed)
        entry = plan[0].move_id
        self.assertEqual(entry.state, "posted")
        self.assertEqual(entry.date, date(self.year, 1, 31))
        self.assertEqual(entry.insurance_accrual_date, date(self.year, 1, 31))
        self.assertEqual(self._amls(entry, self.expense), (100000.0, 0.0))
        self.assertEqual(self._amls(entry, self.prepaid), (0.0, 100000.0))
        self.assertEqual(plan[0].state, "posted")
        with self.assertRaises(UserError):
            plan[0].amount = 1.0
        # Idempotent: already posted lines are skipped.
        self.env["insurance.accrual.line"]._process_accrual_batch(plan[:2])
        self.assertEqual(self.env["account.move"].search_count([("insurance_policy_id", "=", policy.id), ("insurance_accrual_date", "!=", False)]), 2)

    def test_accrual_entry_in_company_language(self):
        self.env["res.lang"]._activate_lang("es_AR")
        self.env.ref("base.module_insurance_management")._update_translations(["es_AR"])
        self.company.partner_id.lang = "es_AR"
        policy = self._policy()
        self._installments(policy, count=12)
        self._post_bill(policy)
        line = policy.accrual_line_ids[0]
        self.env["insurance.accrual.line"].with_context(lang="en_US")._process_accrual_batch(line)
        self.assertIn("Devengamiento de seguro", line.move_id.ref)

    def test_accrual_lines_editable_before_posting(self):
        policy = self._policy()
        self._installments(policy, count=12)
        self._post_bill(policy)
        plan = policy.accrual_line_ids
        plan[0].amount = 150000.0
        plan[1].write({"amount": 50000.0, "date": date(self.year, 2, 10)})
        self.assertEqual(plan[1].date, date(self.year, 2, 28 if self.year % 4 else 29), "Normalized to month end")

    def test_direct_expense_without_accrual_plan(self):
        policy = self._policy(accrual_method="none")
        self._installments(policy, count=2)
        bill = self._post_bill(policy)
        self.assertEqual(self._amls(bill, self.expense), (1200000.0, 0.0))
        self.assertFalse(policy.accrual_line_ids)

    def test_missing_accrual_journal_does_not_stop_other_policies(self):
        policy = self._policy()
        self._installments(policy, count=12)
        self._post_bill(policy)
        other_company_setup = self.company.insurance_accrual_journal_id
        self.company.insurance_accrual_journal_id = False
        with mute_logger("odoo.addons.insurance_management.models.insurance_accrual"):
            failed = self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids[:1])
        self.assertEqual(failed, policy.accrual_line_ids[:1])
        self.company.insurance_accrual_journal_id = other_company_setup
        self.assertFalse(self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids[:1]))

    def test_entry_of_closed_period_goes_to_first_open_day(self):
        policy = self._policy()
        self._installments(policy, count=12)
        self._post_bill(policy)
        self.company.fiscalyear_lock_date = date(self.year, 2, 28)
        line = policy.accrual_line_ids[0]
        self.env["insurance.accrual.line"]._process_accrual_batch(line)
        self.assertEqual(line.move_id.date, date(self.year, 3, 1))
        self.assertEqual(line.move_id.insurance_accrual_date, date(self.year, 1, 31))

    def test_foreign_currency_accrues_at_bill_rate(self):
        foreign = self.setup_other_currency("EUR", rates=[(f"{self.year}-01-01", 0.001), (f"{self.year}-06-01", 0.0005)])
        policy = self._policy(currency_id=foreign.id, premium=1200.0, premium_total=1200.0)
        installments = self._installments(policy, count=12)
        bill = self._post_bill(policy)
        self.assertEqual(bill.currency_id, foreign)
        self.assertEqual(self._amls(bill, self.prepaid), (1200000.0, 0.0), "Company currency at the bill rate")
        self.assertEqual(set(policy.accrual_line_ids.mapped("amount")), {100000.0})
        self.assertEqual(installments[0].amount_residual, 100.0, "Installment residual in policy currency")
        self.assertEqual(installments[0].amount_company, 100000.0, "Company currency at the bill rate")
        rows = self.env["insurance.cost.report"].search([("policy_id", "=", policy.id)])
        self.assertEqual((sum(rows.mapped("amount")), sum(rows.mapped("amount_currency"))), (1200000.0, 1200.0))
        self.assertEqual((rows.branch_id, rows.insurer_id, rows.currency_id), (self.branch, self.insurer, foreign))

    def test_foreign_installment_paid_in_company_currency_exchange_difference(self):
        """RF-14: a foreign currency installment debited from a company
        currency journal is paid at the rate of the payment date, and the
        exchange difference is booked when reconciled."""
        foreign = self.setup_other_currency(
            "EUR", rates=[(f"{self.year - 1}-01-01", 0.001), (f"{self.year}-06-01", 0.0008)]
        )
        policy = self._policy(currency_id=foreign.id, premium=1200.0, premium_total=1200.0, date_from=date(self.year, 1, 1))
        installments = self._installments(policy, count=12)
        self._post_bill(policy)
        late = installments[-1]
        today = max(late.due_date, date.today())
        self.env["insurance.installment"]._process_daily_batch(late, today)
        payment = late.payment_id
        self.assertEqual(payment.journal_id.currency_id or self.company.currency_id, self.company.currency_id)
        self.assertEqual((payment.currency_id, payment.amount), (foreign, 100.0), "Installment amount in its currency")
        self.assertEqual(late.state, "paid")
        partials = late.move_line_id.matched_debit_ids
        self.assertTrue(partials.exchange_move_id, "Exchange difference booked on reconciliation")
        self.assertEqual(abs(payment.move_id.line_ids[:1].balance), 125000.0, "Rate of the payment date")

    def test_installment_company_amount_before_billing(self):
        foreign = self.setup_other_currency("EUR", rates=[(f"{self.year}-01-01", 0.001)])
        policy = self._policy(currency_id=foreign.id, premium=1200.0, premium_total=1200.0)
        installments = self._installments(policy, count=12)
        self.assertEqual(installments[0].amount_company, 100000.0, "At the rate of the due date")
        local = self._installments(self._policy(policy_number="ACC-2"), count=12)
        self.assertEqual(local[0].amount_company, 100000.0)

    def test_positive_endorsement_installments_and_bill(self):
        policy = self._policy()
        self._installments(policy, count=12)
        self._post_bill(policy)
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_data_change").id,
                "effective_date": date(self.year, 7, 1),
                "premium_difference": 60000.0,
                "description": "Premium adjustment",
            }
        )
        endorsement.action_confirm()
        action = endorsement.action_open_installment_generator()
        wizard = self.env[action["res_model"]].with_context(action["context"]).create({})
        self.assertEqual((wizard.count, wizard.total_amount, wizard.first_due_date), (6, 60000.0, date(self.year, 7, 1)))
        wizard.action_generate()
        self.assertEqual(endorsement.installment_ids.mapped("amount"), [10000.0] * 6)
        self.assertTrue(endorsement.installment_ids[0].name.startswith(endorsement.name))
        self.assertEqual(policy.installment_difference, 0.0)
        bill_action = endorsement.action_create_bill()
        bill = self.env["account.move"].browse(bill_action["res_id"])
        bill.invoice_date = date(self.year, 7, 1)
        bill.action_post()
        self.assertEqual(bill.insurance_endorsement_id, endorsement)
        self.assertEqual(len(bill.line_ids.filtered(lambda l: l.display_type == "payment_term")), 6)
        plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == endorsement)
        self.assertEqual(len(plan), 6, "July to December")
        self.assertEqual(set(plan.mapped("amount")), {10000.0})

    def test_negative_endorsement_credit_note_deducted_from_installments(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        installments = self._installments(policy, count=12)
        self._post_bill(policy)
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_data_change").id,
                "effective_date": date(self.year, 7, 1),
                "premium_difference": -150000.0,
                "refund_mode": "installments",
                "description": "Lower premium",
            }
        )
        endorsement.action_confirm()
        refund = self.env["account.move"].browse(endorsement.action_create_bill()["res_id"])
        self.assertEqual(refund.move_type, "in_refund")
        refund.invoice_date = date(self.year, 7, 1)
        refund.action_post()
        self.assertEqual(installments[0].state, "paid", "Nearest installment fully covered by the refund")
        self.assertEqual(installments[1].amount_residual, 50000.0, "The rest deducted from the next one")
        self.assertEqual(refund.payment_state, "paid")
        with self.assertRaises(UserError):
            endorsement.action_create_bill()
        plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == endorsement)
        self.assertEqual(sum(plan.mapped("amount")), -150000.0, "Negative accrual of the refund")

    def test_cancellation_closes_plan_and_cancels_installments(self):
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        installments = self._installments(policy, count=12)
        self._post_bill(policy)
        self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids[:2])
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_cancellation").id,
                "effective_date": date(self.year, 4, 15),
            }
        )
        endorsement.action_confirm()
        self.assertEqual(policy.state, "cancelled")
        self.assertFalse(installments.filtered("cancelled"), "Billed installments stay (the bill is still owed)")
        open_lines = policy.accrual_line_ids.filtered(lambda l: not l.move_id)
        self.assertEqual(set(open_lines.mapped("date")), {date(self.year, 3, 31), date(self.year, 4, 30)})
        self.assertFalse(open_lines.filtered(lambda l: l.date > date(self.year, 4, 30)))
        self.assertEqual(sum(open_lines.mapped("amount")), 1000000.0, "The rest is expensed in the cancellation month")

    def _cancel_with_refund(self, refund_date):
        """Policy of 1,200,000 (100,000 a month), January to March accrued,
        cancelled on April 20 with the refund of the 10 days left of April
        and May to December, credit note dated ``refund_date``."""
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=12)
        self._post_bill(policy)
        Accrual = self.env["insurance.accrual.line"]
        Accrual._process_accrual_batch(policy.accrual_line_ids.filtered(lambda l: l.date <= date(self.year, 3, 31)))
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_cancellation").id,
                "effective_date": date(self.year, 4, 20),
                "premium_difference": -833333.33,
                "refund_mode": "insurer",
                "description": "Vehicle sold",
            }
        )
        endorsement.action_confirm()
        refund = self.env["account.move"].browse(endorsement.action_create_bill()["res_id"])
        refund.invoice_date = refund_date
        refund.action_post()
        return policy, endorsement

    def _assert_fully_released(self, policy, cost):
        """Every line posted, the prepaid account of the policy back to zero
        and the expense equal to ``cost``."""
        self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids)
        self.assertFalse(policy.accrual_line_ids.filtered(lambda l: not l.move_id), "Every month posted")
        prepaid = policy._get_prepaid_account()
        balance = sum(
            self.env["account.move.line"].search(
                [("account_id", "=", prepaid.id), ("move_id.state", "=", "posted"), ("move_id.insurance_policy_id", "=", policy.id)]
            ).mapped("balance")
        )
        self.assertAlmostEqual(balance, 0.0, places=2, msg="Prepaid insurance fully released")
        self.assertAlmostEqual(sum(policy.accrual_line_ids.mapped("amount")), cost, places=2)

    def _month_total(self, policy, month):
        return sum(policy.accrual_line_ids.filtered(lambda l: l.date == month).mapped("amount"))

    def test_cancellation_refund_same_month_prorates_the_month(self):
        """Cancelled on April 20, credit note received in April: April keeps
        only its 20 covered days."""
        policy, endorsement = self._cancel_with_refund(date(self.year, 4, 25))
        refund_plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == endorsement)
        self.assertEqual(refund_plan.mapped("date"), [date(self.year, 4, 30)], "The refund accrues in the cancellation month only")
        self.assertAlmostEqual(refund_plan.amount, -833333.33, places=2)
        self.assertFalse(policy.accrual_line_ids.filtered(lambda l: l.date > date(self.year, 4, 30)), "Nothing after the cancellation month")
        self.assertAlmostEqual(self._month_total(policy, date(self.year, 4, 30)), 66666.67, places=2, msg="20 of the 30 days of April")
        self._assert_fully_released(policy, 366666.67)

    def test_cancellation_refund_received_later(self):
        """The credit note arrives in June, when April (the cancellation
        month) is already accrued: April keeps the whole rest and the refund
        reduces the expense of June, the month it is received in."""
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=12)
        self._post_bill(policy)
        Accrual = self.env["insurance.accrual.line"]
        Accrual._process_accrual_batch(policy.accrual_line_ids.filtered(lambda l: l.date <= date(self.year, 3, 31)))
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_cancellation").id,
                "effective_date": date(self.year, 4, 20),
                "premium_difference": -833333.33,
                "refund_mode": "insurer",
                "description": "Vehicle sold",
            }
        )
        endorsement.action_confirm()
        Accrual._process_accrual_batch(policy.accrual_line_ids)
        self.assertAlmostEqual(self._month_total(policy, date(self.year, 4, 30)), 900000.0, places=2, msg="April expenses the whole rest")
        refund = self.env["account.move"].browse(endorsement.action_create_bill()["res_id"])
        refund.invoice_date = date(self.year, 6, 5)
        refund.action_post()
        refund_plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == endorsement)
        self.assertEqual(refund_plan.mapped("date"), [date(self.year, 6, 30)], "Caught up in the month the refund is received")
        self.assertAlmostEqual(refund_plan.amount, -833333.33, places=2)
        self._assert_fully_released(policy, 366666.67)

    def test_cancellation_recorded_after_its_month_was_accrued(self):
        """Cancellation of April 20 recorded in June, April and May already
        accrued: the rest goes to June (first open month), never to an
        accrued month (one accrual entry per policy and month)."""
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=12)
        self._post_bill(policy)
        self.env["insurance.accrual.line"]._process_accrual_batch(
            policy.accrual_line_ids.filtered(lambda l: l.date <= date(self.year, 5, 31))
        )
        self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_cancellation").id,
                "effective_date": date(self.year, 4, 20),
            }
        ).action_confirm()
        open_lines = policy.accrual_line_ids.filtered(lambda l: not l.move_id)
        self.assertEqual(set(open_lines.mapped("date")), {date(self.year, 6, 30)}, "Posted together in one June entry")
        self.assertAlmostEqual(sum(open_lines.mapped("amount")), 700000.0, places=2, msg="June to December")
        self._assert_fully_released(policy, 1200000.0)

    def test_late_endorsement_catches_up_accrued_months(self):
        """A refund effective in March billed in July, March to June already
        accrued: those four months are caught up in July."""
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=12)
        self._post_bill(policy)
        self.env["insurance.accrual.line"]._process_accrual_batch(
            policy.accrual_line_ids.filtered(lambda l: l.date <= date(self.year, 6, 30))
        )
        endorsement = self.env["insurance.endorsement"].create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_data_change").id,
                "effective_date": date(self.year, 3, 1),
                "premium_difference": -100000.0,
                "refund_mode": "insurer",
                "description": "Lower premium",
            }
        )
        endorsement.action_confirm()
        refund = self.env["account.move"].browse(endorsement.action_create_bill()["res_id"])
        refund.invoice_date = date(self.year, 7, 10)
        refund.action_post()
        plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == endorsement)
        self.assertEqual(plan.mapped("date")[0], date(self.year, 7, 31), "March to June caught up in July")
        self.assertAlmostEqual(plan[0].amount, -50000.0, places=2, msg="5 of the 10 months (March to July)")
        self.assertEqual(len(plan), 6, "July to December")
        self._assert_fully_released(policy, 1100000.0)

    def test_endorsement_billed_after_cancellation_stops_at_cancellation(self):
        """A refund endorsement confirmed before the cancellation but billed
        after it accrues up to the cancellation month, not to the old end."""
        policy = self._policy(payment_mode_id=self.manual_mode.id)
        self._installments(policy, count=12)
        self._post_bill(policy)
        Endorsement = self.env["insurance.endorsement"]
        lower = Endorsement.create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_data_change").id,
                "effective_date": date(self.year, 3, 1),
                "premium_difference": -100000.0,
                "refund_mode": "insurer",
                "description": "Lower premium",
            }
        )
        lower.action_confirm()
        Endorsement.create(
            {
                "policy_id": policy.id,
                "type_id": self.env.ref("insurance_management.insurance_endorsement_type_cancellation").id,
                "effective_date": date(self.year, 4, 20),
            }
        ).action_confirm()
        refund = self.env["account.move"].browse(lower.action_create_bill()["res_id"])
        refund.invoice_date = date(self.year, 5, 2)
        refund.action_post()
        plan = policy.accrual_line_ids.filtered(lambda l: l.endorsement_id == lower)
        self.assertEqual(plan.mapped("date"), [date(self.year, 3, 31), date(self.year, 4, 30)], "March and April only")
        self.assertAlmostEqual(sum(plan.mapped("amount")), -100000.0, places=2)


@tagged("post_install", "-at_install")
class TestInitialLoad(InsuranceAccountingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Opening debt bills need a go-live date (neutral here: no
        # installment of the test policies is due before it).
        cls.company.insurance_go_live_date = date(cls.year, 1, 1)

    def test_running_policy_initial_accrual(self):
        self.company.insurance_go_live_date = date(self.year, 4, 1)
        policy = self._policy(in_progress=True, continue_from_installment=4, unaccrued_amount=900000.0)
        action = policy.action_open_installment_generator()
        wizard = self.env[action["res_model"]].with_context(action["context"]).create({})
        self.assertEqual(wizard.continue_from, 4)
        wizard.action_generate()
        installments = policy.installment_ids
        self.assertEqual(installments.filtered("historical").mapped("number"), [1, 2, 3])
        bill = self._post_bill(policy, invoice_date=date(self.year, 4, 1))
        self.assertEqual(bill.amount_total, 900000.0)
        self.assertFalse(policy.accrual_line_ids, "The bill of a running policy does not accrue twice")
        policy.action_generate_initial_accrual()
        plan = policy.accrual_line_ids
        self.assertEqual(len(plan), 9, "April to December")
        self.assertEqual(sum(plan.mapped("amount")), 900000.0)
        self.assertEqual(plan[0].date, date(self.year, 4, 30))
        # Generated again (amount corrected): the plan is replaced, not added.
        policy.unaccrued_amount = 450000.0
        action = policy.action_generate_initial_accrual()
        self.assertEqual(action["tag"], "display_notification", "The user sees what was generated")
        self.assertEqual(len(policy.accrual_line_ids), 9)
        self.assertEqual(sum(policy.accrual_line_ids.mapped("amount")), 450000.0)
        # Once a month is accrued, it can no longer be generated again.
        self.env["insurance.accrual.line"]._process_accrual_batch(policy.accrual_line_ids.sorted("date")[:1])
        with self.assertRaisesRegex(UserError, "accrued months"):
            policy.action_generate_initial_accrual()
        # Historical installments never generate payments.
        self.env["insurance.installment"]._process_daily_batch(installments, date(self.year, 12, 31))
        self.assertFalse(installments.filtered("historical").payment_id)

    def test_opening_debt_bill_billed_up_front(self):
        """The insurer billed the whole premium before the go-live: Create bill
        brings in the debt of installments 4 to 12 as one opening bill, gross,
        without taxes, on the transitory account, dated the day before the
        go-live, with one due date per installment, not accrued again and not
        counted as cost."""
        self.company.insurance_go_live_date = date(self.year, 4, 1)
        opening_journal = self.env["account.journal"].create(
            {"name": "Opening balances", "code": "OPEN", "type": "purchase", "company_id": self.company.id}
        )
        self.company.insurance_opening_journal_id = opening_journal
        self.product.supplier_taxes_id = self.company_data["default_tax_purchase"]
        policy = self._policy(
            in_progress=True, continue_from_installment=4, premium=1000000.0, billing_mode="installment"
        )
        self.assertEqual(policy.opening_billing, "upfront", "Default")
        installments = self._installments(policy, count=12, continue_from=4)
        action = policy.action_create_bill()
        bill = self.env["account.move"].browse(action["res_id"])
        self.assertEqual(len(bill), 1, "One opening bill whatever the billing mode")
        self.assertTrue(bill.insurance_opening_debt)
        self.assertEqual(bill.journal_id, opening_journal)
        self.assertEqual(bill.invoice_date, date(self.year, 3, 31))
        self.assertEqual(bill.invoice_line_ids.account_id, self.opening_account)
        self.assertFalse(bill.invoice_line_ids.tax_ids, "Taxed in the original bill")
        self.assertFalse(bill.invoice_line_ids.product_id)
        bill.action_post()
        self.assertEqual(bill.amount_total, 900000.0, "Gross installments 4 to 12")
        self.assertEqual(bill.amount_tax, 0.0)
        billed = installments.filtered(lambda i: not i.historical)
        self.assertEqual(len(billed.move_line_id), 9, "One due date per installment")
        self.assertFalse(policy.accrual_line_ids, "The opening debt is not accrued again")
        self.assertFalse(self.env["insurance.cost.report"].search([("move_id", "=", bill.id)]), "Not a new cost")
        self.assertEqual(policy.amount_due, 900000.0)
        # The automatic debits pay the opening debt installment by installment.
        fourth = billed.sorted("number")[0]
        self.env["insurance.installment"]._process_daily_batch(billed, fourth.due_date)
        self.assertEqual(fourth.state, "paid")
        self.assertEqual(fourth.payment_id.amount, 100000.0)

    def test_opening_debt_bill_needs_the_settings(self):
        self.company.insurance_opening_account_id = False
        self.company.insurance_go_live_date = date(self.year, 4, 1)
        policy = self._policy(in_progress=True, continue_from_installment=4)
        self._installments(policy, count=12, continue_from=4)
        with self.assertRaisesRegex(UserError, "opening transitory account"):
            policy.action_create_bill()

    def test_running_policy_billed_by_installment(self):
        """The insurer bills the installments left after the go-live: their
        bills go to the prepaid account and are accrued from the go-live
        month; nothing to suggest as amount still to accrue."""
        self.company.insurance_go_live_date = date(self.year, 4, 1)
        policy = self._policy(in_progress=True, continue_from_installment=4, opening_billing="installments")
        self._installments(policy, count=12, continue_from=4)
        bill = self._post_bill(policy, invoice_date=date(self.year, 4, 1))
        self.assertFalse(bill.insurance_opening_debt)
        self.assertEqual(bill.invoice_line_ids.account_id, self.prepaid)
        plan = policy.accrual_line_ids.sorted("date")
        self.assertEqual(len(plan), 9, "April to December")
        self.assertEqual(plan[0].date, date(self.year, 4, 30))
        self.assertEqual(sum(plan.mapped("amount")), 900000.0)
        form = Form(policy)  # not saved: installment 4 is already billed
        form.unaccrued_amount = 0.0
        form.continue_from_installment = 5
        self.assertEqual(form.unaccrued_amount, 0.0, "Billed by installment: nothing billed before go-live to accrue")
        # A bill of the previous system linked to the policy is never accrued again.
        old = self.init_invoice("in_invoice", partner=self.insurer, invoice_date=date(self.year, 3, 1), amounts=[100000.0])
        old.insurance_policy_id = policy
        old.action_post()
        self.assertFalse(policy.accrual_line_ids.filtered(lambda l: l.source_move_id == old))

    def _historical_numbers(self, policy):
        return policy.installment_ids.filtered("historical").sorted("number").mapped("number")

    def test_continue_from_marks_previous_installments_on_save(self):
        """Installments generated first, policy marked as running afterwards
        (as in the form): 1 to 3 become historical as soon as it is saved."""
        policy = self._policy()
        installments = self._installments(policy, count=12)
        self.assertFalse(self._historical_numbers(policy))
        with Form(policy) as form:
            form.in_progress = True
            form.continue_from_installment = 4
        self.assertEqual(self._historical_numbers(policy), [1, 2, 3])
        self.assertEqual(set(installments.filtered("historical").mapped("state")), {"paid"})
        self.assertFalse(installments.filtered(lambda i: i.number >= 4).filtered("historical"))
        self.assertTrue(any("historical" in (body or "") for body in policy.message_ids.mapped("body")), "Logged")
        bill = self._post_bill(policy, invoice_date=date(self.year, 4, 1))
        self.assertEqual(bill.amount_total, 900000.0, "Only installments 4 to 12 are billed")
        # Historical installments are never debited.
        self.env["insurance.installment"]._process_daily_batch(installments, date(self.year, 12, 31))
        self.assertFalse(installments.filtered("historical").payment_id)

    def test_lowering_continue_from_releases_the_installment(self):
        """From 4 to 3: installment 3 is managed in Odoo again (to bill and
        pay); back to 4: historical again."""
        policy = self._policy(in_progress=True, continue_from_installment=4)
        self._installments(policy, count=12, continue_from=4)
        third = policy.installment_ids.filtered(lambda i: i.number == 3)
        self.assertTrue(third.historical)
        policy.continue_from_installment = 3
        self.assertEqual(self._historical_numbers(policy), [1, 2])
        self.assertFalse(third.historical)
        self.assertIn(third.state, ("pending", "overdue"))
        policy.continue_from_installment = 4
        self.assertEqual(self._historical_numbers(policy), [1, 2, 3])
        self.assertEqual(third.state, "paid")

    def test_continue_from_after_billing(self):
        """Lowering it releases an installment not billed (it gets its own
        bill); raising it over a billed installment is refused until its bill
        is cancelled."""
        policy = self._policy(in_progress=True, continue_from_installment=4)
        self._installments(policy, count=12, continue_from=4)
        bill = self._post_bill(policy, invoice_date=date(self.year, 4, 1))
        policy.continue_from_installment = 3
        self.assertEqual(self._historical_numbers(policy), [1, 2])
        second_bill = self._post_bill(policy, invoice_date=date(self.year, 4, 1))
        self.assertEqual(second_bill.amount_total, 100000.0, "Only installment 3")
        with self.assertRaisesRegex(UserError, "already billed or paid"):
            policy.continue_from_installment = 5
        self.assertEqual(self._historical_numbers(policy), [1, 2], "Nothing changed")
        for move in second_bill | bill:
            move.button_draft()
            move.button_cancel()
        policy.continue_from_installment = 5
        self.assertEqual(self._historical_numbers(policy), [1, 2, 3, 4])

    def test_go_live_date_keeps_installments_due_before_it(self):
        """Lowering "continues from" does not release an installment due
        before the go-live date: it was paid before Odoo either way."""
        self.company.insurance_go_live_date = date(self.year, 4, 1)
        policy = self._policy(in_progress=True, continue_from_installment=4)
        self._installments(policy, count=12, continue_from=4)
        policy.continue_from_installment = 3
        self.assertEqual(self._historical_numbers(policy), [1, 2, 3], "Installment 3 is due on March 1st")
        self.company.insurance_go_live_date = date(self.year, 1, 15)
        policy.continue_from_installment = 2
        self.assertEqual(self._historical_numbers(policy), [1], "Installments 2 and 3 are due after the go-live")

    def test_suggested_amount_to_accrue(self):
        """Running policy: the amount still to accrue is suggested from the
        installments managed in Odoo (as billed, net of taxes), follows
        "continues from" and never replaces a typed amount."""
        policy = self._policy(confirm=False, premium=1000000.0, premium_total=1200000.0)
        with Form(policy) as form:
            form.in_progress = True
            form.continue_from_installment = 4
            self.assertEqual(form.unaccrued_amount, 750000.0, "No installments yet: 9 months of 12 of the premium")
        self._installments(policy, count=12)
        with Form(policy) as form:
            form.continue_from_installment = 3
            self.assertEqual(form.unaccrued_amount, 833333.33, "10 installments of 100.000, net of taxes")
            form.unaccrued_amount = 512345.0
            form.continue_from_installment = 5
            self.assertEqual(form.unaccrued_amount, 512345.0, "A typed amount is kept")

    def test_running_data_not_copied_to_renewal_or_duplicate(self):
        policy = self._policy(in_progress=True, continue_from_installment=4, unaccrued_amount=900000.0)
        copied = policy.copy_data()[0]
        self.assertFalse({"in_progress", "continue_from_installment", "unaccrued_amount"}.intersection(copied))
        renewal = self.env["insurance.policy"].create(policy._prepare_renewal_vals())
        self.assertEqual((renewal.in_progress, renewal.continue_from_installment, renewal.unaccrued_amount), (False, 1, 0.0))

    def test_not_running_anymore_unmarks_installments(self):
        policy = self._policy(in_progress=True, continue_from_installment=4)
        self._installments(policy, count=12, continue_from=4)
        policy.in_progress = False
        self.assertFalse(self._historical_numbers(policy))
        action = policy.action_open_installment_generator()
        wizard = self.env[action["res_model"]].with_context(action["context"]).create({})
        self.assertEqual(wizard.continue_from, 1, "The installment it continues from only applies to running policies")

    def test_bill_message_when_everything_is_billed(self):
        policy = self._policy()
        with self.assertRaisesRegex(UserError, "Generate the installments first"):
            policy.action_create_bill()
        self._installments(policy, count=2)
        self._post_bill(policy)
        with self.assertRaisesRegex(UserError, "already have a bill"):
            policy.action_create_bill()

    def test_go_live_date_marks_previous_installments_historical(self):
        self.company.insurance_go_live_date = date(self.year, 3, 15)
        policy = self._policy(in_progress=True)
        installments = self._installments(policy, count=12)
        self.assertEqual(installments.filtered("historical").mapped("number"), [1, 2, 3])
        regular = self._policy(policy_number="ACC-2")
        self.assertFalse(self._installments(regular, count=12).filtered("historical"), "Only running policies")
