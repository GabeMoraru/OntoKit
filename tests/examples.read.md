# examples

Files:

- order-fulfillment/current.onto.yaml: Order fulfillment (current)
- order-fulfillment/future.onto.yaml: Order fulfillment (future)
- support-triage/current.onto.yaml: Support ticket triage (current)
- support-triage/future.onto.yaml: Support ticket triage (future)

## Across areas

### Current

- **Customer** (actor) is in Order fulfillment and Support ticket triage.
- **Email** (system) is in Order fulfillment and Support ticket triage.

### Future

- **Customer** (actor) is in Order fulfillment and Support ticket triage.
- **Email** (system) is in Order fulfillment and Support ticket triage.

## Order fulfillment (current)

How an online order gets from checkout to the customer's door today.

21 elements and 26 links. 17 confirmed, 3 assumed, 1 unknown.

### Goals

- **Ship orders faster.** Measured by hours from checkout to dispatch: from 30 to 8.
- **Stop selling items that are out of stock.** Measured by backorders per month: from 45 to 5.

### Fulfill order

1. **Order placed** (trigger). Done by Customer. Produces Order. Next is Copy orders into stock sheet.
2. **Copy orders into stock sheet** (task). Done by Operations team (raci: responsible). Reads Orders (method: manual, mode: manual). Writes Stock spreadsheet (method: manual, mode: manual). Next is Check stock.
    - Details: automation: manual, rule based: full, frequency: twice daily, handling time: 90m
    - Pain point: Copy errors cause wrong stock counts
    - Pain point: Orders wait up to half a day
    - Source: Interview with operations lead
3. **Check stock** (decision). Done by Operations team (raci: responsible). Reads Stock spreadsheet. If in stock, next is Pick order. If out of stock, next is Email customer about delay.
    - Details: automation: manual, human role: decide
4. **Pick order** (task). Done by Warehouse team (raci: responsible). Takes in Order. Next is Pack and ship.
    - Details: automation: manual, volume: 400/day, error rate: 3%
    - Pain point: Printed pick lists go out of date within the hour
5. **Pack and ship** (task). Done by Warehouse team (raci: responsible). Uses Carrier portal and Label printer. Produces Parcel. Next is Order shipped.
    - Details: automation: manual, handling time: 6m
6. **Order shipped** (outcome). The flow ends here.
7. **Email customer about delay** (task). Done by Operations team (raci: responsible). Uses Email. The flow ends here.
    - Details: automation: manual

### Other steps

1. **Handle returns** (process, not described yet).

### People and teams

- **Customer** (role). Performs Order placed.
  - Details: boundary: external
- **Operations team** (team). Performs Copy orders into stock sheet (raci: responsible), Check stock (raci: responsible) and Email customer about delay (raci: responsible). Owns Stock spreadsheet and Orders.
  - Details: headcount: 2
- **Warehouse team** (team). Performs Pick order (raci: responsible) and Pack and ship (raci: responsible). Located at Warehouse.
  - Details: headcount: 6

### Systems

- **Online shop** (app). Writes Orders.
  - Details: deployment: saas, access: api, auth: api_key, sandbox: true
- **Email** (channel). Used by Email customer about delay.
- **Carrier portal** (app). Used by Pack and ship.
  - Details: boundary: external, access: ui_only
  - Pain point: Labels are created by retyping each address

### Data

- **Orders**. Written by Online shop. Read by Copy orders into stock sheet (method: manual, mode: manual). Owned by Operations team.
  - Details: sensitivity: confidential, pii: true, quality: good
- **Stock spreadsheet**. Written by Copy orders into stock sheet (method: manual, mode: manual). Read by Check stock. Owned by Operations team.
  - Details: quality: poor, structured: semi, refresh: manual
  - Pain point: Several people edit it at once

### Items

- **Order**. Produced by Order placed. Taken in by Pick order.
  - Details: states: placed, picked, shipped, backordered
- **Parcel**. Produced by Pack and ship.

### Equipment

- **Label printer**. Located at Warehouse. Used by Pack and ship.

### Places

- **Warehouse**. Here: Warehouse team and Label printer.

### Rules

- Orders placed before 2pm ship the same day. About Pack and ship.
- Customer addresses are personal data and stay in approved systems. About Orders and Stock spreadsheet.

### Assumptions

- Order volume stays around 400 a day.

### Open questions

- Does the carrier offer an API on our current plan? About Carrier portal.
- How are returns handled today? About Handle returns.

