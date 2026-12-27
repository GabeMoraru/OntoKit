---
type: object
name: Advance ship notice
synonyms: [ASN, ship notice, EDI 856]
status: confirmed
source: Receiving walkthrough
states: [received, matched, closed]
fields:
  po: { object: purchase-order }
  ship_date: { type: date }
  expected_arrival: { type: date }
  cartons: { type: number }
links:
  - { to: erp, type: stored_in, ref: inbound shipment table }
pain_points:
  - "A third of ASNs come late or never, so we can't plan the dock"
---
