# Copyright 2026 ACSONE SA/NV
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PerfObligation(models.Model):
    _inherit = "perf.obligation"

    not_in_service = fields.Boolean(
        default=False,
        copy=False,
        tracking=True,
        help="Check while the service is not delivered yet. Nothing is "
        "recognized for such an obligation: when recognition entries are "
        "posted, its start date is postponed instead. Uncheck it once the "
        "service really starts.",
    )

    def _set_in_service(self):
        """Put the obligations in service (uncheck 'Not in Service').

        To be called by the modules that know when the service really starts
        (contract dates, activation event, ...). Obligations already in service
        are left untouched.
        """
        self.filtered("not_in_service").write({"not_in_service": False})

    def _postpone_not_in_service_obligations(self, date):
        """Obligations not in service are never recognized. When the posting date
        reaches their start date (the service did not start), the start date is
        moved to the first day of the month following the posting date and the
        schedule is regenerated, so the forecast stays as close as possible to
        reality. Obligations starting after *date* are ignored.

        Nothing is due before the new start date: the regenerated schedule only
        contains the correction of the amounts already recognized (e.g. an invoice
        issued while not in service). It is posted like any other schedule entry.

        The end date is never changed: if the new start date would be after it,
        an error is raised and the user has to review the dates or put the
        obligation in service.
        """
        to_postpone = self.filtered(
            lambda po: po.state == "open"
            and po.not_in_service
            and po.start_date
            and po.start_date <= date
        )
        if not to_postpone:
            return
        new_start_date = date + relativedelta(months=1, day=1)
        too_late = to_postpone.filtered(
            lambda po: po.end_date and new_start_date > po.end_date
        )
        if too_late:
            raise UserError(
                _(
                    "Cannot post recognition entries: the start date of "
                    "performance obligation(s) %(obligations)s, which are not in "
                    "service, would have to be postponed to %(start)s, which is "
                    "after their end date. Please review their dates or put them "
                    "in service.",
                    obligations=", ".join(too_late.mapped("display_name")),
                    start=new_start_date,
                )
            )
        # writing start_date flags the schedule for regeneration
        to_postpone.write({"start_date": new_start_date})
        to_postpone._process_pending_regenerations()

    @api.model
    def _post_recognition_moves(
        self, date, obligations=None, companies=None, post_now=False
    ):
        domain = [("not_in_service", "=", True)]
        if obligations is not None:
            domain.append(("id", "in", obligations.ids))
        else:
            domain.append(
                (
                    "company_id",
                    "in",
                    (companies or self.env.companies).ids,
                )
            )
        # the state and start date conditions are applied by the method itself
        self.search(domain)._postpone_not_in_service_obligations(date)
        return super()._post_recognition_moves(
            date,
            obligations=obligations,
            companies=companies,
            post_now=post_now,
        )
