When an income performance obligation is recognized, the recognition entry
also records the VAT on the accrued income (invoice to be issued) balance.

The VAT is computed in delta, like the accrued income itself: the entry
records the difference between the VAT expected on the accrued income balance
(once the entry is taken into account) and the VAT already recorded for the
performance obligation. The VAT and its counterpart always get the same
amount in the same entry.

The VAT rate is stored on the performance obligation when it is created from
its source (see the bridge modules for sale orders and contracts) and is not
updated afterwards. Without rate, no VAT is recorded.
