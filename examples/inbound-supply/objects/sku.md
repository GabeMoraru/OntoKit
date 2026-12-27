---
type: object
name: SKU
synonyms: [item, product]
status: confirmed
source: Buyer walkthrough
fields:
  sku_code: { type: text, key: true }
  reorder_point: { type: number, owner: buyer }
  on_hand: { type: number, owner: wms }
links:
  - { to: erp, type: stored_in, ref: item master }
  - { to: planning-sheet, type: stored_in, ref: reorder points tab }
---
