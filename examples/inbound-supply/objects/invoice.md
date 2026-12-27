---
type: object
name: Supplier invoice
synonyms: [invoice, bill]
status: confirmed
source: Finance interview
states: [received, matched, on-hold, approved, paid]
fields:
  po: { object: purchase-order }
  amount: { type: money }
actions:
  hold:
    name: Put on hold
    by: [ap-clerk]
    from: [received]
    to: on-hold
    rules: [three-way-match]
  approve:
    name: Approve for payment
    by: [ap-clerk]
    from: [matched, on-hold]
    to: approved
    rules: [three-way-match]
links:
  - { to: erp, type: stored_in, ref: AP invoices }
---
