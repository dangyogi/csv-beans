# CLAUDE.md

`csv_beans` is the treasurer's app (`beans`, `beans-rows`, `beans-tables`).  It uses the sibling libraries
`csv-app` (CSV database) and `tui-app` (curses UI); see `../CLAUDE.md` for the workspace layout, venv and tests.

## Action-menu step numbering

The action menu is defined in `csv_beans/actions.py`: step id = task × 100 + n, number = `<task>.<letter>`; a
`<task>.<letter>.1` number is a `Note` (a comment line in the menu, never runs).  The database
(`csv_beans/beans.csv`) has a `Steps` table with one row per action, keyed by id, holding its number, name,
state and last_run -- the menu reads names/numbers from there (a missing id is a `KeyError`).

| Task | Name | Steps (id: name; `Note`s in italics) |
|---|---|---|
| 1 | Before Member Meeting (if new transactions) | 101 Record Petty Cash as "petty cash", *102 other in*, *103 other out*, 104 Update Reconcile, 105 Run Cash Balance, 106 Count Cash, 107 Run Treasurer Report, 108 Print Treasurer Report, 109 Review Treasurer Report, 110 Discard previous Treasurer Report |
| 2 | Create New Month Folder | 201 Create New Month, 202 Write start/end dates, 203 Move Bylaws, 204 Make 4 copies of Treasurer Report, *205*, 206 File old month folder, 207 Place new Petty Cash Record, 208 Print new Treasurer checklist (commits task), *209* |
| 3 | Day After Member Meeting | 301 Record meeting dinner reimb, 302 place dinner reimb receipt |
| 4 | Week Before Breakfast | 401 Set aside door ticket sales, *402*, 403 Set aside 50/50 ticket sales, *404*, 405 Place calculator, 406 Get receipts, 407 Compare receipts with P.O.s, *408*, 409 Issue reimbs, 410 Staple reimb receipt, 411 Record reimbs, *412*, 413 place stapled reimbs |
| 5 | Day After Breakfast | 501 Remove calculator, 502 Record tickets claimed, 503 Count revenue cash, 504 Record breakfast revenue, *505*, 506 Place slips, 507 Update Reconcile, 508 Run cash balance, 509 Count Cash, 510 Run cash swap, 511 Exchange cash, 512 Count cash, 513 Run Treasurer Report, 514 Print Treasurer Report, 515 Review Treasurer Report |
| 6 | View/Edit Tables | 601–607: Months, Globals, Accounts, Starts, Pending, Reconcile, Steps |
| 7 | Print Forms | 701 Petty Cash Record, 702 Door Ticket Sales, 703 50/50 Ticket Sales, 704 Donations, 705 Receipts |
| 8 | Other | 801 Save database, 802 git commit/push, 803 Exit, 804 Abort |

Tasks 1–4 are the left menu column; task 5 has `column_break=True`, so 5–8 are the right column.

### Renumbering steps

Change these together:
- `actions.py`: the `Task(...)`/`Step(...)`/`Note(...)` ids, and any prereq ids that point at moved steps.
- The `Steps` table in `beans.csv`: renumber the rows' id and number, keeping state and last_run.

## Deliberate choices (don't "fix")

- `last_month_update` (in `actions.py`) and the `Months` table class (in `tables.py`) are duplicated in
  `csv-inv-order` on purpose (Bruce's decision, 2026-11-29); the other shared step helpers live in
  `csv_app.action`.
