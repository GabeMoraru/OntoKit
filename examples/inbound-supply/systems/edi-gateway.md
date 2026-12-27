---
type: system
name: EDI gateway
kind: integration
status: confirmed
source: IT inventory
description: Sends POs (850) and receives order confirmations (855) and ship notices (856).
links:
  - { to: erp, type: feeds, label: confirmations and ship notices }
---
