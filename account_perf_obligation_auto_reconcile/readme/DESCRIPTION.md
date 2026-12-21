This module automatically reconciles the deferral and accrual balance sheet
lines of performance obligations once their balance returns to zero.

It applies to the four accounts configured in the accounting settings
(*Performance Obligations* section): deferred income, accrued income (not yet
invoiced), deferred expense and accrued expense. Only accounts that allow
reconciliation are handled, which makes the feature opt-in per account.

Whenever a journal entry linked to a performance obligation is posted on one of
these accounts, a background job is enqueued for the obligation and that
account. The job considers the posted journal items of the account linked to
the obligation (draft entries are ignored). If their balance is zero, all the
items that are not reconciled yet are reconciled together in a single
reconciliation, partially reconciled items being taken for their remaining
amount. If the balance is not zero anymore when the job runs, nothing is done.

The job fails, so that it can be handled manually or retried, if Odoo refuses
the reconciliation (for example because the account no longer allows it) or if
the open items cannot be fully reconciled (for example because one of them was
partially reconciled with an item that is not linked to the obligation).