### Not confirmed yet

- Assumed: Email, Parcel and Label printer.
- Not described yet: Handle returns.
- 4 of 26 links are not confirmed.

## Order fulfillment (future)

Orders sync to a warehouse system automatically, and labels are created through the carrier's API.

22 elements and 29 links. 10 confirmed, 11 assumed, 1 unknown.

### Goals

- **Ship orders faster.** Measured by hours from checkout to dispatch: from 30 to 8.
- **Stop selling items that are out of stock.** Measured by backorders per month: from 45 to 5.

### Fulfill order

1. **Order placed** (trigger). Done by Customer. Produces Order. Next is Check stock.
2. **Check stock** (decision). Done by Warehouse management system. Reads Stock levels. If in stock, next is Pick order. If out of stock, next is Email customer about delay.
    - Details: automation: automated, human role: none
3. **Pick order** (task). Done by Warehouse team (raci: responsible). Uses Handheld scanner. Takes in Order. Next is Pack and ship.
    - Details: automation: partial, volume: 400/day
    - Opportunity: Handheld scanners show live pick lists
4. **Pack and ship** (task). Done by Warehouse team (raci: responsible). Uses Carrier API (method: api) and Label printer. Produces Parcel. Next is Order shipped.
    - Details: automation: partial, handling time: 3m
5. **Order shipped** (outcome). The flow ends here.
6. **Email customer about delay** (task). Done by Warehouse management system and Operations team (raci: accountable). Uses Email. The flow ends here.
    - Details: automation: automated, human role: review

### Other steps

1. **Handle returns** (process, not described yet).

### People and teams

- **Customer** (role). Performs Order placed.
  - Details: boundary: external
- **Operations team** (team). Performs Email customer about delay (raci: accountable). Owns Warehouse management system and Orders.
  - Details: headcount: 2
- **Warehouse team** (team). Performs Pick order (raci: responsible) and Pack and ship (raci: responsible). Located at Warehouse.
  - Details: headcount: 6

### Systems

- **Online shop** (app). Writes Orders. Feeds Warehouse management system (new orders; method: api, mode: realtime). Fed by Warehouse management system (stock levels; method: api, mode: realtime).
  - Details: deployment: saas, access: api, auth: api_key, sandbox: true
- **Email** (channel). Used by Email customer about delay.
- **Warehouse management system** (app). Performs Check stock and Email customer about delay. Feeds Online shop (stock levels; method: api, mode: realtime). Writes Stock levels. Fed by Online shop (new orders; method: api, mode: realtime). Owned by Operations team.
  - Details: deployment: saas, access: api
- **Carrier API** (integration). Replaces Carrier portal. Used by Pack and ship (method: api).
  - Details: boundary: external, access: api

### Data

- **Orders**. Written by Online shop. Owned by Operations team.
  - Details: sensitivity: confidential, pii: true, quality: good
- **Stock levels**. Replaces Stock spreadsheet. Written by Warehouse management system and Handheld scanner (picked quantities). Read by Check stock.
  - Details: quality: good, structured: structured, refresh: realtime

### Items

- **Order**. Produced by Order placed. Taken in by Pick order.
  - Details: states: placed, picked, shipped, backordered
- **Parcel**. Produced by Pack and ship.

### Equipment

- **Label printer**. Located at Warehouse. Used by Pack and ship.
- **Handheld scanner**. Writes Stock levels (picked quantities). Located at Warehouse. Used by Pick order.
  - Details: capacity: 6 units

### Places

- **Warehouse**. Here: Warehouse team, Label printer and Handheld scanner.

### Rules

- Orders placed before 2pm ship the same day. About Pack and ship.
- Customer addresses are personal data and stay in approved systems. About Orders and Stock levels.

### Assumptions

- Order volume stays around 400 a day.
- The carrier API is included in our plan. About Carrier API.

### Open questions

- Which warehouse system fits a team of six? About Warehouse management system.
- How are returns handled today? About Handle returns.

### Not confirmed yet

- Assumed: Check stock, Pick order, Pack and ship, Email customer about delay, Email, Warehouse management system, Carrier API, Stock levels, Parcel, Label printer and Handheld scanner.
- Not described yet: Handle returns.
- 17 of 29 links are not confirmed.

### What changes from current.onto.yaml

