Bridge between `account_perf_obligation_accrued_vat` and
`account_perf_obligation_contract`.

When a performance obligation is created from a  contract line, the VAT
rate that the invoice lines will get is stored on the obligation: the sale
taxes of the product, mapped by the fiscal position of the contract (or of the
customer if the contract has none). Only one percentage tax is supported. The
rate is then frozen: it is not updated when the contract line changes.
