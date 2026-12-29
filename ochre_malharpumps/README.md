![Ochre](static/src/img/ochre-logo.png)

# Malhar Pumps: Manufacturing, Projects and Purchase (Odoo 20)

Module `ochre_malharpumps`, version 20.0.3.0.0, licence OPL-1, author Ochre Tech and Marketing Pvt Ltd (ochre.digital).

## 0. What is new in 20.0.3.0.0

Menu: Manufacturing, Plan and Predict.

| Feature | Where | How it works |
|---|---|---|
| Orders that will be late, and why | Predictions; expected dispatch on the works order and project | Usual days per stage, open parts with each vendor's usual delay, machine hours left |
| Shortages before they stop the line | Predictions | Need date of each part against stock and expected arrival; names a quicker vendor when there is one |
| Margin lost while the job runs | Predictions; Cost sheet on the project | Quoted against expected cost for material, machining, job work and testing, per pump. Warns the Production Head once at 1.5 points |
| Scrap risk by machine, shift and heat | Predictions; flag on the planner card | Past rejection, pulled towards the usual rate when few pieces were checked |
| Spares and stock forecast | Predictions | Hold level from 12 months of issues and pumps in service. Dead after 180 days without issue, with rupees locked |
| Castings and job work | Castings at Job Work, Casting Heats, Machining Inspection | Challans with due date and GST return limit; rejection by foundry, job worker and heat |
| Drag and drop planning | Shop Planner | By machine, by operator, and maintenance. Flags clashes with maintenance and earlier operations |
| Next operation starts on part quantity | Standard Odoo: Continuous Production on the bill of materials | Switched on for CF-25, CF-50, PP-40, GP-25, BDP-1 and WM-15 |
| Ask the Factory | Ask the Factory | English or Hinglish. Matches topics and names; it is not a language model. Commands (create RFQ, move stage, follow up) run only after a click |
| AI assistants (MCP) | `/malhar/mcp`, Bearer Odoo API key | Reads answers and forecasts with the user's own rights. Creating and updating is off until Stage Settings, `mcp_write` = 1 |
| Pump monitoring, phase two | Service, Pump Monitoring | A kit posts JSON to `/malhar/monitor/<kit key>`. Over the limit it opens one service ticket. Demo readings are simulated |

Settings: Configuration, Malhar Pumps, Stage Settings. All rates, part lives, rejection history and readings in the demo are samples.

## 0.1 What changed in 20.0.2.0.0

No separate app any more. Everything sits inside the standard Manufacturing, Project, Purchase and Sales apps.

| Asked on the call of 15 December 2026 | Where it is |
|---|---|
| Order stages: Order Accepted, Drawings, Material Planning, Production, Performance Testing, QC, Dispatched | Strip on top of the manufacturing order, project and sales order. Manufacturing, Order Stages |
| Sales order opens the manufacturing order and the project | Confirm a pump quotation: works order, project with one task per stage, manufacturing orders and job cards open together |
| Purchase project by project | Purchase, Orders, Project-wise Purchases and Project-wise Materials. Project is on the purchase order header and list |
| All costs of a customised project in one place | Cost sheet tab on the project; Manufacturing, Reporting, Project Cost Sheet |
| Automated job cards | Work orders made from the bill of materials; Print job card on the manufacturing order |
| Time taken on every machine | Manufacturing, Reporting, Machine Time: planned, actual, over planned and cost |
| Production drawings | Drawings tab on the manufacturing order. Released by the Engineering Head; the revision prints on the job card |
| Some items are ready stock | Trading items make a delivery only, no works order (butterfly valve order, Jamnagar Salt) |

Rules added: a machine cannot start before the order reaches Production; the project stage follows the works order and cannot be dragged; a purchase order raised from the project lands on the works order; four final QC checks before dispatch.

Upgrading from 20.0.1.0.0 keeps existing records: each works order gets its project, and orders not yet in production get manufacturing orders and job cards. For the full demo (machine time, drawings, QC checks), press Reload in Configuration, Malhar Pumps, Demo Data.

