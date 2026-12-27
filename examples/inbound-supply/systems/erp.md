---
type: system
name: ERP
kind: app
status: confirmed
source: IT inventory
properties: { access: api, deployment: saas }
links:
  - { to: wms, type: feeds, label: open POs, properties: { mode: batch, frequency: hourly } }
---
Holds suppliers, purchase orders, receipts and invoices. Finance owns its configuration.
