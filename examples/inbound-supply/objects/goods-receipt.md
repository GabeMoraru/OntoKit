---
type: object
name: Goods receipt
synonyms: [GR, receipt]
status: confirmed
source: Receiving walkthrough
states: [counted, posted]
fields:
  po: { object: purchase-order }
  quantities: { type: list, description: Counted quantity per SKU }
  exceptions: { type: list, description: "Short, over or damaged lines" }
links:
  - { to: wms, type: stored_in, ref: receipts }
---
