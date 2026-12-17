1. In the accounting settings (*Performance Obligations* section), configure
   the recognition balance sheet accounts, and enable *Allow Reconciliation* on
   the accounts you want to reconcile automatically (deferred income, accrued
   income, deferred expense, accrued expense).
2. Post journal entries linked to performance obligations as usual (recognition
   entries, invoices, bills). A reconciliation job is enqueued for each
   obligation and each of these accounts found on the posted entries.
3. When the job runs, if the posted balance of the account for the obligation
   is zero, its unreconciled journal items are reconciled together and get a
   matching number. Otherwise nothing happens, and the account is checked again
   the next time an entry is posted on it for this obligation.
4. If a job fails, open it in the job queue: fix the cause (for example
   unreconcile the partial reconciliation with an item outside the obligation,
   or allow reconciliation on the account) and requeue it, or reconcile the
   items manually.
