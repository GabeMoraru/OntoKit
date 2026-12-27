---
type: process
name: Pay supplier
status: confirmed
source: Finance interview
steps:
  match-invoice:
    name: Match invoice to PO and receipt
    kind: decision
    status: confirmed
    properties: { automation: partial, volume: 110/week }
    links:
      - { from: ap-clerk, type: performs }
      - { to: invoice, type: reads }
      - { to: purchase-order, type: reads }
      - { to: goods-receipt, type: reads }
      - { to: pay-invoice, type: next, condition: within tolerance }
      - { to: resolve-mismatch, type: next, condition: outside tolerance }
  resolve-mismatch:
    name: Resolve mismatch with buyer and supplier
    kind: task
    status: confirmed
    links:
      - { from: ap-clerk, type: performs }
      - { from: buyer, type: performs }
      - { to: email, type: uses }
      - { to: invoice, type: writes }
      - { to: pay-invoice, type: next, condition: resolved }
    pain_points:
      - "Most mismatches trace back to a receipt keyed a day late"
  pay-invoice:
    name: Pay invoice
    kind: outcome
    status: confirmed
    properties: { automation: automated }
    links:
      - { from: erp, type: performs }
      - { to: invoice, type: writes }
---
