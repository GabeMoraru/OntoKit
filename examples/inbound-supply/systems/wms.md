---
type: system
name: Warehouse management system
kind: app
status: confirmed
source: Receiving walkthrough
properties: { access: db, deployment: on_prem }
links:
  - { to: erp, type: feeds, label: goods receipts, properties: { mode: batch, frequency: nightly } }
pain_points:
  - "Receipts reach the ERP overnight, so buyers see yesterday's stock"
---
