Bridge between `account_perf_obligation_accrued_vat` and
`account_perf_obligation_sale`.

When a performance obligation is created from a sale order line, the VAT rate
of the line (its only percentage tax) is stored on the obligation. The rate is
then frozen: it is not updated when the sale order line changes.
