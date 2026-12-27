# Inbound supply (current)

How a fictional regional hardware distributor buys stock and receives it, from a low-stock signal to a matched invoice.

40 elements and 68 links. 37 confirmed, 2 assumed, 1 unknown.

## Measures and goals

- **On time in full**: share of PO lines received complete by the promised date, from 82% to 95%. Applies to Purchase order. Source: Ops review.
- **Receipt lag**: hours from truck arrival to goods receipt posted, from 30 to 4. Applies to Receive goods. Source: Ops review.

## Pay supplier

Owned by Accounts payable clerk.

- Source: Finance interview

1. **Match invoice to PO and receipt** (decision). Done by Accounts payable clerk. Reads Supplier invoice, Purchase order and Goods receipt. If within tolerance, next is Pay invoice. If outside tolerance, next is Resolve mismatch with buyer and supplier.
    - Details: automation: partial, volume: 110/week
    - Rules and measures: Three-way match tolerance
2. **Resolve mismatch with buyer and supplier** (task). Done by Accounts payable clerk and Buyer. Uses Email. Writes Supplier invoice. If resolved, next is Pay invoice.
    - Pain point: Most mismatches trace back to a receipt keyed a day late
3. **Pay invoice** (outcome). Done by ERP. Writes Supplier invoice. The flow ends here.
    - Details: automation: automated

## Receive goods

Located at Main distribution center.

- Rules and measures: Receipt lag
- Source: Receiving walkthrough

1. **Receive ship notice** (trigger). Done by EDI gateway. Writes Advance ship notice. Next is Truck arrives at the dock.
    - Details: automation: automated
2. **Truck arrives at the dock** (trigger). Next is Count and check goods against the PO.
3. **Count and check goods against the PO** (decision). Done by Receiving clerk. Reads Purchase order and Advance ship notice. Uses Handheld scanner. If matches, next is Post goods receipt. If short, over or damaged, next is Handle receiving exception.
    - Details: automation: manual, handling time: 25m
    - Pain point: We write counts on paper, then key them into the WMS
4. **Handle receiving exception** (task, assumed). Done by Receiving clerk (assumed) and Buyer (assumed). Uses Email (assumed). Next is Post goods receipt.
    - Source: Receiving walkthrough
5. **Post goods receipt** (task). Done by Receiving clerk. Uses Warehouse management system. Writes Goods receipt. Next is Put away stock.
6. **Put away stock** (outcome). Done by Receiving clerk. Writes SKU. The flow ends here.

## Replenish stock

Owned by Buyer.

- Source: Buyer walkthrough

1. **Review stock against reorder points** (trigger). Done by Buyer. Uses Planning spreadsheet. Reads SKU. Next is Raise PO.
    - Details: automation: manual, frequency: weekly, handling time: 4h
    - Pain point: The sheet only refreshes on Mondays, so we reorder late
2. **Raise PO** (task). Done by Buyer. Writes Purchase order. Next is Approve PO.
3. **Approve PO** (decision). Done by Procurement lead. Writes Purchase order. If within limits or approved, next is Send PO to supplier. If rejected, next is Raise PO (rework).
    - Rules and measures: PO approval limits
4. **Send PO to supplier** (task). Done by ERP. Uses EDI gateway. Next is Supplier confirms dates.
    - Details: automation: automated
5. **Supplier confirms dates** (task). Done by Supplier. Writes Purchase order. If no confirmation in 2 days, next is Chase supplier for a ship date.
6. **Chase supplier for a ship date** (task). Done by Buyer. Uses Email. Writes Purchase order. The flow ends here.
    - Details: automation: manual, volume: 40/week, handling time: 15m
    - Pain point: Phone and email back and forth, and the answer lives in someone's inbox
    - Opportunity: Draft the chase email automatically and log the reply on the PO
    - Rules and measures: When to expedite a late PO

## Business objects

- **Advance ship notice**. Stored in ERP (inbound shipment table). Written by Receive ship notice. Read by Count and check goods against the PO.
  - Also called ASN, ship notice and EDI 856.
  - States: received, matched, closed.
  - Field po (refers to Purchase order).
  - Field ship_date (date).
  - Field expected_arrival (date).
  - Field cartons (number).
  - Pain point: A third of ASNs come late or never, so we can't plan the dock
  - Source: Receiving walkthrough