Machine rates, operation times and the two drawings are samples to replace with Malhar's own.

## 1. What it is

A one-shot Odoo 20 demo built for GEN Creative Engineers Limited (Malhar Pumps, malharpumps.co.in), Vatva GIDC, Ahmedabad: manufacturer, exporter and wholesaler of SS centrifugal, chemical, flameproof, fire fighting, jockey, mud, gear, barrel drum and multistage pumps, electromagnetic flowmeters and water meters, serving chemical, pharma, dairy, distillery, effluent, fire protection and engineering customers.

One record, the Works Order, carries every pump order from enquiry to service: duty point and pump selection on the enquiry, techno-commercial offer with a margin floor, advance, datasheet and GA drawing approval, long-lead castings, motors, seals and engines, manufacturing orders, performance and hydro test on every unit, third-party inspection for fire pumps, dispatch only against payment with LR and e-way bill, installation and commissioning, installed pump register with warranty, service tickets with SLA, and AMC with preventive visits and renewals.

Reusable for any pump, valve, flowmeter or rotating equipment maker in India. Client names, users and data live only in the demo loader and the install hook.

It depends only on Community apps (CRM, Sales, Purchase, Inventory, Manufacturing, Project, Invoicing, Employees, Indian accounting), so the same zip installs on Community and Enterprise.

Public sources were thin (no volumes, plant details or customer names), so volumes, customers and vendors are assumptions to replace after the first conversation.

## 2. The two questions the demo answers

1. Where is every pump order, and what is stopping it?
2. Where is our money stuck?

Every screen in the run sheet serves one of these.

## 3. Pain points mapped

| Pain in a pump manufacturing business | Where it lives |
|---|---|
| Wrong pump quoted, motor undersized | Duty point on the enquiry (flow, head, SG, viscosity, temperature, MOC); Select pump picks the best-efficiency model that covers the point; hydraulic and shaft power and the next standard motor worked out |
| Quotes go out below cost to win the order | Margin on cost on every quotation; below the floor (18%) it cannot be confirmed without a Director; revisions counted |
| Production starts before the advance | Gate out of Order Accepted: advance received. Director can override with a written reason |
| Drawings sit with the customer for weeks | Datasheet, GA drawing, curve, P&ID, QAP per order with revision and days with customer; late after 10 days; only the Engineering Head records an approval, never the person who sent it |
| Castings, seals, motors and diesel engines ordered late | Materials built from the bill of materials, long-lead flag, one-click RFQs per vendor, late days; gate before Production (not ordered has no override) |
| Pumps leave without a proper test | Performance test per serial: flow, head, input power, efficiency against catalogue, hydro pressure and hold time; fire pumps also at 150% flow and shut-off (NFPA 20). Failed unit blocks release, no override, retest history kept |
| Fire pumps dispatched before the TAC inspector visits | Third-party inspection gate, no override |
| Ready stock goes out unpaid | Gate out of QC: balance before dispatch, LR number, e-way bill or shipping bill. Payment can be overridden by a Director; documents cannot |
| Purchase approvals by phone | PO above 2 L needs the Purchase Head, above 10 L a Director; the person who raised it cannot approve it |
| Site not ready, service engineer visits wasted | Commissioning gate on site readiness; wasted visits and their cost logged; 10% held until commissioning |
| Warranty claims and AMC renewals missed | Installed pump register made at dispatch, warranty 18 months from dispatch or 12 from commissioning, whichever is earlier; AMC with visits; daily job opens preventive tickets and renewal opportunities |
| Owner has no single view | Works Cockpit |

Process line: Enquiry and pump selection, Quotation, Order Accepted, Drawings, Material Planning, Production, Performance Testing, QC, Dispatched, Installation, Closed, then Service and AMC.

## 4. Access levels and users

