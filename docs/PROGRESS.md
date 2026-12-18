# Progress — insurance_management

Session-resume file. Read together with `CLAUDE.md`, `docs/ROADMAP.md` and the
requirements document
`docs/requerimiento_funcional.md` (renamed from the long original name; the
`.docx` original keeps its name and holds the two embedded diagrams).
The original prompt with the phase scopes and working rules is the source of
`docs/ROADMAP.md`; phase scope in the prompt overrides the document.

Branch: `19.0` (never touch `main` or `20.0`). Odoo source: `ODOO_19_SRC` from
`~/.claude/local-paths.env`.

## Phase status

| Phase | Status |
| --- | --- |
| Fase 1 — Control de vencimientos | Complete on branch 19.0, deployed to grupolara staging2 for testing — Hito 1 pending (the user confirms production use) |
| Fase 2 — Gestión económica y contable | All stages (a)-(i) done 2026-11-03, on 19.0 and deployed to grupolara staging2 (user testing). Hito 2 pending (accounting validates the chart of accounts and test entries) |
| Fase 3 — Siniestros, cauciones e integraciones | Started 2026-11-11 ("arrancá la Fase 3") in parallel with Fase 2 staging tests, Hito 2 NOT confirmed yet. Developed directly on `19.0` (user 2026-11-11: "mergea todo a 19.0... este módulo no está en producción"). All stages (a)-(j) done 2026-11-11 (19.0.3.0.0 + 4 bridges + guide + test cases). Follow-ups 19.0.3.0.1 (documents bridge, manual vehicle link) and 19.0.3.0.2 (dashboard). Deployed to grupolara staging2 2026-11-12 (build green, 125054d); the user starts testing everything together 2026-11-12. Hito 2 still pending (accounting validates the claim entries). Follow-ups 19.0.3.0.3 to 19.0.3.0.7 (2026-11-16 to 2026-11-28) deployed to staging2; 19.0.3.0.7 not tested by the user yet |
| Production (grupolara main) | 2026-11-28: submodule `zinapsia/insurance` added to `main` at 38277c8 (19.0.3.0.7) on the user's explicit request ("2"), BEFORE staging2 testing of 19.0.3.0.7 was confirmed. Code only: "Gestión de seguros" is NOT installed in the production DB. Installing and configuring it there is a separate, pending step |

Pending as of 2026-11-28 (only if the user asks; agreed to test first):
- User tests 19.0.3.0.7 on staging2 (cancellation with refund, dashboard
  titles, "Está vigente").
- Surety questions ("Pedir liberación" vs "Liberar" and related): the user
  resolves them during the week of 2026-11-30.
- Production: install "Gestión de seguros" in grupolara main and configure it
  (settings, accounts, journals, product, payment modes) — agree the steps
  with the user first.
- Guide: new screenshots of "Siniestros a cobrar" and "Pérdida por ejecución
  de cauciones" once the user fixes those accounts in staging2 (their first
  screenshots had wrong values, not added); in staging2 Knowledge, the old
  "Novedades por versión" article must be archived by hand (re-import does
  not delete it).
- Open small choices offered to the user, not done: padlock-only icon for the
  home menu; move "Overdue unpaid installments" out of the "Installments due
  this month" dashboard section; unify the "Cubierta hoy" search filter with
  the "Está vigente" field label.
- Hito 1 / Hito 2 confirmations; small items "Otros conceptos del premio"
  line, "Crear factura" button in the Installments tab, hint for the default
  payment mode; backlog: automatic insured payroll (HR), renewal quotations
  and year-over-year comparison, coverage certificates for third parties,
  producer portal.

### Fase 1 stages

| Stage | Status |
| --- | --- |
| Paso 0 — research, ambiguities, plan | Confirmed 2026-11-02 |
| (a) security, contacts, branches | Done 2026-11-02 — reviewed by the user |
| (b) policy, insured objects, lifecycle | Done 2026-11-02 — reviewed by the user |
| (c) renewal and non-renewal | Done 2026-11-02 — reviewed by the user |
| (d) settings, alerts, cron, templates + preview | Done 2026-11-02 — reviewed by the user |
| (e) documents | Done 2026-11-02 — reviewed by the user |
| (f) views, menus, filters | Done 2026-11-02 — reviewed by the user |
| (g) PDF (only if there is margin) | Done 2026-11-02 |

## Answers already given by the user (do not ask again)

- `auto_install = False` on the base module; `True` on bridge modules.
- Every new model with its own ABM gets chatter (`mail.thread` + `mail.activity.mixin`).
- Search filters / group-bys: those defined in section 10 of the document.
- New `res.partner` fields are searchable (filters "Aseguradoras", "Productores").
- Volume and chart of accounts: configurable parameters; no hardcoded account
  codes or volumes; account defaults empty with clear "missing configuration"
  messages; volume-dependent processes run in batches of configurable size.

## Decisions taken

Fase 1, Paso 0 (2026-11-02):

- **A1 Renewal**: "Renovar" creates the next draft, records the decision and the
  two-way link (`renewed_by_id` / `previous_policy_id`) without changing state.
  The final state is applied when the policy expires: Renovada if a (non-deleted)
  renewal exists, else No renovada if renewal type is "No renovar", else Vencida.
  Late renewal from Vencida → Renovada immediately. "Already renewed → no alerts"
  is keyed on `renewed_by_id`, not on state. "Renovar" is still allowed after
  "No renovar" (switches the decision, logged in chatter); both buttons hidden
  once renewed.
- **A2 Dates**: `date_to` is the last covered day (inclusive). On `date_to` the
  policy is still Por vencer ("vence hoy"); on `date_to + 1` it moves to
  Vencida / Renovada / No renovada. New setting: coverage start/end time
  (default 12:00). Details pending confirmation (see open items).
- **A3 Roles**: simplified to TWO groups, Usuario and Administrador (replaces the
  three groups of the prompt). Usuario loads/edits policies, renews, marks
  non-renewal, sees processes; cannot change settings. Administrador edits all
  settings (without needing to be Odoo system admin) and config ABMs.
- **A4 Uniqueness**: policy number unique per (insurer, company, number,
  date_from), so a renewal may reuse the number. Plus a policy flag
  "same number on renewal" (Yes/No) — exact behavior pending confirmation.
- **A5 Thresholds**: validated text "30,15,7" at company / branch / policy; empty
  inherits; most specific level with a value wins.
- **A6 Duration**: `relativedelta(date_to + 1, date_from)`; exact check
  `date_from + min <= date_to + 1 <= date_from + max`; defaults 1 / 12 months,
  default mode "block"; renewal copies the same relativedelta.
- **A7 Logo**: company logo served by Odoo (`/logo.png?company=N`) with alt text;
  layout must still work with images blocked.
- **A8–A12**: original Paso 0 proposals accepted by default (manual "request
  renewal" button only; reset to draft by Administrador from any state except
  Anulada, keeping alerts and links; state computed on confirm without emails,
  no alerts for already-passed thresholds, moving date_to resets alerts; hide
  costs is database-wide and internal alert emails carry no amounts; tags have
  no chatter, branches / insurable items / document types do).
- **A13**: `.gitignore` fixed (removed stray `cat <<EOF` line, added
  `!*/i18n/*.pot`); requirements doc renamed to `docs/requerimiento_funcional.md`.
- **Module icon**: user-provided logo (441x441 PNG, "Logo X.png") goes to
  `insurance_management/static/description/icon.png`.

- **Round 2 (2026-11-02)**:
  1. Coverage time setting: "12:00" (default) or "0:00" (never "24:00").
     Informative only (form + emails); does not change "covered today" nor
     transitions. With "0:00", wording is "until 0:00 of <date_to + 1>" since
     date_to is inclusive.
  2. On date_to the state stays Por vencer, with a "Vence hoy" ribbon/badge and
     a "Vence hoy" filter (7 states kept).
  3. date_to: expiry notice "vence hoy a las 12:00" (implicit day-0, only if not
     renewed). date_to + 1: state Vencida / Renovada / No renovada and
     "Póliza vencida" email ("venció") if not renewed, including No renovada.
  4. Two groups only: Usuario (sees and edits all policies, renews, marks
     non-renewal, sees each policy's alert history) and Administrador (same +
     configuration/settings + reset to draft). Hide costs kept as required by
     the prompt but defaults OFF; when ON, only users holding the implicit
     "Ver importes" group (assigned per user; Administrador always has it) see /
     edit amounts.
  5. Own settings form: Seguros › Configuración › Ajustes, editable by the
     insurance Administrador without Odoo system rights. Not duplicated in the
     general Odoo Settings.
  6. "Ver los procesos": user lacked context; interpreted as users seeing each
     policy's alert history and workflow (no cron/technical access).
  7. Policy flag "Keep number on renewal" (default No); Yes → renewal draft is
     born with the same number; the flag is copied to the renewal.
  8. Local test DB `insurance_p1_test` created on the ExternalSSD: tablespace
     `insurance_ssd` at `/Volumes/ExternalSSD/data/insurance_test/pgts`, Odoo
     filestore at `/Volumes/ExternalSSD/data/insurance_test/odoo-data`,
     addons path = Odoo 19 community + this repo only (no enterprise).
- **Branch names**: English source with es / es_AR translations (rule 2), data
  in `noupdate="1"`.

Fase 3 follow-ups (2026-11-11 / 2026-11-12):

