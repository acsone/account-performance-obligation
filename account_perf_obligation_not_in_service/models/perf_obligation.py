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
    def _get_draft_recognition_moves(self, date, obligations=None, companies=None):
        """Never select the recognition moves that would recognize revenue for an
        obligation not in service.

        The only exception is the correction of an amount recognized before the
        start date (e.g. an invoice issued while not in service): it brings the
        recognized amount back to 0 and must be posted.
        """
        moves = super()._get_draft_recognition_moves(
            date, obligations=obligations, companies=companies
        )
        return moves.filtered(lambda move: self._is_postable_draft_move(move, date))

    @api.model
    def _is_postable_draft_move(self, move, date):
        for obligation in move.line_ids.perf_obligation_id.filtered("not_in_service"):
            # After the postponement, a schedule move dated before the start date
            # can only be a correction: nothing is due before the service starts.
            is_correction = (
                move.perf_obligation_schedule_move
                and obligation.start_date
                and obligation.start_date > date
            )
            if not is_correction:
                return False
        return True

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
        # The moves of obligations not in service are excluded from the posting
        # by _get_draft_recognition_moves except their corrections.
        return super()._post_recognition_moves(
            date,
            obligations=obligations,
            companies=companies,
            post_now=post_now,
        )