| Level | Who | What |
|---|---|---|
| L1 | `ochre` (Ochre Admin) | Odoo Settings and user management. Never given to the customer. |
| L2 | Director | Every department, margin and purchase approvals, gate overrides (not on tests, inspection or documents), Give Access, Settings, Demo Data. No Odoo admin rights. |
| L3 | Department heads | Their department in full and approvals in it |
| L4 | Executives | Their work; sales executives see only their own enquiries and orders, service engineers only their own tickets (enforced on the server) |
| Support | View only | Reads every works order record, changes nothing. For IT, auditors, Ochre support. |

Password for every user: `1234`.

| Login | Name | Role | Level |
|---|---|---|---|
| ochre | Ochre Admin | Odoo administrator | L1 |
| gaurang | Gaurang Shah | Director (Managing Director) | L2 |
| anu | Anu Patel | Director | L2 |
| hitesh | Hitesh Desai | Sales Head | L3 |
| kunal | Kunal Mehta | Sales Executive (own) | L4 |
| riya | Riya Parikh | Sales Executive (own) | L4 |
| nirav | Nirav Joshi | Export Executive (own) | L4 |
| bhavin | Bhavin Trivedi | Engineering Head | L3 |
| jigar | Jigar Panchal | Design Engineer | L4 |
| mehul | Mehul Thakkar | Purchase Head | L3 |
| dharmesh | Dharmesh Rathod | Stores and Dispatch Executive | L4 |
| ramesh | Ramesh Prajapati | Production Head | L3 |
| vipul | Vipul Chauhan | Production Supervisor | L4 |
| ketan | Ketan Vyas | Quality Head | L3 |
| hardik | Hardik Solanki | QC Inspector | L4 |
| paresh | Paresh Modi | Accounts Head | L3 |
| hetal | Hetal Shah | Accounts Executive | L4 |
| chirag | Chirag Patel | Service Head | L3 |
| mitesh | Mitesh Barot | Service Engineer (own tickets) | L4 |
| sagar | Sagar Dave | Service Engineer (own tickets) | L4 |
| falguni | Falguni Bhatt | HR and Admin (no works role) | |
| tejas | Tejas Pandya | Support, view only | |

Licensed users in the demo: 21 internal users for the customer, plus the Ochre admin. Machinist, fitter, welder, test bed operator, painter and service technician (6 people) are employees only, with no login. Director names are taken from the public website; every email is on example.com.

Give Access (Configuration, Give access, Director only): pick an existing or new user, one role from the list, read what it covers, and block or allow access. Directors and the Ochre admin cannot be changed here. Users and roles lists every user with a Change access button.

## 5. Install

1. Create the database with country India, or set the company country to India before Accounting installs, so the Indian chart and GST taxes load.
2. Odoo.sh: put the `ochre_malharpumps` folder (unzipped) at the root of the branch and push. Development builds run Odoo's tests: the module detects the test run and stays standard (`admin` / `admin`, company unchanged, no demo). Log in and use Manufacturing, Configuration, Malhar Pumps, Demo Data, Load. For the client demo, use a staging branch or a fresh database without Odoo demo data, with country India.
3. Self-hosted: copy `ochre_malharpumps` into the addons path, restart, then `odoo-bin -c odoo.conf -d <db> -i ochre_malharpumps --stop-after-init`.
4. Odoo Online cannot install a module with Python code. Use Odoo.sh or a self-hosted server.

On a normal install the module renames `admin` to `ochre` with password `1234`, sets English (India) on the users, sets purchase double validation at 2 L, puts 18% GST on pumps, meters and components, and loads the demo (about 45 seconds).

## 6. Dummy identity, no outgoing mail

Company name and town are the prospect's. Address line, email, phone and GSTIN are placeholders (GSTIN with a valid check digit, state code 24). Every user, customer and vendor email is on example.com, phones are `+91 00000` numbers. All users receive notifications inside Odoo only. Queued mail is deleted after install and after every load. Customers and vendors are invented but regionally real (Ahmedabad, Anand, Bharuch, Rajkot, Surat, Vapi, Sanand, Gandhinagar, Unjha, Pune, Kolhapur, Indore, Dubai).

