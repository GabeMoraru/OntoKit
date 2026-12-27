---
type: process
name: Replenish stock
status: confirmed
source: Buyer walkthrough
steps:
  review-stock:
    name: Review stock against reorder points
    kind: trigger
    status: confirmed
    properties: { automation: manual, frequency: weekly, handling_time: 4h }
    links:
      - { from: buyer, type: performs }
      - { to: planning-sheet, type: uses }
      - { to: sku, type: reads }
      - { to: raise-po, type: next }
    pain_points:
      - "The sheet only refreshes on Mondays, so we reorder late"
  raise-po:
    name: Raise PO
    kind: task
    status: confirmed
    links:
      - { from: buyer, type: performs }
      - { to: purchase-order, type: writes }
      - { to: approve-po, type: next }
  approve-po:
    name: Approve PO
    kind: decision
    status: confirmed
    links:
      - { from: procurement-lead, type: performs }
      - { to: purchase-order, type: writes }
      - { to: send-po, type: next, condition: within limits or approved }
      - { to: raise-po, type: next, condition: rejected, label: rework }
  send-po:
    name: Send PO to supplier
    kind: task
    status: confirmed
    properties: { automation: automated }
    links:
      - { from: erp, type: performs }
      - { to: edi-gateway, type: uses }
      - { to: confirm-po, type: next }
  confirm-po:
    name: Supplier confirms dates
    kind: task
    status: confirmed
    links:
      - { from: supplier, type: performs }
      - { to: purchase-order, type: writes }
      - { to: flag-late-po, type: next, condition: no confirmation in 2 days or ship notice late }
  flag-late-po:
    name: Flag late PO and draft the chase
    kind: task
    replaces: [chase-supplier]
    properties: { automation: automated, human_role: approve }
    links:
      - { from: exception-agent, type: performs }
      - { to: purchase-order, type: reads }
      - { to: asn, type: reads }
      - { to: approve-chase, type: next }
  approve-chase:
    name: Approve and send the chase
    kind: decision
    properties: { automation: manual, handling_time: 2m }
    links:
      - { from: buyer, type: performs }
      - { to: email, type: uses }
      - { to: purchase-order, type: writes }
---
