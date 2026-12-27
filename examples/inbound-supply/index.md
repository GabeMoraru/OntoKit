---
ontokit: 2
name: Inbound supply
description: How a fictional regional hardware distributor buys stock and receives it, from a low-stock signal to a matched invoice.
assumptions:
  - text: "Out of scope: customer orders, returns and outbound shipping"
  - text: About 120 purchase orders a week go to 40 suppliers
    source: Ops review
  - text: "Planned: the WMS upgrade in March adds handheld receiving"
    applies_to: [wms]
    source: Ops review
open_questions:
  - text: Who decides whether a short shipment is accepted or refused?
    applies_to: [handle-exception]
  - text: Does every supplier send ASNs through EDI, or do some email them?
    applies_to: [asn, edi-gateway]
---
This bundle maps inbound supply at one distribution center. It is an example: the company, its people and its numbers are invented.
