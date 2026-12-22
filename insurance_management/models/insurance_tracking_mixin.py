from markupsafe import Markup

from odoo import fields, models

# Keys of the tracking values used by mail.mail_tracking_template.
RENDER_KEYS = ("company_name", "field_label", "old_value", "new_value")


class InsuranceTrackingMixin(models.AbstractModel):
    """Keep the changes of the restricted fields away from the message body.

    Odoo writes the tracked changes in the body of the message, readable by
    everyone who can read the record. The changes of the fields with access
    groups (amounts, accounts) are stored apart instead, and only added to the
    message shown to the users who can read each field."""

    _name = "insurance.tracking.mixin"
    _inherit = ["mail.thread"]
    _description = "Insurance: tracking of restricted fields"

    def _insurance_restricted_trackings(self, tracking_values):
        """Tracking values of the fields with access groups, ready to store."""
        restricted = []
        for values in tracking_values or []:
            # The field may belong to another model (insured objects are
            # logged on their policy).
            field = self.env["ir.model.fields"].sudo().browse(values.get("field_id") or [])
            model_field = field and self.env[field.model]._fields.get(field.name)
            if not model_field or model_field.groups:
                restricted.append(
                    {
                        "model": field.model or self._name,
                        "field": values.get("field_name"),
                        **{key: values[key] for key in RENDER_KEYS if values.get(key)},
                    }
                )
        return restricted

    def _message_compute_body_with_trackings(self, body, tracking_values):
        free = [values for values in tracking_values if not self._insurance_restricted_trackings([values])]
        if free:
            return super()._message_compute_body_with_trackings(body, free)
        # Never leave the message empty: it would be shown as removed.
        return body or self._insurance_restricted_notice()

    def _insurance_restricted_notice(self):
        """Shown to the users who cannot read any change of the message."""
        return Markup("<div>%s</div>") % self.env._("Restricted information updated")

    def _get_message_create_valid_field_names(self):
        return super()._get_message_create_valid_field_names() | {"insurance_restricted_trackings"}

    def _message_create(self, values_list):
        for values in values_list:
            restricted = self._insurance_restricted_trackings(values.get("tracking_values"))
            if restricted:
                values["insurance_restricted_trackings"] = {
                    "values": restricted,
                    "notice_only": values.get("body") == self._insurance_restricted_notice(),
                }
        return super()._message_create(values_list)


class MailMessage(models.Model):
    _inherit = "mail.message"

    insurance_restricted_trackings = fields.Json(
        string="Restricted insurance changes",
        groups="base.group_system",
        help="Changes of insurance fields with access groups, shown only to the users who can read them.",
    )

    def _insurance_body_with_restricted(self):
        """Body of the message plus the restricted changes the current user
        can read."""
        self.ensure_one()
        # Access is checked for the real user, even on sudo records.
        env = self.env(su=False)
        visible = []
        restricted = self.sudo().insurance_restricted_trackings or {}
        for values in restricted.get("values", []):
            model = env.get(values["model"])
            field = model is not None and model._fields.get(values["field"])
            if field and model.has_field_access(field, "read"):
                visible.append(values)
        if not visible:
            return self.body
        body = "" if restricted["notice_only"] else self.body or ""
        return self.env["mail.thread"]._message_compute_body_with_trackings(body, visible)

    def _store_message_fields(self, res, **kwargs):
        super()._store_message_fields(res, **kwargs)
        if res.is_for_current_user():
            res.attr(
                "body",
                value=lambda message: message._insurance_body_with_restricted(),
                predicate=lambda message: bool(message.sudo().insurance_restricted_trackings),
            )
