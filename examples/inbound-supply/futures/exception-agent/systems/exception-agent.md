---
type: system
name: Exception agent
kind: ai-agent
description: Checks open POs against confirmations and ship notices every hour.
links:
  - { to: purchase-order, type: reads }
  - { to: asn, type: reads }
  - { to: sku, type: reads }
---