## 7. Demo data

Manufacturing, Configuration, Malhar Pumps, Demo Data (Director and Ochre admin):

- Load: builds the scenario in about 35 seconds.
- Reload: removes and loads again, dated from today. Use it the evening before or the morning of the demo.
- Remove: deletes every record the demo created, in about 5 seconds: customers, vendors, supplier prices, enquiries, quotations, works orders and all their lines, purchase orders and receipts, manufacturing orders, deliveries, invoices and receipts, installed pumps, tickets, AMCs and overrides. Users, employees, company, products, bills of materials, pump models, checklists and settings stay. Stock goes back to zero.

The data holds 15 works orders worth 76.9 L (11 live worth 50.4 L), 105 tested units, 43 purchase orders, 15 manufacturing orders, 7 tax invoices, 21 customer receipts, 64 installed pumps, 6 service tickets, 2 AMCs and 8 open enquiries worth 58.3 L. Shell entry points: `env['mp.demo'].load_demo()` and `env['mp.demo'].remove_demo()`, then `env.cr.commit()`.

| Works order | Customer | Stage | Shows |
|---|---|---|---|
| WO/001 | Gandhinagar Pharma Park Association | Closed | Fire pump set commissioned two years ago, AMC running, preventive visit ticket opened by the daily job |
| WO/002 | Tapi Steel Re-rollers | Closed | Coolant pumps, warranty ends in about 25 days on 6 pumps, seal claim history |
| WO/003 | Sanand Auto Components | Closed | Multistage pumps, AMC renewal due in 39 days (opportunity raised), breakdown critical and past SLA |
| WO/004 | Malwa Water Services | Dispatched | Water meters dispatched on credit by Director override, unpaid |
| WO/005 | Al Noor Industrial Trading, Dubai | Closed | Export drum pumps, 50% advance, shipping bill, paid |
| WO/006 | Malwa Water Services | Dispatched | Flowmeters and meters dispatched on credit by override, invoice 22 days overdue |
| WO/007 | Vapi Textile Processors | Dispatched | Mud pumps with installation; site not ready, one wasted visit, 10% held |
| WO/008 | Shree Ambica Distilleries, Kolhapur | QC, 15 days late | Tested and ready 16 days, balance 2.78 L not paid, no LR or e-way bill |
| WO/009 | Riverfront Heights Developers | Performance Testing, 10 days late | All units passed, TAC inspector not yet witnessed, no override |
| WO/010 | Saurashtra Life Sciences | Performance Testing, 5 days late | CF-25 unit 07 failed: head 21.4 m, 7% short of 23 m |
| WO/011 | Sabarmati Dairy Foods | Production | MO open, 3 production checks open, promised in 5 days |
| WO/012 | Narmada Agro Chemicals | Material Planning | Rajkot SS castings 6 days late, SiC seals not ordered |
| WO/013 | Pune Paints and Pigments | Drawings | GA drawing with the customer 19 days |
| WO/014 | Unjha Spice Processors | Order Accepted | Advance in, ready to move |
| WO/015 | Kalupur Logistics Park | Order Accepted | Fire pump set 15.9 L, advance 5.6 L not received in 18 days |

Waiting for the presenter (each usable once; also on the Demo Data screen):