- **Goods receipt**. Stored in Warehouse management system (receipts). Read by Match invoice to PO and receipt. Written by Post goods receipt.
  - Also called GR and receipt.
  - States: counted, posted.
  - Field po (refers to Purchase order).
  - Field quantities (list): Counted quantity per SKU.
  - Field exceptions (list): Short, over or damaged lines.
  - Source: Receiving walkthrough
- **Supplier invoice**. Stored in ERP (AP invoices). Read by Match invoice to PO and receipt. Written by Resolve mismatch with buyer and supplier and Pay invoice.
  - Also called invoice and bill.
  - States: received, matched, on-hold, approved, paid.
  - Field po (refers to Purchase order).
  - Field amount (money).
  - Action Put on hold: by Accounts payable clerk, from received, to on-hold, rules: Three-way match tolerance.
  - Action Approve for payment: by Accounts payable clerk, from matched or on-hold, to approved, rules: Three-way match tolerance.
  - Rules and measures: Three-way match tolerance
  - Source: Finance interview
- **Purchase order**. Stored in ERP (purchase order header and lines). Read by Match invoice to PO and receipt and Count and check goods against the PO. Written by Raise PO, Approve PO, Supplier confirms dates and Chase supplier for a ship date.
  - Also called PO.
  - Don't call it order.
  - States: draft, approved, sent, confirmed, part-received, received, closed, cancelled.
  - Field po_number (text, key).
  - Field supplier (text): The supplier's account number in the ERP.
  - Field lines (refers to several SKU): SKUs with quantity and unit price.
  - Field promised_date (date, set by Buyer): The ship date the supplier confirmed.
  - Field total (money).
  - Action Approve PO: by Buyer, from draft, to approved, needs approval from Procurement lead, rules: PO approval limits.
  - Action Send PO: by ERP, from approved, to sent.
  - Action Record supplier confirmation: by EDI gateway and Buyer, from sent, to confirmed.
  - Action Cancel PO: by Buyer, from draft or approved or sent or confirmed, to cancelled.
  - Rules and measures: On time in full, When to expedite a late PO and PO approval limits
  - Source: Buyer walkthrough

    In this business "order" means a customer order, so a purchase order is always "PO".
- **SKU**. Stored in ERP (item master) and Planning spreadsheet (reorder points tab). Written by Put away stock. Read by Review stock against reorder points.
  - Also called item and product.
  - Field sku_code (text, key).
  - Field reorder_point (number, set by Buyer).
  - Field on_hand (number, set by Warehouse management system).
  - Source: Buyer walkthrough

## People and teams

- **Accounts payable clerk** (role). Performs Match invoice to PO and receipt and Resolve mismatch with buyer and supplier. Owns Pay supplier.
  - Source: Finance interview
- **Buyer** (role). Performs Resolve mismatch with buyer and supplier, Handle receiving exception (assumed), Review stock against reorder points, Raise PO and Chase supplier for a ship date. Owns Replenish stock.
  - Details: headcount: 3
  - Pain point: Half my week goes on chasing suppliers for ship dates
  - Source: Buyer walkthrough
- **Procurement lead** (role). Performs Approve PO. Owns PO approval limits and On time in full.
  - Source: Buyer walkthrough
- **Receiving clerk** (role). Performs Count and check goods against the PO, Handle receiving exception (assumed), Post goods receipt and Put away stock. Located at Main distribution center.
  - Details: headcount: 4
  - Source: Receiving walkthrough
- **Supplier** (organization). Performs Supplier confirms dates.
  - Details: boundary: external
  - Source: Buyer walkthrough

## Systems

- **EDI gateway** (integration). Sends POs (850) and receives order confirmations (855) and ship notices (856). Performs Receive ship notice. Feeds ERP (confirmations and ship notices). Used by Send PO to supplier.
  - Source: IT inventory
- **Email** (channel). Used by Resolve mismatch with buyer and supplier, Handle receiving exception (assumed) and Chase supplier for a ship date.
  - Source: Buyer walkthrough
