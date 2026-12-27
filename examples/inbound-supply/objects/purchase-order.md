---
type: object
name: Purchase order
synonyms: [PO]
avoid: [order]
status: confirmed
source: Buyer walkthrough
states: [draft, approved, sent, confirmed, part-received, received, closed, cancelled]
fields:
  po_number: { type: text, key: true }
  supplier: { type: text, description: The supplier's account number in the ERP }
  lines: { object: sku, many: true, description: SKUs with quantity and unit price }
  promised_date: { type: date, owner: buyer, description: The ship date the supplier confirmed }
  total: { type: money }
actions:
  approve:
    name: Approve PO
    by: [buyer]
    from: [draft]
    to: approved
    approval: procurement-lead
    rules: [po-approval-limits]
  send:
    name: Send PO
    by: [erp]
    from: [approved]
    to: sent
  confirm:
    name: Record supplier confirmation
    by: [edi-gateway, buyer]
    from: [sent]
    to: confirmed
  cancel:
    name: Cancel PO
    by: [buyer]
    from: [draft, approved, sent, confirmed]
    to: cancelled
links:
  - { to: erp, type: stored_in, ref: purchase order header and lines }
---
In this business "order" means a customer order, so a purchase order is always "PO".