- Added: Warehouse management system, Carrier API, Stock levels and Handheld scanner.
- Replaced: Carrier portal by Carrier API and Stock spreadsheet by Stock levels.
- Removed: Copy orders into stock sheet.
- Rules: what they apply to changed.
- Assumptions: adds "The carrier API is included in our plan".
- Open questions: adds "Which warehouse system fits a team of six?" and drops "Does the carrier offer an API on our current plan?".
- Changed Check stock: automation manual to automated; human role decide to none.
- Changed Pick order: opportunities adds "Handheld scanners show live pick lists"; pain points drops "Printed pick lists go out of date within the hour"; automation manual to partial; error rate 3% removed.
- Changed Pack and ship: automation manual to partial; handling time 6m to 3m.
- Changed Email customer about delay: automation manual to automated; human role set to review.
- Changed link Operations team performs Email customer about delay: raci responsible to accountable.
- Links added:
  - Order placed is followed by Check stock
  - Warehouse management system performs Check stock
  - Warehouse management system performs Email customer about delay
  - Online shop feeds Warehouse management system (new orders)
  - Warehouse management system feeds Online shop (stock levels)
  - Warehouse management system writes Stock levels
  - Handheld scanner writes Stock levels (picked quantities)
  - Check stock reads Stock levels
  - Pick order uses Handheld scanner
  - Pack and ship uses Carrier API
  - Operations team owns Warehouse management system
  - Handheld scanner located at Warehouse
- Links removed:
  - Order placed is followed by Copy orders into stock sheet
  - Copy orders into stock sheet is followed by Check stock
  - Operations team performs Copy orders into stock sheet
  - Operations team performs Check stock
  - Copy orders into stock sheet reads Orders
  - Copy orders into stock sheet writes Stock spreadsheet
  - Check stock reads Stock spreadsheet
  - Pack and ship uses Carrier portal
  - Operations team owns Stock spreadsheet

## Support ticket triage (current)

How customer questions get from the inbox to an answer today.

14 elements and 18 links. 13 confirmed, 1 assumed.

### Goals

- **Answer customers faster.** Measured by hours to first response: from 18 to 2.

### Handle support request

1. **Ticket received** (trigger). Done by Customer. Produces Ticket. Next is Triage ticket.
2. **Triage ticket** (decision). Done by Support agent (raci: responsible) and Support lead (raci: accountable). Takes in Ticket. If question or how-to, next is Answer ticket. If bug, next is Escalate to engineering.
    - Details: automation: manual, human role: decide, rule based: partial, input structure: unstructured, volume: 150/day, wait time: 12h
    - Pain point: Tickets sit unread overnight
    - Pain point: Categories are applied inconsistently
    - Source: Interview with support lead
3. **Answer ticket** (task). Done by Support agent (raci: responsible). Reads Knowledge base articles. Uses Help desk. Next is Ticket solved.
    - Details: automation: manual, handling time: 15m
4. **Escalate to engineering** (task). Done by Support agent (raci: responsible). Uses Issue tracker (method: manual). Next is Ticket solved.
    - Details: automation: manual
5. **Ticket solved** (outcome). The flow ends here.

### People and teams

- **Customer** (role). Performs Ticket received.
  - Details: boundary: external
- **Support agent** (role). Performs Triage ticket (raci: responsible), Answer ticket (raci: responsible) and Escalate to engineering (raci: responsible).
  - Details: headcount: 5
- **Support lead** (person). Performs Triage ticket (raci: accountable). Owns Help desk and Knowledge base articles.

### Systems

- **Email** (channel). Feeds Help desk (method: email, mode: realtime).
- **Help desk** (app). Fed by Email (method: email, mode: realtime). Used by Answer ticket. Owned by Support lead.
  - Details: deployment: saas, access: api, auth: oauth
- **Issue tracker** (app). Used by Escalate to engineering (method: manual).
  - Details: deployment: saas, access: api

### Data

- **Knowledge base articles**. Read by Answer ticket. Owned by Support lead.
  - Details: quality: mixed, structured: semi
  - Pain point: Many articles are out of date

### Items

- **Ticket**. Produced by Ticket received. Taken in by Triage ticket.
  - Details: states: new, open, pending, solved

### Rules

- Billing and refund tickets are always handled by a person. About Triage ticket and Answer ticket.

### Open questions

- What share of tickets can be answered from the knowledge base? About Knowledge base articles.

### Not confirmed yet

- Assumed: Issue tracker.
- 1 of 18 links are not confirmed.

## Support ticket triage (future)

An AI agent triages every ticket as it arrives and drafts answers that a support agent reviews.