- **ERP** (app). Performs Pay invoice and Send PO to supplier. Feeds Warehouse management system (open POs; mode: batch, frequency: hourly). Stores Advance ship notice (inbound shipment table), Supplier invoice (AP invoices), Purchase order (purchase order header and lines) and SKU (item master). Fed by EDI gateway (confirmations and ship notices) and Warehouse management system (goods receipts; mode: batch, frequency: nightly).
  - Details: access: api, deployment: saas
  - Source: IT inventory

    Holds suppliers, purchase orders, receipts and invoices. Finance owns its configuration.
- **Planning spreadsheet** (spreadsheet). Stores SKU (reorder points tab). Used by Review stock against reorder points.
  - Details: access: file
  - Pain point: Nobody trusts the reorder points; they were set two years ago
  - Source: Buyer walkthrough
- **Warehouse management system** (app). Feeds ERP (goods receipts; mode: batch, frequency: nightly). Stores Goods receipt (receipts). Used by Post goods receipt. Fed by ERP (open POs; mode: batch, frequency: hourly).
  - Details: access: db, deployment: on_prem
  - Pain point: Receipts reach the ERP overnight, so buyers see yesterday's stock
  - Source: Receiving walkthrough

## Equipment

- **Handheld scanner** (not described yet). Mentioned as unused; nobody knew how many work. Used by Count and check goods against the PO.
  - Source: Receiving walkthrough

## Places

- **Main distribution center**. Here: Receive goods and Receiving clerk.

## Rules

- **When to expedite a late PO** (assumed). Applies to Chase supplier for a ship date and Purchase order. Source: Buyer walkthrough.
  A buyer asks the supplier to expedite when a PO's promised date is more than 3 days late and stock of any of its SKUs will run out before it arrives. This is practice, not written policy.
- **PO approval limits**. "Purchase orders over $25,000 need the procurement lead's approval." Applies to Approve PO and Purchase order. Source: Procurement policy.
  Buyers approve their own POs up to $25,000. Above that, the procurement lead approves. Splitting a PO to stay under the limit is not allowed.
- **Three-way match tolerance**. "An invoice is paid when it matches the PO and the goods receipt within 2% or $50, whichever is less." Applies to Match invoice to PO and receipt and Supplier invoice. Source: Finance policy.

## Assumptions

- Out of scope: customer orders, returns and outbound shipping.
- About 120 purchase orders a week go to 40 suppliers. Source: Ops review.
- Planned: the WMS upgrade in March adds handheld receiving. About Warehouse management system. Source: Ops review.

## Open questions

- Who decides whether a short shipment is accepted or refused? About Handle receiving exception.
- Does every supplier send ASNs through EDI, or do some email them? About Advance ship notice and EDI gateway.

## Not confirmed yet

- Assumed: Handle receiving exception and When to expedite a late PO.
- Not described yet: Handheld scanner.
- 4 of 68 links are not confirmed.

## Future: exception-agent

An AI agent watches open POs and ship notices, flags late ones, and drafts the supplier chase for the buyer to approve.

- Added: Flag late PO and draft the chase, Approve and send the chase and Exception agent.
- Replaced: Chase supplier for a ship date by Flag late PO and draft the chase.
- Assumptions: adds "The agent only drafts emails; a buyer approves every one before it is sent" and adds "Out of scope: the agent changing promised dates on its own".
- Changed When to expedite a late PO: applies to adds "flag-late-po" and drops "chase-supplier"; text changed.
- Links added:
  - Supplier confirms dates is followed by Flag late PO and draft the chase
  - Exception agent performs Flag late PO and draft the chase
  - Flag late PO and draft the chase reads Purchase order
  - Flag late PO and draft the chase reads Advance ship notice
  - Flag late PO and draft the chase is followed by Approve and send the chase
  - Buyer performs Approve and send the chase
  - Approve and send the chase uses Email
  - Approve and send the chase writes Purchase order
  - Exception agent reads Purchase order
  - Exception agent reads Advance ship notice
  - Exception agent reads SKU
- Links removed:
  - Supplier confirms dates is followed by Chase supplier for a ship date
  - Buyer performs Chase supplier for a ship date
  - Chase supplier for a ship date uses Email
  - Chase supplier for a ship date writes Purchase order