- **Documents folder (RF-10)**: separate bridge `insurance_management_documents`
  (auto_install with Enterprise `documents`), restricted "Insurance" folder.
  Access levels documented in the guide (user asked to state them): insurance
  permission alone to upload/see files from the policy or claim; Documents /
  User + folder member (Viewer / Editor) to see / manage the folder; Documents
  System Administrator or an Editor member to share it; Documents
  Administrator does NOT see it unless member; "Hide costs" does not apply
  inside Documents.
- **Manual vehicle link** (user: "seria si la poliza es de tipo Automotor, sino
  que no aparezca el boton"): button only on confirmed policies of branches
  with object type Vehicle (covers Automotor and any other vehicle branch);
  hidden in draft (vehicle edited in the object list), no endorsement, logged
  in the chatter.
- **Dashboard** (user bug report): no repeated title, full width (no sheet),
  and the Insurance app opens on the dashboard instead of the policy list.
- **Sale / project bridges**: Claude's own call; the user may still ask to drop
  them after testing.
- **odoo.sh staging2 builds**: `-u` without tests; any traceback logged while a
  module loads marks the build red ("At least one test failed when loading the
  modules (<module>)"). Read the failing build's `update.log`, not `odoo.log`.
  Install hooks touching client files must not log tracebacks (mute known
  third-party warnings). Tests must also survive real data (other companies'
  records, neutralized crons, Argentina timezone: freeze time at noon).

## Stage notes

### (a) security, contacts, branches — 2026-11-02

- Odoo 19 has no group categories for users any more: groups hang from a
  `res.groups.privilege`. Privilege "Insurance" (es: "Seguros") under the core
  category `base.module_category_services`; groups `group_insurance_user`
  (implies `base.group_user`) and `group_insurance_manager` (implies user;
  root + admin members).
- `insurance.branch`: name (translate), code (unique per company incl. shared,
  `UniqueIndex` with COALESCE), sequence, active, object_type, alert_days
  (normalized "30,15,7" via `models/insurance_tools.py`), notify_user_ids,
  company_id (empty = shared), note; chatter. ACL: user read, manager CRUD;
  multi-company rule. 10 initial branches in `data/insurance_branch_data.xml`
  (noupdate), English names + es/es_AR translations.
- `res.partner`: `is_insurer`, `is_insurance_producer` (no groups, so other apps
  never fail reading partners), shown in tab "Sales & Purchase" after group
  `misc`; filters "Insurers"/"Producers" after `type_company`. The partner
  smart button with policies is deferred to stage (b) (needs the policy model).
- Menus: root "Insurance" (user) › Configuration (manager) › Branches.
- i18n: `.pot` exported with `odoo-bin i18n export -c <conf> -d <db>
  insurance_management -l pot` (module BEFORE `-l`); es.po / es_AR.po built
  from a msgid→msgstr map, 0 empty msgstr.
- Verified: 15 tests OK; manual check that a user edit of an initial branch
  (es_AR name + alert days) survives `-u`; install → uninstall (0 leftover
  ir.model.data) → reinstall OK.
- Test DB config used: Odoo 19 community addons + this repo only, db
  `insurance_p1_test`, run with `/Users/pablocampo/devzinapsia/odoo19/venv19`.

### (b) policy, insured objects, lifecycle — 2026-11-02

Implemented as designed (see models for details):
- `insurance.policy` (`models/insurance_policy.py`): fields of 4.1 without
  accounting; 7 states with `group_expand=True`; `_get_today()` honours the
  `insurance_today` context key (cron/tests); `_get_lifecycle_state(today)`
  (base: in_force / expired from date_to + 1) and `_apply_lifecycle_state()`
  are the extension points for (c) renewed/not_renewed and (d) expiring.
  Confirm = `_check_can_confirm()` + state from dates, no emails. Internal
  state writes need context `insurance_lifecycle_write=True` (LIFECYCLE_CTX);
  direct `state` writes raise. Locked states (expired, renewed, not_renewed,
  cancelled) only accept message_/activity_ fields and
  `_get_locked_writable_fields()` (empty; (c)/(d) extend it). Reset to draft:
  insurance manager only, hook `_check_can_reset_to_draft()` for phase 2.
  Only drafts can be deleted. Reference: lazy per-company `ir.sequence`
  (`SEG/%(range_year)s/`, yearly date ranges).
- Uniqueness: `UniqueIndex (company_id, insurer_id, policy_number, date_from)
  WHERE policy_number IS NOT NULL`.
- Duration limits on `res.company` (`insurance_min_duration_months`,
  `insurance_max_duration_months`, `insurance_duration_check` warning|block,
  default 1 / 12 / block); the settings form comes in (d).
- `insurance.policy.object`: changes on non-draft policies are logged on the
  policy chatter via `mail.tracking.value` (field-level groups respected);
  removal via wizard `insurance.policy.object.exclude`; no unlink once
  confirmed. `insurance.insured.item` master (chatter); its "Seguros (n)"
  button is Phase 3 (RF-15). `insurance.policy.tag` without menu/chatter.
- res.partner smart button "Policies in force" (count of in_force/expiring
  where partner is insurer or producer; field groups = insurance user).
- Views: policy list/form/search (filters In force, Covered today, Draft, My
  policies; group by state/branch/insurer/producer), insurable items, menus
  Insurance › Policies › {Policies, Insurable items}. Kanban, calendar,
  pivot, graph and section-10 filters are stage (f).
- `uninstall_hook` (`__init__.py`): deletes policies and the on-the-fly
  sequences before Odoo removes module data (otherwise FK errors on the
  initial branches and numbering surviving a reinstall).
- Test notes: tracking values are created at pre-commit — in tests call
  `self.env.cr.flush()` between "UI transactions" and invalidate
  `message_ids`; kanban column expansion is only in
  `with_context(read_group_expand=True).web_read_group(...)`.
- Verified: 46 tests OK; install → uninstall (0 errors, 0 leftovers incl.
  sequences, with a demo policy present) → reinstall OK; form checked in the
  browser in es_AR.

### (c) renewal and non-renewal — 2026-11-02

- Policy fields: previous_policy_id / renewed_by_id (ondelete set null),
  renewal_count (history chain), keep_number_on_renewal, non_renewal_reason,
  non_renewal_date, non_renewal_sent_date, renewal_request_sent_date.
- `_get_lifecycle_state`: past date_to → renewed (renewed_by_id) /
  not_renewed (renewal_type no_renew) / expired; before date_to keeps
  in_force/expiring (stage (d) computes expiring from thresholds).
- `action_renew` (Expiring/Expired only, once): `_prepare_renewal_vals`
  copies branch, insurer, producer, responsible, company, currency,
  coverage, deductible, tags and ACTIVE objects (with insured item link);
  dates = date_to + 1 and the same relativedelta; number only if
  keep_number_on_renewal. Premiums are NOT copied (new price from insurer).
  Late renewal of Expired → Renewed at once. Deleting the renewal draft
  (`unlink`) re-applies the lifecycle of the previous policy + chatter note.
- Non-renewal: wizard `insurance.policy.non.renewal` (reason required, send
  now, cc insurer, cc responsible) → `_mark_non_renewal` +
  `_send_non_renewal_instruction` (`message_post_with_source`, comment,
  producer + copies). Request renewal opens the standard composer with the
  template. Sent dates stamped by `message_post` override using context key
  `insurance_mail_kind` (MAIL_KIND_CTX).
- Producer templates (`data/mail_template_producer_data.xml`, noupdate):
  non-renewal instruction and renewal request; lang = producer lang;
  **`use_default_to` must be False** (Odoo 19 default True ignores
  `partner_to` and looks for a partner on the record). No amounts. Helpers
  `_get_mail_objects`, `_get_mail_object_label`, `_get_mail_validity`.
- Company field `insurance_coverage_time` ("12" default / "0"), used in the
  email validity text ("hasta las 12:00 del X" / "hasta las 0:00 del X+1").
- i18n: Odoo 19 exports a template body as ONE html msgid; translated with
  ordered phrase rules (scratchpad `es_html_rules.json` + `fill_po.py`,
  which fails if any rule's English phrase remains). Previews:
  `insurance_management/preview/*.html` (rendered es_AR, not installed).
- Verified: 59 tests OK; cycle clean (0 errors, no leftover tables /
  ir.model.data / sequences / templates); previews checked in the browser.
- Pending for (d): internal alert templates (expiry notice, expired), their
  previews, automatic non-renewal sending X days before (setting + policy
  field), cron, settings form (incl. coverage time and duration limits).

### (d) settings, alerts, cron, templates — 2026-11-02

- Settings: own TransientModel `insurance.settings` (wizard/insurance_settings.py,
  menu Insurance › Configuration › Settings, insurance manager only; Odoo's
  res.config.settings needs system admin). Saves to res.company (sudo):
  insurance_alert_days (default "30"), insurance_notify_user_ids,
  min/max duration + check, coverage time, non-renewal send mode/days;
  global: hide costs (group implication) and
  `insurance_management.cron_batch_size` (default 200). Buttons: run the
  expiry process now (method_direct_trigger), branches, email templates.
- Hide costs: implicit group `group_insurance_see_amounts`; manager implies
  it in XML; user gets it ONCE via `post_init_hook` (not in XML, or every
  `-u` would undo the setting). `groups=` on policy premium, premium_total,
  sum_insured_total, deductible_amount/percent, object sum_insured, item
  reference_value. Renewal creates as sudo (after check_access) and object
  tracking reads as sudo, so users without the group can still work.
- Policy: alert_days (normalized), effective_alert_days, notify_user_ids,
  non_renewal_send_mode/days (defaults from company), alert_ids, days_left,
  expires_today (+search; ribbon "Expires today", filter). Hierarchy:
  `_get_alert_days()` policy > branch > company; `_get_notify_users()`
  union + responsible (active internal only).
- Lifecycle: before date_to → expiring when days_left <= max threshold
  (always on date_to), else in_force.
- `insurance.policy.alert` log: alert_type (expiry_notice / expired),
  threshold_days, date_to (snapshot: changing date_to restarts), sent_on,
  skipped (covered by a closer notice), recipient_ids.
- Daily process: `_cron_process_expiry` (batches + `_commit_progress`) →
  `_process_expiry_batch(policies, today)` (savepoint per policy; tests call
  this one) → `_process_expiry(today)`: state, auto non-renewal, notice
  (thresholds + implicit 0; one notice = min of pending, larger ones logged
  as skipped), "expired" notice once the day after (expired / not_renewed).
  One mail.mail per user (template lang from context
  `insurance_recipient_lang`), chatter note, one updated activity of type
  `mail_activity_type_policy_expiry` for the responsible. Cron
  `ir_cron_insurance_policy_expiry` noupdate, daily 10:00 UTC, root.
- Internal templates (`data/mail_template_alert_data.xml`): subjects via
  `_get_alert_subject()` ("vence en N días / mañana / hoy / venció"),
  "View policy" button to `/mail/view?model=insurance.policy&res_id=N`,
  what-to-do line, first 3 objects (+N), no amounts. Previews regenerated
  in `preview/` (5 files).
- Test notes: Odoo sends its own "assigned to you" notification mail to the
  responsible — filter alert mails with `is_notification = False`. The
  `sms` module (installed in the test DB) adds "SMS Delivery error" to the
  .pot.
- Verified: 86 tests OK; clean cycle (0 errors; no leftover tables, data,
  sequences, templates, crons, groups); settings form, Notifications tab and
  previews checked in the browser (es_AR).

### (e) documents — 2026-11-02

- `insurance.document.type` (chatter; name translate, sequence, active,
  description), 7 initial types (noupdate) in
  `data/insurance_document_type_data.xml`; menu Configuration › Document
  types + link in the settings form. ACL user read / manager CRUD; shared
  across companies (no company_id).
- `ir.attachment.insurance_document_type_id` (ondelete restrict).
- Policy: `attachment_ids` O2M (res_id + domain res_model), `document_count`
  (all policy attachments, chatter ones included), smart button "Documents"
  (action `insurance_policy_document_action` on ir.attachment with our list
  / search views), tab "Documents" with button "Upload document" → wizard
  `insurance.policy.document.upload` (type + file required, chatter note).
  The tab list is `create="0"`: uploads always go through the wizard, so the
  type is mandatory there; chatter files show highlighted until typed.
  `attachment_ids` is in `_get_locked_writable_fields()` (documents allowed
  on locked policies, section 5). Attachment access follows the policy
  (ACL + multi-company rule), the lock lives in policy.write only.
- uninstall_hook also unlinks attachments with res_model `insurance.%`.
- Verified: 92 tests OK; clean cycle (0 errors, no leftover attachments,
  column, data, tables); Documents tab checked in the browser (es_AR).

### (f) views, menus, filters — 2026-11-02

- Policy action: kanban (default_group_by state, all 7 columns via
  group_expand, days-left / "Expires today" badges, activities, responsible),
  list, form, calendar (date_start = date_to, color by branch), pivot (branch
  × state, premium_total), graph (bar by branch/state), activity.
- Search filters (section 10, phase 1 subset): In force, Expire in 30 days
  (`context_today() + relativedelta(days=30)`), Expired without renewal
  (state expired), Expires today, Covered today, Draft, Not to be renewed,
  My policies, End date period; group by state, branch, insurer, producer,
  responsible, end date (month). "Con cuotas impagas" is phase 2.
- Reporting menu › Upcoming expirations (`insurance_policy_expiration_action`,
  in-force domain, default filter 30 days, list sorted by date_to + calendar
  + pivot). Other section-10 reports belong to phases 2/3.
- Amount fields disappear automatically from kanban/pivot/form for users
  without `group_insurance_see_amounts` (tested).
- Reference sequence year = year of the policy start date (sequence_date =
  date_from), e.g. a policy starting in 2025 gets SEG/2025/xxxx.
- Verified: 97 tests OK; clean cycle; kanban, report (30-day filter),
  calendar checked in the browser.

### (g) PDF reports — 2026-11-02

- `report/insurance_policy_report_templates.xml`: "Policy sheet"
  (`action_report_insurance_policy`: data, amounts, insured objects active
  and removed, coverages) and "Policies in force list"
  (`action_report_insurance_policy_list`, ordered by date_to), both bound to
  the Print menu; menu Reporting › Policies in force (PDF) runs
  `action_print_policies_in_force` (server action). Report models in
  `report/insurance_policy_report.py` compute `show_amounts` server-side.
- QWeb gotcha: the example text inside a `t-field`/`t-out` element is
  rendered as the DEFAULT when the value is empty — report placeholders
  removed (a removed-on date of "01/06/2026" was showing on active
  objects). Mail templates only keep examples where the row is guarded by
  `t-if` or the value is always set.
- wkhtmltopdf is not installed on this Mac: verified with
  `_render_qweb_html` / `/report/html/...` (odoo.sh has it).

### Fase 1 closing checks — 2026-11-02

- Activity summary of the daily process written in the responsible's
  language and chatter notes in the company language (the cron runs as a
  technical user). Chatter note warns when no user to notify has an email.
- Final verification: py_compile + XML OK; uninstall (0 errors, no
  leftovers) → install with 102 tests OK (0 unexpected errors; the only
  ERROR line is the intentional isolation test) → uninstall → reinstall
  (0 warnings/errors).
- Manual test (no mail server configured, port 25 closed, nothing sent):
  branch "Flota de prueba" (30,15,7), FLT-30 (30 days) and FLT-10 (10
  days); cron run twice by hand with `method_direct_trigger` (it uses its
  own cursor: read the results from a new session). Result: 4 queued
  emails (2 users × 2 policies, es_AR subjects, company sender), FLT-10
  got one notice (15) with 30 marked covered, one activity each for the
  responsible in Spanish, second run added nothing.
- Language tests made self-sufficient: they activate es_AR and call
  `env.ref("base.module_insurance_management")._update_translations(["es_AR"])`
  (activating a language does not load module terms). Verified on a FRESH
  database without Spanish preloaded (as odoo.sh builds): 102/102 OK.
- Final four-step cycle on insurance_p1_test: install + 102 tests OK →
  verified installed (cron active, 10 branches, 7 document types, 4
  templates) → uninstall (0 errors, 0 leftovers) → reinstall (0
  warnings/errors).
- NOT verified locally: real PDF output (wkhtmltopdf missing; check headers,
  footers and page breaks on odoo.sh staging) and email rendering in dark
  mode in real clients (designed for it: explicit colors, high-contrast
  button).
- Next: Hito 1 (the user confirms production use). Fase 2 only when the user
  writes "arrancá la Fase 2".

## Fase 2 — design drivers (user, 2026-11-03)

- Started in parallel with Fase 1 staging tests ("arrancá la Fase 2 en
  paralelo"); Hito 1 still pending.
- Policy volume unknown but "mucha": every volume-dependent process
  (installment generation, monthly accrual, automatic debits, import) must
  work in batches, be resumable and idempotent.
- The module will be reused by other clients: keep the base module generic
  (no client-specific assumptions); Enterprise, Argentine localization and
  checks only through bridge modules.
- Fase 3 note: the Fleet bridge must auto-link the insured object lines
  loaded in Fase 1/2 to `fleet.vehicle` by license plate (chassis as
  fallback), so nothing is reloaded.

## Fase 2 — Paso 0 findings (2026-11-03)

VERIFIED in a scratch DB (community + l10n_ar ar_ri chart + account_accountant
+ l10n_latam_check, dropped afterwards):
- Per-policy `account.payment.term` = N-1 `fixed` lines + 1 `percent` 100%
  line (remainder), `delay_type=days_after`, `nb_days` = due - invoice date:
  12 installments of 1,000,000.01 give exact payable lines (last absorbs
  rounding), right dates, in ARS and USD (fixed amounts are in the move
  currency). Percent lines must total 100 (`account_payment_term.py:156`).
- `account.payment.register` with `active_model='account.move.line'` on one
  payable line pays exactly that installment (skipping earlier ones);
  partial payments keep the bill open (`payment_difference_handling` 'open').
- AR chart bank journals have an outstanding account on their outbound
  methods (manual, own_checks) -> payments get a journal entry. A NEW credit
  card journal (type `credit`) has NO outstanding account -> payment without
  entry, cannot reconcile with the bill: must be configured (clear error).
- A draft `account.payment` linked with `invoice_ids` is NOT reconciled by
  `action_post()` (`account_payment.py:1125`): if generated payments stay in
  draft, the module must reconcile when they are posted.
- l10n_ar vendor bills require exactly one VAT tax per line, and not "VAT Not
  Applicable": "Create bill" must propose taxes (from the branch product).
- Odoo 19 payments: states draft / in_process / paid / canceled / rejected;
  no journal entry in draft (`_generate_journal_entry`, line 1068).
- Enterprise deferral (`account_accountant/models/account_move.py:551`):
  line fields deferred_start_date / deferred_end_date, ONE company-level
  deferred expense account (line 294); the bill line keeps the expense
  account.
- `l10n_latam_check` is community (depends account, base_vat); own checks =
  payment method `own_checks` with `l10n_latam.check` records (payment_date).
- Tests: `AccountTestInvoicingCommon` (`account/tests/common.py:45`).
RISKS / TO VERIFY:
- grupolara has `ingadhoc/account-payment` (account_payment_pro overrides
  `account.payment.action_post`, line 1262): test stage (e) against the
  client's ingadhoc submodules (temporary --addons-path) and inspect the MRO
  owner; glue module only if there is a conflict.
- Upgrade path: Fase 2 arrives as `-u` (new dependency `account`) on DBs with
  Fase 1 data (grupolara staging2): add an "upgrade from 19.0.1.0.1 with
  data" step to every cycle; migration scripts if fields change.

## Fase 2 — Paso 0 answers (user, 2026-11-03)

- Payment modes: unified list OK (automatic debit bank/card, deferred
  check/echeq, scheduled transfer, manual). User wants the possible payment
  means defined in Settings and assigned from the policy -> proposed model
  "insurance payment mode" (type, journal, payment method line, state of the
  generated payment draft/posted), so the payment state is decided per means
  (e.g. card -> posted).
- Accounts: user proposes a SERVICE PRODUCT with the accounting setup,
  selected in Settings (like the exchange difference setup) -> taxes and
  expense account from the product (one VAT per line for l10n_ar), branch /
  policy overrides per section 4.9 table; prepaid account + accrual journal
  in Settings for the module's own accrual.
- All clients use Enterprise. grupolara evidence (repo): Zinapsia glue modules
  for account_payment_pro and l10n_ar_payment_bundle exist -> assume
  account_payment_pro + l10n_latam_check + account_accountant in use.
  account_payment_pro: `to_pay_move_line_ids` + `_reconcile_after_post()` in
  `action_post` (reconciles the debts to pay when posting).
- Installments generated automatically and editable; installments dated
  before the go-live must NOT generate payments (historical).
- Generated payment state: a Settings parameter (now per payment mode).
- Parameter levels: section 4.9 table (confirmed).
- Endorsements: can increase the premium (sum insured grows) -> endorsements
  have their own installments (own bill, own installments, own accrual from
  the endorsement date). A NEGATIVE endorsement: credit note applied by
  default to the next pending installments (nearest first); the endorsement
  can choose "refund by the insurer" instead.
- Accrual: per-policy accrual plan in an editable GRID, generated
  automatically in EQUAL monthly parts (section 8.4 example); editable while
  not posted (e.g. when the insurer bills pro rata); months before the
  go-live date are not generated.
- Payment means: ABM "insurance payment mode" confirmed (type, journal,
  payment method line, generated payment state draft/posted); the policy's
  "payment journal" of section 4.1 becomes the policy's default payment
  mode; each installment inherits it and can change it.
- Go-live date in Settings: installments due before it are historical
  (paid, no payments, no entries).

### Fase 2 working agreement (user, 2026-11-03)
"Seguí con la Fase 2": run stages (b) to (i) WITHOUT stopping for review
between stages; when the whole phase AND the Knowledge user guide are done,
notify the user, then commit and push only with their confirmation.

### Fase 2 stages
| Stage | Status |
| --- | --- |
| (a) dependency, parameters (product, accounts, payment modes...), endorsements | Done 2026-11-03 |
| (b) installments | Done 2026-11-03 |
| (c) bills | Done 2026-11-03 |
| (d) accrual + Enterprise deferred bridge | Done 2026-11-03 |
| (e) payments, card, checks bridge (+ test with client ingadhoc modules) | Done 2026-11-03 |
| (f) unpaid installments | Done 2026-11-03 |
| (g) foreign currency | Done 2026-11-03 |
| (h) initial load and import | Done 2026-11-03 |
| (i) reports | Done 2026-11-03 |

### Fase 2 (a) — dependency, parameters, endorsements (2026-11-03)

- Module 19.0.2.0.0, depends += account. New models:
  `insurance.payment.mode` (ABM + chatter; type automatic_debit /
  deferred_check / scheduled_transfer / manual, journal, payment method line
  with REQUIRED outstanding account, generated payment state posted/draft),
  `insurance.endorsement.type` (8 kinds, seed data noupdate),
  `insurance.endorsement` (+ lines add/remove/change; reference
  POLICY/Enn; unique insurer number per policy; premium_difference with the
  amounts group; refund_mode; new_date_to / new_coverage / new_producer_id;
  confirm applies it with context ENDORSEMENT_CTX; confirmed never deleted).
- Policy: CONTRACT_FIELDS (number, branch, insurer, producer, dates,
  currency, premiums, deductible, coverage, company, objects) locked once
  In force/Expiring unless ENDORSEMENT_CTX (the Fase 1 transitional rule and
  the "remove object" wizard are retired; migration
  `migrations/19.0.2.0.0/post-migrate.py` drops the wizard's orphan table).
  Objects of a non-draft policy only change via endorsement
  (endorsement_in_id / endorsement_out_id). Extension skips the duration
  check (context insurance_skip_duration_check). Cancellation -> state
  cancelled.
- Accounting parameters (section 4.9 levels): company insurance_product_id,
  prepaid account, accrual journal, accrual_method (module/none; deferred
  added by the bridge later), billing_mode, default payment mode, go-live
  date, unpaid notify users; branch product / expense account / analytic /
  billing mode; policy billing_mode / accrual_method / payment_mode_id
  (stored computes with defaults, editable), expense / prepaid accounts,
  analytic (analytic.mixin). Resolvers `_get_insurance_product`,
  `_get_expense_account`, `_get_prepaid_account`,
  `_get_analytic_distribution`. Accounting fields carry accounting groups;
  in the insurance settings form they are only read/saved by
  account.group_account_manager (insurance admins without accounting can
  still save their part). Settings default_get/save handle m2o vs m2m.
- Tests: 122 OK (Fase 1 tests adapted to endorsements; new
  test_endorsements.py and test_accounting_parameters.py on
  AccountTestInvoicingCommon). Cycle: fresh install/uninstall clean;
  UPGRADE PATH verified: Fase 1 code (git worktree of 40cdbed) installed with
  real data -> `-u` to 19.0.2.0.0: 0 warnings, data intact, orphan table
  dropped, later uninstall clean.

### Fase 2 (b)-(i) — installments to reports (2026-11-03)

- Installments (`insurance.installment`): equal monthly parts, last one
  absorbs rounding; editable (amount/due date) until billed, paid or
  historical (`is_locked`); regenerating raises if any is locked. States
  pending / scheduled / paid / overdue / cancelled (stored compute, sudo on
  account lines). `amount_company` (stored, company currency: bill rate once
  billed, due-date rate before) feeds the per-month pivot.
- Bills: `_post` builds an archived per-bill payment term (percent lines +
  remainder) so payable lines = installments; after post, payable lines are
  linked to installments in due-date order. Credit notes of endorsements with
  refund_mode installments are reconciled with the nearest pending
  installments. `insurance_policy_id` on bills stays editable when posted
  (link the opening bill, RF-11).
- Payments: one path for every mode — `account.payment` created from
  `_get_payment_values()` (bridge hook) and posted if the mode says so;
  `account.payment.action_post` reconciles with the installment
  (idempotent). Automatic debit by the daily cron on the due date;
  deferred check / scheduled transfer when the bill is posted.
- Bridges: `insurance_management_account_accountant` (accrual method
  "Enterprise deferred expenses": deferred_start/end on the bill line;
  running policies deferred from go-live; uninstall falls back to "none") and
  `insurance_management_l10n_latam_check` (one own check per installment
  payment). Both auto_install; the base 19.0.2.0.0 post-migrate marks them
  for install on upgrade (Odoo never auto-installs a new auto_install module
  on a plain `-u`: verified).
- ingadhoc check (grupolara stack: account_payment_pro, l10n_ar_tax,
  receiptbooks, l10n_latam_check_ux): MRO — our `action_post` sits under
  ingadhoc's; all tests pass on that stack; plus a local-only probe on an
  ar_ri company: FA-A bill with VAT, 2 due dates, automatic debit -> OP-X
  with receiptbook, reconciled, installment paid. Withholdings were NOT
  configured in the probe: verify on staging2 with grupolara's real setup.
- Unpaid: overdue flag + `has_debt` + email template (once per
  installment, responsible + accounting users to notify, recipient language,
  amount only with see-amounts).
- Accrual: `insurance.accrual.line` plan per source move, editable until
  posted; cron posts one entry per policy and month (UniqueIndex), lock date
  -> first open day; cancellation folds future months into its month.
- Initial load/import: `insurance.import` + lines (JSON payload per policy,
  objects and installment overrides), template with a hidden technical-key
  row, per-row savepoint, key number + insurer + date_from, never updates an
  existing policy, hourly cron + "Process now". Opening balance control in
  settings (unaccrued of running policies vs prepaid balance before go-live).
- Reports: Installments per month (company currency), Cost by branch and
  insurer (SQL view over posted insurance bill product lines, company and
  original currency, default current year), policy PDF with endorsements
  and installments.
- Bill reset to draft / cancel: draft unlinks the payable lines (relinked
  on post, posted payments reconciled again, plan rebuilt only if the amount
  changed and nothing was accrued); cancel releases the installments and
  drops the open plan, and is refused when months were already accrued
  (credit note instead).
- Cron-written texts: accrual entries in the company language, import
  messages in the language of the import creator (CLAUDE.md lesson).
- RF-14 tested: EUR installment debited from the company-currency bank at
  the payment-date rate, exchange difference booked on reconciliation. The
  payment is created in the installment currency (amount editable while the
  payment is a draft).
- Tests: 163 (Community), 169 with both bridges (Enterprise) and 169 on the
  grupolara stack, 0 failures. Fresh DB with no preloaded language: install
  OK, uninstall with accounting data clean (only the archived per-bill
  payment term remains, still used by the posted bill), reinstall OK.
  Upgrade from Fase 1 with data (worktree 40cdbed + Enterprise +
  l10n_latam_check): 0 warnings, data intact, bridges installed in the same
  run. Bridge cycle install/uninstall (with a policy on "deferred")/reinstall
  OK. UI reviewed in the browser (policy tabs, settings, import, reports,
  bill).
- Fixed along the way: settings form onchange crashed with many2many
  defaults (now `Command.set`); insurance users without accounting rights
  could not reset to draft / read totals (sudo on accounting reads, grouped
  columns); Odoo's python term extractor took the technical keys after
  `_lt()` inside tuples as terms (template columns now dicts).

## Fase 3 — Paso 0 findings (2026-11-11)

Working agreement: Fase 3 is developed directly on `19.0` together with the
Fase 2 fixes (user, 2026-11-11: the module is not in production, they test
everything together on staging2). Base module version for Fase 3:
19.0.3.0.0. No code before the Paso 0 answers.

Current code (VERIFIED by reading it):
- Base depends on mail, contacts, account only. No fleet / hr / claim /
  surety code yet. `insurance.branch.object_type` has vehicle / person /
  property / contract / generic; `insurance.policy.object` has plate,
  chassis, engine, `insured_item_id` (master for property items only).
- Reusable for claim effects: endorsement kinds `remove_object` (line
  `exclusion_reason`), `cancellation` (sets the policy Cancelled, cancels
  installments not locked, `_close_accrual_plan(effective_date)`),
  `increase_sum` (sum rehabilitation).
- Odoo 19 fleet: `fleet.vehicle.license_plate`, `vin_sn` (chassis),
  `active`, `company_id`, `write_off_date`; `account_fleet` adds
  `vehicle_id` on bill lines (repair bill of a vehicle claim).
- Client (grupolara staging2): fleet / hr from Odoo, ingadhoc hr modules are
  UX only, zinapsia/rrhh has `hr_ar_base`; sale and project available;
  zinapsia/dashboards has `dashboards_base` + account dashboards (other repo).

VERIFIED in local DBs, changes rolled back (insurance_ent_test Enterprise,
insurance_apro_test with account_payment_pro):
- Claims receivable account must be `asset_receivable` (reconcilable):
  `account.payment.register` on the claim line (active_model
  account.move.line) creates an inbound payment and reconciles it. With a
  reconcilable `asset_current` account the wizard refuses ("nothing left to
  pay"). So the claim appears in receivable aging and cash forecast.
- Enterprise bank reconciliation (`_try_auto_reconcile_statement_lines`)
  already matches the claim line with no custom reconcile model: by
  reference (move `ref` = claim number, found inside the statement label)
  and by partner + exact residual. Odoo 19 reconcile models have no
  "invoice matching" rule type anymore, so the document's "modelo de
  conciliación incluido" is replaced by: claim entry ref = claim number,
  partner = insurer, maturity = estimated collection date.
- account_payment_pro: a CUSTOMER inbound payment from the insurer
  auto-fills `to_pay_move_line_ids` with the claim receivable line only
  (open premium bills are not picked); a SUPPLIER payment picks the bills
  only. Collecting a claim with adhoc's receipt works without a bridge.
- Claim state Collected must be derived from the claim line reconciliation
  (residual 0), as installments do, so bank rec, a manual payment and adhoc
  receipts all move it.

TO VERIFY in the stages:
- Fleet auto-link through renewal copy, endorsement add lines and import.
- Offset entries (unpaid premium discounted from the indemnity; direct
  payment to the workshop) with account_payment_pro installed.
- Upgrade 19.0.2.0.5 -> 19.0.3.0.0 with data, new bridges installed by the
  post-migrate (same rule as 19.0.2.0.5).

Paso 0 answers (user, 2026-11-11):
- Q2 surety execution entry: debit "Loss on surety executions" (configurable
  account), credit payable to the insurer (partner = insurer). Confirmed.
- 2026-11-11 "arrancá y terminá con toda la fase 3": run every stage without
  stopping (like Fase 2), notify at the end, commit/push only with the user's
  confirmation. The other Paso 0 proposals are taken as accepted:
  1 deductible: no entry nor account (net expense = repair bill - recovery),
    informative amount on the claim;
  3 "Until release": the policy does not expire while the guarantee is open
    (stays Expiring, activity to renew), renewal with the usual button;
  4 total loss: pending installments are cancelled (real cancellation
    endorsement); unpaid premium discounted from the indemnity -> offset entry;
  5 HR: link, smart buttons and history only; automatic insured payroll
    deferred (backlog);
  6 dashboard native in the base module (no dashboards_base dependency);
  7 claims: insurance users load and move states; approving (entry) and
    closing with difference also need account.group_account_invoice; claim
    amounts under the "see amounts" group;
  8 surety obligation: text in base + bridges for sale.order and
    project.project (4.7 / RF-13 name both);
  9 fleet auto-link by normalized plate, chassis fallback, same company, skip
    ambiguous / archived and report; no vehicle creation; "requires fleet
    vehicle" blocks confirming;
  10 vehicles without insurance: filter + dashboard counter, no emails;
  11 search / group-by / optional columns as proposed.
- Claim entries ship BEFORE Hito 2: accounting must still validate them.
- Implementation notes (2026-11-11): claim `state` is a stored compute over
  `workflow_state` + the claim line reconciliation (Collected, like the
  installment Paid); approval entry ref = "<SIN/...> - <insurer number>";
  offsets cancel the draft payments of offset installments (a posted one
  blocks); total loss -> remove endorsement (claim_id), the last object ->
  real cancellation endorsement + `cancel_reason`; base hooks for bridges:
  `insurance.policy.object._prepare_renewal_vals()`,
  `insurance.endorsement.line._prepare_object_vals()`; surety chains: only
  the policy without `renewed_by_id` counts (`_surety_is_open`, actions);
  until-release past date_to stays Expiring and counts as covered.
- Guide: new child article "Qué es una caución" under "Conceptos y alcance"
  (`01a_cauciones.html`, concept + module summary flagged as Fase 3 in
  development), user request.

Fase 3 verification (2026-11-11):
- Community + fleet/hr/sale/project bridges: 227 tests OK. Enterprise
  (account_accountant, l10n_latam_check, all Fase 3 bridges): 234 OK.
  account_payment_pro DB: 218 OK.
- Cycle on a fresh DB (insurance_cycle_f3, dropped): install base +
  fleet/hr/sale/project (4 bridges auto-installed), data (vehicle policy
  auto-linked, claim approved with entry, surety with sale order and
  project), uninstall the 4 bridges (0 ir_model_data, columns dropped),
  reinstall (post_init_hook relinked the vehicle; employee links are lost on
  uninstall, expected), uninstall base with claims and entries (0 tables,
  sequences, attachments, ir_model_data, account_move columns; no retry),
  reinstall base (bridges auto-installed).
- Upgrade with data 19.0.2.0.5 (worktree f81f7d2) -> 19.0.3.0.0 with fleet
  and hr installed: the post-migrate installed the fleet and hr bridges
  (not sale/project, their apps absent), the object was linked by
  normalized plate, new document types / cron / templates / rule created.
- i18n: pots re-exported, es/es_AR complete (0 empty msgstr), templates
  fully translated; verified in es_AR (states, menus, template body).
- Guide: 4 new articles (Siniestros, Cauciones, Flota y empleados, Tablero),
  inicio/conceptos/puesta en marcha/parametrización contable (point 9)/
  consultas/permisos/documentos/renovación/novedades updated; ZIP 23
  articles. Manual test cases: level 8 (8.0-8.12), docx rebuilt.
- Findings fixed during verification: group-restricted sale/project links
  must be copy=False and copied on renewal only when set (copy_data and
  renewal by code otherwise raise AccessError for users without the app);
  "Register collection" button added (Odoo has no register-payment action
  on journal items).

Stages (confirmed 2026-11-11; status updated at the end of each stage):
| Stage | Scope | Status |
| --- | --- | --- |
| (a) | Claim settings (accounts, journal, days without movement), branch overrides, `insurance.claim` model, sequence, security, views, menus, documents | Done 2026-11-11 (code + tests, 213 Community tests OK; i18n/docs in (j)) |
| (b) | Claim accounting: approval entry, collection, close with difference, offsets (unpaid premium, direct payment to the workshop) | Done 2026-11-11 (code + tests, 213 Community tests OK; i18n/docs in (j)) |
| (c) | Claim effect on the policy: none / reduces the sum insured / total loss / surety execution, replacement | Done 2026-11-11 (code + tests, 213 Community tests OK; i18n/docs in (j)) |
| (d) | Surety data (4.7), guarantee states, release with mandatory document, renewal type "Until release", release request and producer notice templates | Done 2026-11-11 (code + tests, 213 Community tests OK; i18n/docs in (j)) |
| (e) | Crons and alerts (claims without movement, surety release), reports: claims and recoveries, sureties by beneficiary | Done 2026-11-11 (code + tests, 213 Community tests OK; i18n/docs in (j)) |
| (f) | Bridge `insurance_management_fleet` | Done 2026-11-11 (227 Community tests OK with every bridge installed; i18n/docs in (j)) |
| (g) | Bridge `insurance_management_hr` | Done 2026-11-11 (227 Community tests OK with every bridge installed; i18n/docs in (j)) |
| (h) | Surety obligation bridges `insurance_management_sale` / `insurance_management_project` | Done 2026-11-11 (227 Community tests OK with every bridge installed; i18n/docs in (j)) |
| (i) | Dashboard | Done 2026-11-11 (227 Community tests OK with every bridge installed; i18n/docs in (j)) |
| (j) | i18n, migration, upgrade with data, guide (claims, sureties, fleet, HR, accounting setup), manual test cases | Done 2026-11-11 |

### 19.0.3.0.8 — Rejected automatic debits (2026-12-18, Lara feedback)
- Decision (user, 2026-12-18): fix both gaps found when a debit is rejected
  for lack of funds.
- `_can_generate_payment(retry=False)` / `_generate_payment(retry=False)`:
  with `retry=True` a `payment_id` in state canceled or rejected counts as
  absent and is replaced; the replacement is logged on the policy chatter.
  Only the user actions retry ("Generate payments" on the policy and the
  installment list action); the daily cron and posting a bill never do,
  because the bank did not debit (an automatic retry would book a payment
  that did not happen).
- `account.payment.action_reject`: for payments linked to an installment the
  journal entry is cancelled (`button_cancel`, which unreconciles) and the
  payment kept as rejected; other payments keep the core behaviour (entry
  posted). Core only sets the state.
- Tests: `test_rejected_debit_cancelled_and_debited_again`,
  `test_rejected_debit_reject_button`,
  `test_reject_other_payment_keeps_core_behaviour` (the first two fail on the
  old code); bridge `test_rejected_debit_debited_again` with
  `account_payment_pro` (grupolara's ingadhoc/OCA on the addons path).
- Guide 14_pagos "Débito automático rechazado" rewritten; manual case 3.9.
- Tests made robust to December: three tests asserted `in_force` on a policy
  of the current calendar year, which is `expiring` in its last month (failed
  on 2026-12-18); they now accept both. 249 tests OK (every bridge but
  payment_pro) + 5 payment_pro bridge tests OK.

### 19.0.3.0.7 — Cancellation accrual, late documents, labels (2026-11-23/28, user questions and requests)
- Decision (user, 2026-11-23): a cancellation on the 20th with its credit
  note must leave the cancellation month with only the covered days. Design
  chosen: `_close_accrual_plan` keeps expensing the whole rest in the
  cancellation month (robust if the refund never comes or is not exactly
  proportional); the plan of any document posted on a cancelled policy is
  clipped at the cancellation month (`_get_cancellation_date`), so the
  refund offsets that month. Example 1,200,000 / 12, cancelled 20/04, refund
  833,333.33: April = 100,000 + 800,000 - 833,333.33 = 66,666.67.
- Late documents (pre-existing bug found then): only one accrual entry per
  policy and month (unique index), so plan lines in months already accrued
  could never be posted (cron failed every night, prepaid left with a
  balance). Now `_create_accrual_lines` catches those months up in the first
  month without an accrual entry from the document date
  (`_get_open_accrual_month`); a refund received after the cancellation
  month was accrued reduces the expense of the month it is received in. A
  cancellation recorded after its month was accrued also goes to the first
  open month.
- 5 new tests (all fail on the previous code, pass now); 226/234 tests OK on
  the Enterprise DB. Not handled: with Enterprise deferred expenses the
  original bill keeps deferring to the old end date (net is right when the
  refund is proportional; grupolara uses the module method).
- Labels (user, 2026-11-28): dashboard "Policy expiration" (es "Vencimiento
  de pólizas", sentence case although the user wrote "Pólizas"),
  "Installments due this month" as the section title, indicators "Count"
  ("Cantidad") and "Amount to pay" ("Importe"; "Amount" / "Amount due" were
  already translated "Monto" / "Saldo pendiente"). Policy field
  `covered_today` string "Is in force" ("Está vigente"); the search filter
  "Covered today" kept on purpose (there is also a state filter "In force").
- i18n: es/es_AR rebuilt from the exported .pot with a sync script (pot
  order and references, msgstr kept). The 19.0.3.0.3 hand patch had left the
  25 settings help references stuck on the first entry of the .po (helps
  rendered fine anyway). Lesson: regenerate .po from the exported .pot,
  never insert references by anchoring on "#. module" lines.

### 19.0.3.0.4 to 19.0.3.0.6 — Accrual plan links, module icon (2026-11-23)
- Accrual plan list: `widget="many2one"` on Policy and Journal entry so the
  cells are links (a list that is not editable renders plain text without a
  widget; same as purchase_views.xml). Not clicked in a browser.
- Module icon: the user's square Zinapsia padlock logo (600x600 jpg) as a
  256x256 PNG in all 9 modules (`static/description/icon.png`, also the home
  menu `web_icon`). Ideal size agreed: square PNG 256 (Odoo apps use 100,
  ingadhoc 300). A first landscape version (19.0.3.0.5) was replaced.
  insurance_management version bumped so odoo.sh updates the menu icon.

### 19.0.3.0.3 — Guide wording, claim accounts, settings help (2026-11-16, user review of the guide)
- Guide: no "Fase"/"Hito" in user-facing articles (project language; kept in
  internal docs); "puente" -> "integración"; Fleet "Requires fleet vehicle"
  rewritten in user terms.
- Claim accounts reviewed against grupolara's chart (local copy):
  Siniestros a cobrar must be under 1.1.5 Otros créditos, tag "AR ESP: Otros
  Créditos", No comercial ON (the user had 1.1.3 / Créditos por Ventas);
  Recupero de siniestros OK (screenshot added); Pérdida por ejecución de
  cauciones out of 5.1.2 Gastos de producción, tag "Otros ingresos y
  egresos" — to validate with the accountant. Non-trade receivables only
  show in the aged receivable with the "Non trade receivable" filter.
- `insurance.settings`: every field mirrors the res.company help verbatim
  (translations reused).

### 19.0.3.0.2 — Dashboard layout and app home (2026-11-12, user bug report)
- Dashboard form without `<sheet>` (a sheet caps the width at 1400px, leaving
  an empty band on the right) and without the repeated "Insurance dashboard"
  title under Refresh. Cost card gets `name="cost"`; the fleet bridge
  (19.0.1.1.1) narrows it to `col-lg-3` so "Vehicles without insurance in
  force" sits on the same row.
- The Insurance root menu opens the dashboard (server action) instead of the
  policy list.
- Tests 227 OK (base + fleet + documents, Enterprise DB). Not checked in a
  browser (no local login available in this session).
- grupolara staging2 builds went red twice (2026-11-12). Reproduced on a
  restored staging2 backup (local DB `grupolara_s2_test`, kept on the SSD):
  - a6fa665: 4 base tests assumed an empty DB (cron active, cron count across
    companies, midnight-UTC freeze vs Argentina timezone) -> fixed, although
    odoo.sh does not run tests on staging2;
  - 125054d (the real cause): the documents bridge post_init_hook documented
    an encrypted policy PDF; Documents logged a traceback counting its pages
    (no PyCryptodome on odoo.sh). The hook now mutes that logger and flushes
    inside the block; new test with an unreadable PDF. Build green.
- Local Enterprise checkout pulled to 3f0044c (2026-11-12); it is a separate
  repo from community and had not been updated since 2026-03-09.

### 19.0.3.0.1 — Documents bridge and manual vehicle link (2026-11-11, user request)

- New bridge `insurance_management_documents` (depends documents,
  auto_install): `insurance.documents.mixin` (documents.mixin) on policies
  and claims -> every attachment also becomes a document of the company
  folder (default data folder "Insurance", restricted: access_internal
  none, access_via_link none), tags "Insurance policy" / "Insurance claim",
  partner = insurer. Company `insurance_documents_settings` (default on) +
  `insurance_documents_folder_id` in Documents settings (files
  centralization block, like documents_fleet). post_init_hook sets the
  folder and documents the existing policy / claim attachments
  (idempotent). VERIFIED: restricted folder is seen only by members
  (documents.access) and Documents System Administrators, not by Documents
  Administrators; sharing the folder gives access to existing and new
  documents; insurance users without Documents rights upload fine;
  trashing a document keeps the attachment on the policy, deleting it for
  good deletes the attachment. Install/uninstall/reinstall cycle clean
  (Enterprise DB); 19.0.3.0.1 post-migrate installs it on update.
- Fleet bridge 19.0.1.1.0: wizard "Link fleet vehicles" (policy header,
  only confirmed policies of vehicle branches) writes `vehicle_id` with
  MASTER_LINK_CTX and logs the changes on the policy.
- Guide: Documentos (access table), Flota y empleados, Permisos, Novedades
  19.0.3.0.1; test cases 8.10 (manual link) and 8.13 (Documents).

## User guide (Knowledge)

- `docs/guia_usuario/`: end-user implementation guide in Spanish, one HTML
  file per article in `articulos/`, packed by `build_knowledge_zip.py` into
  `guia_gestion_seguros_knowledge.zip` in the format of Zinapsia's
  `knowledge_transfer` (repo devzinapsia/knowledge, format_version 1:
  manifest.json + articles/<key>/body.html). Import: Knowledge › Transfer ›
  Import. Verified on 2026-11-03: imported in a scratch Odoo 19 Enterprise DB
  (12 articles, no warnings), tables and alert boxes render natively.
  Fase 2 update (2026-11-03): 17 articles (new: Endosos, Cuotas y facturas,
  Pagos y cuotas impagas, Devengamiento, Carga inicial e importación; the
  others updated; novedades 19.0.2.0.0). Same format, not re-imported yet.
- Sub-article "Parametrización contable" (child of "Puesta en marcha",
  2026-11-03, user request): accounts, journals, taxes, product, analytic,
  deferred, currency to create BEFORE the insurance accounting settings.
  **Extend it in every phase** (Fase 3: claims receivable, recoveries,
  surety bonds). Includes the Argentina setup of "Seguros a devengar"
  (code under 1.1.5 Otros créditos, not 1.1.1 Cajas y Bancos; no
  reconciliation; "Es Monetario" OFF because it is non-monetary and must be
  inflation-adjusted — account_ux sets it ON for current assets) with the
  user's screenshot. The ZIP builder now ships images from `img/` as
  knowledge_transfer attachments; verified 2026-11-03 by importing the
  18-article ZIP in a scratch Enterprise DB (image attached and rendered
  via /web/image).
- **Working rule**: update the guide with every module version that changes
  something visible to users (edit the article, the version in
  `00_inicio.html`, rebuild the ZIP, commit both). Since 2026-11-28 (user)
  the guide has NO "Novedades por versión" article: the version history
  lives in git and in this file.
- Pending: screenshots (the format supports attachments) once the UI is
  stable on staging.

## Deployments

| Date | Client repo / branch | Client commit | insurance commit | Notes |
| --- | --- | --- | --- | --- |
| 2026-11-28 | grupolara / **main** | 449d9d2 | 38277c8 (19.0.3.0.7) | First time on production: `.gitmodules` entry + submodule only (done in a separate worktree). NOT installed in the production DB. User chose this before testing 19.0.3.0.7 on staging2. |
| 2026-11-28 | grupolara / staging2 | b78eb3a | 38277c8 (19.0.3.0.7: cancellation accrual, late documents, dashboard titles, "Está vigente", guide without Novedades) | Another dev had moved `zinapsia/miscellaneous`; only the local working tree was realigned. |
| 2026-11-23 | grupolara / staging2 | 61bf891 | 908eda6 (19.0.3.0.6: square icon) | |
| 2026-11-23 | grupolara / staging2 | 90838f4 | — | Empty commit to trigger an odoo.sh rebuild (user request). |
| 2026-11-23 | grupolara / staging2 | 05a25e9 | 35b6119 (19.0.3.0.5: first new icon) | |
| 2026-11-23 | grupolara / staging2 | 635c1e0 | 6fcdf57 (19.0.3.0.4: accrual plan links) | |
| 2026-11-16 | grupolara / staging2 | 033cacb | ed6e828 (19.0.3.0.3: settings help, guide wording, claim accounts) | Another dev had moved `zinapsia/account-financial-tools`; only the local working tree was realigned. |
| 2026-11-12 | grupolara / staging2 | 25c4345 | 125054d (documents bridge install without traceback) | Build GREEN. 19.0.3.0.2 applied, documents bridge installed. User testing from here. |
| 2026-11-12 | grupolara / staging2 | ace8a26 | a6fa665 (tests robust to real data) | Build red (same documents traceback, see 19.0.3.0.2 notes). |
| 2026-11-12 | grupolara / staging2 | 296adfd | d3d791c (19.0.3.0.2: dashboard full width, app opens on the dashboard) | Build red: traceback while installing the documents bridge (encrypted PDF). |
| 2026-11-11 | grupolara / staging2 | 4e0676e | 9742da9 (19.0.3.0.1: documents bridge, manual vehicle link) | Build red, same cause. |
| 2026-11-10 | grupolara / staging2 | 98b330b | 238de5b (19.0.2.0.5: payments without insurance fields, account_payment_pro bridge, insurance fields on the bill left group) | Submodule update only; grupolara staging untouched. The upgrade installs insurance_management_account_payment_pro (post-migrate) and fixes the existing draft installment payments (debts = installment line only). |
| 2026-11-10 | grupolara / staging2 | b7212a6 | 5fafe80 (19.0.2.0.4: opening debt bill for running policies billed up front) | Submodule update only; grupolara staging untouched. Set the opening transitory account (and optionally an opening debt journal without documents) in Insurance settings before testing running policies. |
| 2026-11-10 | grupolara / staging2 | 04b0f68 | ba16794 (19.0.2.0.3: running policy installments, suggested amount to accrue, due debits) | Submodule update only; grupolara staging untouched. |
| 2026-11-05 | grupolara / staging2 | b93128f | 0974ae9 (19.0.2.0.2: warning on zero premium, test cases explain scheduled actions) | Submodule update only; grupolara staging untouched. |
| 2026-11-04 | grupolara / staging2 | 2d2d069 | 41396b9 (19.0.2.0.1: Not started state, insurable item history, type descriptions) | Submodule update only; grupolara staging untouched (user: "no actualizar staging"). |
| 2026-11-11 | grupolara / staging2 | 0d71856 | cb18b40 (19.0.3.0.0: Fase 3 + bridges fleet, hr, sale, project) | Submodule update only. The upgrade installs the Fase 3 bridges whose apps are installed (post-migrate) and links the vehicle objects by plate. Test with docs/casos_prueba_manual.md level 8. Hito 2 pending (claim entries). |
| 2026-11-03 | grupolara / staging2 | 17f835f | 02e32c8 (19.0.2.0.0: Fase 2 + 2 bridges) | Submodule update only. The 19.0.2.0.0 upgrade installs the bridges insurance_management_account_accountant and insurance_management_l10n_latam_check when their dependencies are installed. To test with docs/casos_prueba_manual.md. |
| 2026-11-03 | grupolara / staging2 | 0c62ef0 | 40cdbed (19.0.1.0.1: staging bugs 1-2) | Submodule update only (`git submodule update --remote --merge -- zinapsia/insurance`). |
| 2026-11-03 | grupolara / staging2 | a6bd5ef | 32b5ce7 (Fase 1) | New submodule `zinapsia/insurance` (branch 19.0, public repo, no deploy key needed). Module `insurance_management` 19.0.1.0.0 is NOT auto-installed: install "Gestión de seguros" from Apps. main and staging untouched. |

- Later commits on insurance 19.0 (e.g. 4bff8b7, CLAUDE.md lessons) do not
  change the module; grupolara keeps pointing at 32b5ce7 until the next
  `git submodule update --remote --merge -- zinapsia/insurance`.
- To check on odoo.sh staging2: real PDF output (wkhtmltopdf), emails in
  Outlook/Gmail (incl. dark mode), and that the staging database does not
  send real emails to producers before running the expiry process.
- Production (grupolara main) only after the user confirms staging2 testing
  passed (Section B branch caution). Exception 2026-11-28: the user
  explicitly chose to add the submodule to main before testing 19.0.3.0.7;
  installing the app in production still waits for the staging2 OK.

## Staging feedback (grupolara staging2)

| # | Reported | Resolution | Version |
| --- | --- | --- | --- |
| 1 | Creating a tag from the policy shows the color as a number | Added form and list views for `insurance.policy.tag` with `widget="color_picker"` (default form showed the raw integer) | 19.0.1.0.1 |
| 2 | Producer selector empty, only "Create and edit" | By design (RF-03/RF-04): only contacts marked as producer / insurer are listed and none were marked yet on staging. Added placeholders ("Contacts marked as producer/insurer") and field help explaining where to mark them; creating from the field already marks the contact (tested) | 19.0.1.0.1 |
| 3 | Allow several responsibles | Dropped by the user: one responsible; other people go in "Users to notify" (Notifications tab), who already get every alert email | — |
| 4 | Dashboard: repeated "Tablero de seguros" title under Refresh | Title removed (breadcrumb only) | 19.0.3.0.2 |
| 5 | Dashboard: empty band on the right | Form without sheet (full width); with fleet the cost card takes one column so the 4 cards share a row | 19.0.3.0.2 |
| 6 | Entering the Insurance app should open the dashboard | Root menu action = dashboard server action | 19.0.3.0.2 |
| 7 | staging2 build red "At least one test failed ... (insurance_management_documents)" | Traceback from Documents on an encrypted policy PDF during the bridge install hook; muted (125054d) | 19.0.3.0.2 |
| 8 | Guide talks about phases (Fase 1/2/3) although the module is finished | Phases and "Hito" removed from the user guide (kept in internal docs); "puente" replaced by "integración" | 19.0.3.0.3 |
| 9 | Fleet "Requires fleet vehicle" sentence in Puesta en marcha not understandable | Rewritten in user terms (Fleet app, Vehicle-type branches, what is blocked) | 19.0.3.0.3 |
| 10 | Claim accounts in Parametrización contable: screenshots and check of grupolara's accounts | AR field tables for the three accounts; Recupero screenshot added. Siniestros a cobrar: code 1.1.5, tag Otros Créditos, No comercial (user had 1.1.3 / Créditos por Ventas). Pérdida por ejecución: out of 5.1.2, tag Otros ingresos y egresos, to validate with the accountant | 19.0.3.0.3 |
| 11 | Insurance settings fields without help (tooltip) | Every insurance.settings field mirrors the res.company help (same msgid, po refs added) | 19.0.3.0.3 |
| 12 | Accrual plan: Policy and Journal entry should open the record | `widget="many2one"` on both columns | 19.0.3.0.4 |
| 13 | New module icon (twice) | Square 256x256 PNG in the 9 modules | 19.0.3.0.5 / 19.0.3.0.6 |
| 14 | What happens to the accrual on a cancellation? Cancellation on the 20th + credit note must prorate the month | Refund accrues in the cancellation month (or the month received if already accrued); late documents caught up in the first open month | 19.0.3.0.7 |
| 15 | Guide: remove "Novedades por versión" | Article removed from the guide and the ZIP | 19.0.3.0.7 |
| 16 | Dashboard titles and indicators; policy "Cubierta hoy" -> "Está vigente" | See 19.0.3.0.7 notes | 19.0.3.0.7 |
| 17 | Lara (2026-12-18): branch "Traslado de mercadería" | Already exists: `insurance_branch_cargo`, "Transporte de mercaderías", code TM, object type Property (noupdate: the client can rename it in Branches). "Mercadería" is also an insurable item type | — |
| 18 | Lara: "garantía de oferta" | It is the surety type Mantenimiento de oferta (`bid`), no new branch or type. Guide: synonym in 01a/18 and an example with how it ends (lost tender: release + returned; won: new performance bond, release the bid one; extension: change obligation end) | docs only |
| 19 | Lara: automatic debit rejected for lack of funds | Probed on core Odoo (2026-12-18): cancel left the installment without a way to debit again (`_can_generate_payment` needed `not payment_id`) and core "Reject" kept the entry reconciled (installment stayed Paid). Fixed on user request (2026-12-18), see 19.0.3.0.8 | 19.0.3.0.8 |
| 20 | Lara: should a claim ask for a collection journal? | No: the approval entry uses the claims journal of the settings; the bank is chosen when collecting (bank reconciliation or Registrar cobro); offsets and direct payments never touch a bank. One line added to 17_siniestros | docs only |

## Open ambiguities (Paso 0, Fase 1)

None open for Fase 1. All Paso 0 items were resolved (see "Decisions taken").
Possible follow-ups the user may ask for: reference year from the start date
vs. creation year; default policy view kanban vs. list; copying premiums on
renewal; allowing Renew from "In force".
- Manual test plan: `docs/casos_prueba_manual.md` (levels 0-7, simple to complex, Fases 1-2), also as `docs/casos_prueba_manual.docx` (one result box per case) built by `docs/build_casos_prueba_docx.js` from the .md: edit the .md, then rebuild the .docx.

### 19.0.2.0.1 — not started state, insurable item history, type descriptions (2026-11-03/04, user requests)

- The 7 initial document types and the 8 initial endorsement types (with a real-life example) get a description (English source, es/es_AR
  in the .po). They are `noupdate` data, so `migrations/19.0.2.0.1/
  post-migrate.py` fills the description only where it is still empty
  (descriptions written by users are kept), in English and in the active
  Spanish languages. Verified on the Fase 1 -> Fase 2 upgrade DB (es_AR
  only, en_US inactive): English and Spanish correct, a user-written
  description untouched. Tests: 163 on a fresh DB with no language, 169
  with both bridges.
- New state **Not started** (user request 2026-11-04): a policy confirmed
  before its start date is `not_started` (not covered, no expiry notices,
  endorsable and billable; contract data locked like in force). The daily
  process (now over CONFIRMED_STATES) starts it on its start date and sends
  the pending notice that day. Migration 19.0.2.0.1 moves the existing
  confirmed policies with a future start date. Renewals confirmed early are
  now Not started instead of In force.
- Insurable item: choosing it on an object (or an "add" endorsement line)
  proposes its name and its reference value as sum insured (same currency,
  see-amounts users, never over typed values); the item has a "Policies"
  smart button and an "Insurance history" tab.
- Tests: 167 on a fresh DB with no language, 173 with both bridges. Browser
  check (es_AR): kanban "Por iniciar" column, item history tab and button.
- Lesson (candidate for CLAUDE.md): when en_US is NOT an active language,
  writing a translated field with `with_context(lang="es_AR")` also replaces
  the en_US value (en_US is the fallback). In migrations write en_US first,
  then `record.update_field_translations(field, {lang: value})`.

### 19.0.2.0.2 — warning on zero premium (2026-11-04/05, user bug report)

- The Confirm button (context `insurance_check_amounts`) opens a warning
  dialog when the premium and/or total premium is zero (once confirmed they
  only change by endorsement): "Go back" or "Confirm anyway" (logged in the
  chatter). Never asked from code (import) nor to users without
  see-amounts.
- Bug found in the browser: the button context reached the dialog, so
  "Confirm anyway" opened the warning again and nothing was confirmed. Fixed
  (dialog confirms with the key off); the test now reproduces the web client
  context. Lesson: a button `context` propagates to the action it opens and
  to that dialog's buttons — tests of dialogs must create them with it.
- Tests: 169 Community, 175 with both bridges. Manual test cases: the
  conventions now explain step by step how to run a scheduled action by
  hand, with a table from the names used in the cases to the action names.

### 19.0.2.0.3 — running policies and payments feedback (2026-11-10, staging2 testing)

- Running policy marked (or "continues from" changed) after generating the
  installments: on save, the policy installments are marked/unmarked
  historical with the same rule as the generation (`_is_historical_installment`:
  number < continues from, or due before go-live). Billed or paid
  installments that would change block the save (cancel the bill first).
  The installment wizard only defaults "continues from" for running
  policies. `in_progress`, `continue_from_installment` and
  `unaccrued_amount` are `copy=False` (renewal already reset them).
- Amount still to accrue at go-live: onchange suggestion = net premium
  share (premium/total premium, as the bill line) of the installments not
  historical, in company currency; without installments, premium x
  remaining months / months. A typed amount (not one of the suggestions) is
  kept.
- Generate initial accrual: notification with months and total, chatter
  note; generating again replaces the initial plan while no month is
  accrued (error after).
- Generate payments also pays automatic debits already due (same rule as
  the daily process). Create bill says "already have a bill" when every
  installment is billed.
- Open question for the user: with module accrual, a running policy whose
  remaining installments are billed in Odoo AND whose unaccrued amount also
  enters with the opening entry puts both in the prepaid account, while
  only the unaccrued amount is accrued. Depends on whether the old system
  billed the whole premium up front (then link the opening bill, do not
  bill 4-12 again) or installment by installment.
- Tests: 178 Community, 184 with both bridges.

### 19.0.2.0.4 — opening debt of running policies billed up front (2026-11-10)

- Found while testing: with module accrual, a running policy got its
  unaccrued amount in the prepaid account from the opening entry AND its
  bill of installments 4-12 there too, while only the unaccrued amount was
  accrued (prepaid left with the bill amount forever).
- New policy field `opening_billing` (required, default `upfront`, existing
  policies get it on upgrade, verified from a 19.0.2.0.3 database):
  - `upfront` (user's case: the insurer billed the whole premium before the
    go-live): Create bill makes ONE opening debt bill whatever the billing
    mode: gross installments, no product, `tax_ids` cleared (VAT already
    taken in the original bill), account = company
    `insurance_opening_account_id`, invoice date = go-live - 1 day, journal
    = `insurance_opening_journal_id` if set (purchase journal without
    fiscal documents in Argentina), flag `account.move.insurance_opening_debt`.
    Not accrued, excluded from the cost report, still in amount due; one
    payable line per installment so debits/checks pay it. Error if the
    go-live date or the transitory account is missing. Enterprise bridge
    never sets deferral dates on it (context `insurance_opening_debt_bill`).
  - `installments`: normal bills (prepaid), accrued from max(go-live,
    date from). Bills dated before the go-live (old system, linked) are
    never accrued. Suggested amount to accrue = 0.
- Not in search/group-by/list (user: no, 2026-11-10). The
  Excel import has no column for it (default `upfront`).
- Tests: 181 Community, 188 with both bridges.

### 19.0.2.0.5 — installment payments with adhoc's payments (2026-11-10, staging2 testing)

- Found while testing case 3.1 on grupolara staging2: the draft payment of
  an installment showed in *Debts* every open payable line of the insurer
  (44 lines, 4.497.166,68): `account_payment_pro` auto-fills
  `to_pay_move_line_ids` from the partner and reconciles the oldest first
  on post. Reconciliation happened to be right (the user confirmed the
  posted OP) because our `action_post` sits under adhoc's and reconciles
  the installment line first, but only by MRO order, and the draft payment
  showed a wrong amount to pay.
- User decision: payments keep no insurance fields ("yo no tocaría los
  pagos"): `account.payment.insurance_installment_id` and the related
  `insurance_policy_id` removed (model, form view, i18n references). The
  link lives on `insurance.installment.payment_id`; `action_post` looks the
  installments up by it. Upgrade drops the column and the field records
  (verified).
- New bridge `insurance_management_account_payment_pro` (auto_install, user
  confirmed): `_get_payment_values` sets `to_pay_move_line_ids` to the
  installment line only; post_init_hook fixes the existing draft payments
  of installments. The base post-migrate 19.0.2.0.5 installs new bridges
  whose dependencies are all installed, now checking the dependency state
  (`unknown` for unavailable modules: the 19.0.2.0.0 version would try to
  install the Enterprise bridge on Community databases).
- Tests: 187 with account_payment_pro (grupolara ingadhoc submodules,
  read-only) including 4 bridge tests (draft and posted payments pay their
  installment while an older bill of the insurer stays open; install fixes
  existing drafts; manual payments keep adhoc's auto-fill). Upgrade from
  19.0.2.0.4 with account_payment_pro installs the bridge, drops the
  payment column. Install / uninstall / reinstall of the bridge: clean.
- Bill form (user request, 2026-11-10): Insurance policy / endorsement /
  installment moved from the right group to the end of `header_left_group`,
  view priority 90 so they land after `account_move_classification`'s
  field (below Classification) or, without it, below Auto-complete (core or
  purchase). Checked with get_view on both setups; 185 tests with
  account_payment_pro + classification + purchase.