1. gaurang: Dahej Tank Terminals quotation at 16.2% margin, below the 18% floor. kunal cannot confirm it. gaurang approves, kunal confirms: a works order opens with units, materials, drawings, checklists and the payment plan.
2. hetal: Kalupur, record the advance; kunal moves it to Drawings. riya moves Unjha.
3. bhavin: Pune Paints GA drawing. jigar sent it, so he cannot record the approval. bhavin records it and moves the order on.
4. dharmesh: Narmada, Create RFQs raises the Seal Tech request in one click. The Director override is refused while seals are not ordered.
5. hardik: Saurashtra unit 07, Retest, enter a head of 23.4 m, Record test; ketan releases.
6. gaurang: Riverfront, try the Director override: refused. hardik records the inspection, ketan releases.
7. hetal: Shree Ambica, record the balance. dharmesh enters LR and e-way bill and dispatches: delivery validated, tax invoice raised, installed pumps created. Cash blocked moves on the cockpit.
8. mitesh: Sanand breakdown, write the resolution, Resolve, print the service report.
9. chirag: Tapi Steel installed pumps, Raise AMC offer.
10. gaurang: Give Access, make falguni Support, view only.

Written into the history:

- Rajkot Castings Foundry quotes the lowest SS casting rate (about 9% below Vatva Precision Foundry) and has delivered about 10 days after the promised date on every order. Every other vendor, Vatva included, delivered on the promised date.
- The failed CF-25 at Saurashtra used Rajkot impeller castings.
- Pune Paints takes about 19 days to approve drawings against a 10 day turnaround.
- Malwa Water Services was dispatched twice on credit by Director override and has paid neither balance.
- Both overrides sit on the cockpit under Gate overrides this year.

## 8. Works Cockpit

Manufacturing, Cockpit. Rows: Sales, Execution, Cash blocked, Service and control, then works orders by stage and live orders worst first with what is stopping each. Every tile opens the records behind it. Money shows only to Directors, Accounts and department heads. Amounts in lakh and crore. Works on a phone.

## 9. Settings worth knowing

Configuration, Malhar Pumps, Stage Settings (Director). Stored as system parameters `ochre_malharpumps.*`.

| Setting | Default |
|---|---|
| Margin floor on quotations | 18% |
| Advance with order, domestic / export | 30% / 50% |
| Held until commissioning | 10% |
| Customer turnaround on drawings | 10 days |
| Motor margin over shaft power | 1.15 |
| Test tolerance, flow / head (ISO 9906 grade 2B) | 8% / 5% |
| Efficiency allowed below catalogue | 5 points |
| Hydro test pressure / hold | 1.5 x shut-off / 10 minutes |
| Fire pump head at 150% flow, at least | 65% of rated |
| Fire pump shut-off head, at most | 140% of rated |
| Flowmeter / water meter accuracy | 0.5% / 2% |
| Warranty from dispatch / commissioning | 18 / 12 months |
| SLA critical / high / normal | 4 / 24 / 72 hours |
| Open preventive ticket before due | 15 days |
| Open AMC renewal before end | 60 days |
| PO needs Purchase Head / Director above | 2 L / 10 L |

Pump models with flow and head ranges, catalogue efficiency, motor, MOC, seal and lead time are under Products, Pump and Meter Models. Checklist templates are editable.

## 10. How the figures are worked out

- Hydraulic power (kW) = SG x 9.81 x Q (m3/h) x H (m) / 3600.
- Shaft power = hydraulic power / catalogue efficiency. Motor = next standard size at or above shaft power x 1.15.
- Pump selection: models whose range covers the duty point, best efficiency first; fire duty picks only fire pumps.
- Quotation margin = (price before GST minus cost) / price, cost from the product standard cost (bill of materials plus 15% for labour and overhead).
- Test efficiency = hydraulic power at the measured point / input power.
- Pass: measured flow and head not below rated by more than the tolerance; efficiency within 5 points of catalogue; hydro at 1.5 x shut-off pressure held 10 minutes without leak; fire pumps also at 150% flow and shut-off. Meters pass within their accuracy class.
- Payment plan: advance, balance before dispatch, and 10% after commissioning when installation is in scope; all on the value with GST.

Values to confirm with Malhar Pumps:

1. Margin floor, advance and credit terms by customer type and for export.
2. Test standard and grade they work to (ISO 9906 grade 1B, 2B or IS 9137) and their test bed points.
3. Hydro test pressure and hold time per pump family.
4. Which orders need TAC, UL or customer inspection.
5. Warranty terms and whether wear parts are excluded.
6. Cost build-up per model (castings, machining, labour, overhead) and real lead times.
7. Purchase approval limits.
8. How they serialise pumps today and what goes on the nameplate.

## 11. Demo run sheet (about 45 minutes)

Two browsers: one as `gaurang` (Director), one switching between the other logins.

1. (gaurang, 4 min) Works Cockpit. Read the two questions. Stuck at a gate, Past promised date, Cash blocked. Click the stage strip.
2. (kunal, gaurang, 7 min) Enquiries: Dahej, duty point, Select pump, shaft power and motor. Open the quotation: 16.2% margin, red banner, print the offer. kunal tries Confirm: refused. gaurang approves, kunal confirms: works order opens with units, materials, drawings and payment plan.
3. (hetal, kunal, 4 min) Kalupur: kunal cannot move it, advance missing. hetal records the advance, kunal moves it on.
4. (jigar, bhavin, 5 min) Pune Paints: drawings register, 19 days with customer. jigar cannot record the approval, bhavin can.
5. (dharmesh, gaurang, mehul, 5 min) Narmada: late Rajkot castings, seals not ordered; override refused; Create RFQs in one click. A 4 L PO: dharmesh cannot approve his own, mehul approves.
6. (hardik, ketan, gaurang, 7 min) Saurashtra test register, unit 07 failed, retest, release. Riverfront: override refused, inspection recorded, release. Print the test certificate.
7. (hetal, dharmesh, gaurang, 6 min) Shree Ambica: dispatch refused unpaid and without LR. hetal records the balance, dharmesh dispatches: invoice raised. Back on the cockpit: Ready, waiting for payment has moved. Malwa: overrides and overdue invoices.
8. (mitesh, chirag, 4 min) Sanand breakdown past SLA, resolve, service report. AMC renewal opportunity, Gandhinagar preventive ticket, Tapi warranty ending and AMC offer.
9. (gaurang, 3 min) Give Access: falguni to Support, preview. Close on the cockpit: every order and every rupee stuck, on one screen.

## 12. Tested

Version 20.0.3.0.0 on Odoo 20.0 Community, Python 3.13, PostgreSQL 16, Indian chart:

- Fresh install with demo; upgrade from 20.0.1.0.0 and 20.0.2.0.0; Remove and Reload.
- Stage gates, project link, purchase link, start of a machine before Production, finish of a manufacturing order, retest, QC and dispatch, each as the user who owns the step.
- Screens opened in a browser as nine roles; job card, offer and test certificate printed.
- Planner drag and drop, monitoring address and MCP address, including wrong keys and bad readings.

Not tested: Enterprise and the Odoo.sh build. Try it on a staging branch first.

## 13. Checklist before a client demo

1. Staging database on the edition the client will buy, with Indian accounting.
2. Install the module and check the log.
3. Upload the client's logo on the company.
4. Reload demo data the evening before or the morning of the demo.
5. Copy the database and rehearse on the copy.
6. Open the cockpit and print one report to check the header.
7. Two browsers, logged in as gaurang and the next user in the run sheet.

## 14. On Enterprise

The module feeds the Enterprise apps without depending on them: Quality for the test points and inspection, Shop Floor and Work Centers for machining and assembly, PLM for drawing revisions, Field Service and Planning for commissioning and AMC visits, Sign for drawings approval and warranty certificates, Barcode for receipts and dispatch, Helpdesk if the service desk grows, and Documents for datasheets and curves.

## 15. Not in this version

- Customer portal or tracking link for order status and test certificates.
- Pump curve plotting and impeller trim calculation.
- Serial numbers as stock lots (serials live on the works order and the installed pump register).
- Export documents beyond the shipping bill (packing list, certificate of origin, LC terms).
- Mobile app for service engineers with photo and location capture.
- Subcontract machining and job-work challans.

Made by Ochre Digital, ochre.digital.
