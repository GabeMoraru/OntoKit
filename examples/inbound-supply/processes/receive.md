---
type: process
name: Receive goods
status: confirmed
source: Receiving walkthrough
links:
  - { to: main-dc, type: located_at }
steps:
  receive-asn:
    name: Receive ship notice
    kind: trigger
    status: confirmed
    properties: { automation: automated }
    links:
      - { from: edi-gateway, type: performs }
      - { to: asn, type: writes }
      - { to: goods-arrive, type: next }
  goods-arrive:
    name: Truck arrives at the dock
    kind: trigger
    status: confirmed
    links:
      - { to: count-goods, type: next }
  count-goods:
    name: Count and check goods against the PO
    kind: decision
    status: confirmed
    properties: { automation: manual, handling_time: 25m }
    links:
      - { from: receiving-clerk, type: performs }
      - { to: purchase-order, type: reads }
      - { to: asn, type: reads }
      - { to: handheld-scanner, type: uses }
      - { to: post-receipt, type: next, condition: matches }
      - { to: handle-exception, type: next, condition: "short, over or damaged" }
    pain_points:
      - "We write counts on paper, then key them into the WMS"
  handle-exception:
    name: Handle receiving exception
    kind: task
    status: assumed
    source: Receiving walkthrough
    links:
      - { from: receiving-clerk, type: performs }
      - { from: buyer, type: performs }
      - { to: email, type: uses }
      - { to: post-receipt, type: next }
  post-receipt:
    name: Post goods receipt
    kind: task
    status: confirmed
    links:
      - { from: receiving-clerk, type: performs }
      - { to: wms, type: uses }
      - { to: goods-receipt, type: writes }
      - { to: put-away, type: next }
  put-away:
    name: Put away stock
    kind: outcome
    status: confirmed
    links:
      - { from: receiving-clerk, type: performs }
      - { to: sku, type: writes }
---