15 elements and 22 links. 9 confirmed, 6 assumed.

### Goals

- **Answer customers faster.** Measured by hours to first response: from 18 to 2.

### Handle support request

1. **Ticket received** (trigger). Done by Customer. Produces Ticket. Next is Triage ticket.
2. **Triage ticket** (decision). Done by Triage agent and Support lead (raci: accountable). Takes in Ticket. If question or how-to, next is Answer ticket. If bug, next is Escalate to engineering.
    - Details: automation: automated, human role: none, wait time: 1m
3. **Answer ticket** (task). Done by Triage agent (drafts reply) and Support agent (raci: accountable). Next is Ticket solved.
    - Details: automation: partial, human role: approve, handling time: 4m
4. **Escalate to engineering** (task). Done by Triage agent (drafts issue) and Support agent (raci: accountable). Uses Issue tracker (method: api). Next is Ticket solved.
    - Details: automation: partial, human role: review
5. **Ticket solved** (outcome). The flow ends here.

### People and teams

- **Customer** (role). Performs Ticket received.
  - Details: boundary: external
- **Support agent** (role). Performs Answer ticket (raci: accountable) and Escalate to engineering (raci: accountable).
  - Details: headcount: 5
- **Support lead** (person). Performs Triage ticket (raci: accountable). Owns Help desk, Knowledge base articles and Triage agent.

### Systems

- **Email** (channel). Feeds Help desk (method: email, mode: realtime).
- **Help desk** (app). Feeds Triage agent (new tickets; method: api, mode: realtime). Fed by Email (method: email, mode: realtime). Used by Triage agent (method: api). Owned by Support lead.
  - Details: deployment: saas, access: api, auth: oauth
- **Issue tracker** (app). Used by Escalate to engineering (method: api).
  - Details: deployment: saas, access: api
- **Triage agent** (ai-agent). Reads each new ticket, sets category and priority, and drafts a reply from the knowledge base. Performs Triage ticket, Answer ticket (drafts reply) and Escalate to engineering (drafts issue). Reads Knowledge base articles. Uses Help desk (method: api). Fed by Help desk (new tickets; method: api, mode: realtime). Owned by Support lead.

### Data

- **Knowledge base articles**. Read by Triage agent. Owned by Support lead.
  - Details: quality: good, structured: semi
  - Opportunity: Agent flags articles that keep failing to answer tickets

### Items

- **Ticket**. Produced by Ticket received. Taken in by Triage ticket.
  - Details: states: new, triaged, open, pending, solved

### Rules

- Billing and refund tickets are always handled by a person. About Triage ticket and Answer ticket.

### Assumptions

- The help desk API allows tagging and drafting replies. About Help desk.

### Open questions

- What share of tickets can be answered from the knowledge base? About Knowledge base articles.

### Not confirmed yet

- Assumed: Triage ticket, Answer ticket, Escalate to engineering, Issue tracker, Triage agent and Knowledge base articles.
- 10 of 22 links are not confirmed.

### What changes from current.onto.yaml

- Added: Triage agent.
- Assumptions: adds "The help desk API allows tagging and drafting replies".
- Changed Triage ticket: pain points drops "Tickets sit unread overnight" and drops "Categories are applied inconsistently"; automation manual to automated; human role decide to none; rule based partial removed; input structure unstructured removed; volume 150/day removed; wait time 12h to 1m; source Interview with support lead removed.
- Changed Answer ticket: automation manual to partial; handling time 15m to 4m; human role set to approve.
- Changed Escalate to engineering: automation manual to partial; human role set to review.
- Changed Knowledge base articles: opportunities adds "Agent flags articles that keep failing to answer tickets"; pain points drops "Many articles are out of date"; quality mixed to good.
- Changed Ticket: states adds "triaged".
- Changed link Support agent performs Answer ticket: raci responsible to accountable.
- Changed link Support agent performs Escalate to engineering: raci responsible to accountable.
- Changed link Escalate to engineering uses Issue tracker: method manual to api.
- Links added:
  - Triage agent performs Triage ticket
  - Triage agent performs Answer ticket (drafts reply)
  - Triage agent performs Escalate to engineering (drafts issue)
  - Help desk feeds Triage agent (new tickets)
  - Triage agent reads Knowledge base articles
  - Triage agent uses Help desk
  - Support lead owns Triage agent
- Links removed:
  - Support agent performs Triage ticket
  - Answer ticket reads Knowledge base articles
  - Answer ticket uses Help desk
