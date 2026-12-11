# zendesk-view-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/zendesk-view-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/zendesk-view-doctor/issues)

A zero-dependency Python CLI that audits a Zendesk
views CSV export for the view sprawl that quietly
breaks support queues: views returning zero tickets,
views not used in 6 months, duplicate and near-duplicate
views (same normalized condition set ignoring case and
order), views referencing a deleted group or field (via
optional reference files), views with impossible
conditions (two values of the same field under Meet ALL),
shared views visible to no group, personal views owned
by a departed agent, views returning more than a usable
queue size of tickets, and views with no sort field or
sorted by updated time instead of SLA, plus bad data
such as malformed rows, invalid dates and counts, and
duplicate view ids.

Zendesk says more than 80,000 companies use it, and
BuiltWith counts 284,793 live websites running Zendesk,
so the audience is large. Audit guides tell admins to
review views quarterly and delete views inactive for 6
plus months, and configuration audit checklists flag
unused views, overlapping views, views used by zero
agents, and views returning thousands of tickets.
Zendesk caps shared views at 100 and personal views at
10, so sprawl is a real constraint, and the views list
inside the paid Admin Center has no audit view, so the
documented method is a manual review of the list, and
config hygiene lives in paid tools such as Salto and
Configly, so no free offline CLI audits a views export
for dead, duplicate, impossible, and oversized views.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install zendesk-view-doctor
```

Or run it straight from the source checkout:

```bash
python3 zendesk_view_doctor.py examples/sample.csv --groups-file examples/groups.txt --fields-file examples/fields.txt --departed-agents examples/departed-agents.txt --as-of 2026-12-06
```

## Input format

A CSV export with a header row, one row per view.
Columns used: `view_id` (or `view`, `id`),
`view_title`, `view_type`, `active`, `owner`,
`groups`, `conditions`, `conditions_match`,
`columns`, `sort_field`, `ticket_count`,
`last_used_at`, `created_at`, and `updated_at`. Extra
columns are ignored, so a full views export works
as-is. A UTF-8 BOM header is handled. Only `view_id`
is required; the other columns are optional, and the
checks that need a missing column are skipped.

`view_title` also accepts `title` or `name`;
`view_type` also accepts `type` or `kind`; `active`
also accepts `is_active` or `enabled`; `owner` also
accepts `created_by` or `author`; `groups` also
accepts `group_access`, `visible_to_groups`, or
`group`; `conditions` also accepts `condition`;
`conditions_match` also accepts `match`, `qualifier`,
or `match_type`; `columns` also accepts `column` or
`display_columns`; `sort_field` also accepts `sort`,
`sort_by`, or `order_by`; `ticket_count` also accepts
`tickets`, `ticket_total`, or `count`; `last_used_at`
also accepts `last_used` or `last_used_date`;
`created_at` also accepts `created` or
`created_date`; `updated_at` also accepts `updated`
or `updated_date`.

The `active` flag accepts true, false, yes, no, 1, 0,
active, and inactive (case-insensitive). An empty flag
defaults to active. `view_type` must be `shared` or
`personal`.

The `groups` column holds semicolon-separated group
names, for example:

```
Support;Billing
```

A shared view with an empty groups column is visible
to no group. The `columns` column holds
semicolon-separated column names, for example
`id;subject;requester;priority`. It is recorded but
not audited, because Zendesk lets a view show any
columns.

### Conditions format

The `conditions` column holds semicolon-separated
`field=value` pairs, for example:

```
status=open;group=Support;priority=high
```

The `conditions_match` column holds `all` (Meet all of
the following conditions, the default when the column
is missing or empty) or `any` (Meet any of the
following conditions). Under `all`, one field with two
different values is impossible, because no ticket can
hold both values at once. Under `any` the same pair is
fine, since only one of them needs to match. A repeated
identical condition, such as `status=open;status=open`,
is a redundant condition warning.

### Reference files

Three optional plain text files, one name per line
(blank lines and `#` comments skipped), power the
checks that need outside knowledge. Without a file its
checks are skipped, not failed:

* `--groups-file`: the groups that currently exist, so
  a view naming a group that is not in the file
  references a deleted group. Group names are compared
  case-insensitively, in the groups column and in
  `group=` conditions.
* `--fields-file`: the fields that currently exist, so
  a condition naming a field that is not in the file
  and is not a built-in Zendesk field references a
  deleted field.
* `--departed-agents`: the agents who have left, so a
  personal view owned by one of them is orphaned.
  Owner names are compared case-insensitively.

```txt
# Groups that currently exist in Zendesk
Support
Billing
Sales
Engineering
```

Dates accept ISO 8601 with or without a timezone
(`2026-12-01`, `2026-12-01T09:30:00Z`), plus
day/month/year and month/day/year forms. A date with no
timezone is read as UTC. Ticket counts accept whole
numbers with optional thousands commas.

## What it checks

Errors, the ones that mean a dead, duplicated,
impossible, misconfigured, or badly recorded view:

* `zero-tickets`: the view returns 0 tickets, so it
  shows an empty queue. Inactive views skip this
  check, because they are switched off on purpose.
* `duplicate-view`: the view has the same conditions,
  match, and sort field as another view, so the two
  views show the same queue. One finding per later
  view, naming the view it duplicates.
* `impossible-conditions`: one field has two different
  values under Meet ALL, so no ticket can ever match
  the view. One finding per field.
* `deleted-group`: the view gives access to a group,
  or a `group=` condition names a group, that is not
  in the groups file, so the group no longer exists.
* `deleted-field`: a condition names a field that is
  not a built-in Zendesk field and is not in the
  fields file, so the field no longer exists. One
  finding per missing field.
* `shared-no-group`: a shared view is visible to no
  group, so no agent can see it. This applies even
  when the view is inactive.
* `departed-owner`: a personal view is owned by an
  agent in the departed-agents file, so nobody
  maintains it. Shared views are not flagged, because
  a shared view does not belong to one agent.
* `duplicate-view-id`: the same view id twice in the
  export, so the view was exported twice.
* `malformed-row`: a row with the wrong number of
  fields. The row is skipped and reported, never a
  crash.
* `empty-title`: a row with no view title. The row is
  skipped and reported.
* `invalid-timestamp`: a last used, created, or updated
  date that matches no known format. The row is still
  audited on the fields that did parse.
* `future-timestamp`: a last used, created, or updated
  date after `--as-of` (default now).
* `invalid-count`: a ticket count that is not a valid
  non-negative whole number.
* `invalid-view-type`: a view type that is not shared
  or personal. The type checks are skipped for that
  view.
* `invalid-flag`: an active flag that is not true,
  false, yes, no, 1, 0, active, or inactive. The view
  is treated as active.
* `invalid-conditions`: a condition with no `=` sign,
  no field name, or no value, so the conditions could
  not be parsed. The view is left out of the duplicate
  grouping.
* `invalid-conditions-match`: a conditions match that
  is not all or any. The view is treated as all.

Warnings, patterns worth investigating:

* `idle-view`: the view was last used more than
  `--idle-days` (default 180) ago. Inactive views skip
  this check.
* `never-used`: an active view has no last used date at
  all, so it may never have been opened. The warning
  only fires when the export has a last used column.
* `near-duplicate-view`: the view has the same
  conditions as another view but a different sort
  field or match, so the two views overlap.
* `oversized-view`: the view returns more than
  `--max-tickets` (default 1000) tickets, so agents
  cannot work through it. Inactive views skip this
  check.
* `no-sort-field`: the view has no sort field, so
  tickets appear in no useful order. This applies even
  when the view is inactive.
* `sort-by-updated`: the view is sorted by updated time
  (`updated`, `updated_at`, and case and separator
  variants), so the most recently touched tickets come
  first instead of the tickets closest to an SLA
  breach.
* `redundant-condition`: a condition is repeated, so
  one copy does nothing.

The summary reports total views, shared and personal
counts, active and inactive counts, total findings,
errors, and warnings, with per-check counts, a
per-view health table ranked riskiest first (score 10
per error, 3 per warning; HIGH 20+, MEDIUM 6+), and a
ticket summary with the total tickets across views, the
average tickets per view, and the largest view.

## Usage

```bash
python3 zendesk_view_doctor.py examples/sample.csv --groups-file examples/groups.txt --fields-file examples/fields.txt --departed-agents examples/departed-agents.txt --as-of 2026-12-06
```

Captured output:

```
ERROR [invalid-count] V-122: ticket_count 'abc' is not a valid non-negative whole number
ERROR [future-timestamp] V-123: last_used_at 2027-01-15 00:00 is after the as-of date 2026-12-06 00:00
ERROR [invalid-view-type] V-124: view type 'public' is not one of shared, personal, so the type checks were skipped
ERROR [malformed-row] row 33: row has 7 fields but the header has 14, so the row was skipped
ERROR [empty-title] V-133: row has no view title, so the row was skipped
ERROR [duplicate-view-id] V-101: view id appears more than once in the export, so the view was exported twice
ERROR [zero-tickets] V-104: view returns 0 tickets, so it shows an empty queue
WARNING [idle-view] V-105: view was last used 2026-05-20, more than 180 days before the audit date
WARNING [never-used] V-106: view has no last used date, so it may never have been opened
ERROR [zero-tickets] V-111: view returns 0 tickets, so it shows an empty queue
ERROR [impossible-conditions] V-111: field 'status' has two values under Meet ALL (open, solved), so no ticket can ever match this view
ERROR [deleted-group] V-112: view gives access to group 'Legacy Support', which is not in the groups file, so the group no longer exists
ERROR [deleted-group] V-113: view conditions reference group 'Legacy Support', which is not in the groups file, so the group no longer exists
ERROR [deleted-field] V-114: view conditions reference field 'legacy_region', which is not in the fields file, so the field no longer exists
ERROR [shared-no-group] V-115: shared view is visible to no group, so no agent can see it
ERROR [departed-owner] V-116: personal view is owned by 'Alex Rivera', who has left, so nobody maintains it
WARNING [oversized-view] V-117: view returns 4520 tickets, more than the usable queue size of 1000, so agents cannot work through it
WARNING [no-sort-field] V-118: view has no sort field, so tickets appear in no useful order
WARNING [sort-by-updated] V-119: view is sorted by 'updated', so the most recently touched tickets come first instead of the tickets closest to an SLA breach
WARNING [no-sort-field] V-121: view has no sort field, so tickets appear in no useful order
WARNING [redundant-condition] V-125: condition status=open is repeated, so one copy does nothing
WARNING [idle-view] V-129: view was last used 2026-06-08, more than 180 days before the audit date
WARNING [oversized-view] V-131: view returns 1001 tickets, more than the usable queue size of 1000, so agents cannot work through it
ERROR [duplicate-view] V-110: view has the same conditions, match, and sort field as view V-109, so the two views show the same queue
ERROR [duplicate-view] V-107: view has the same conditions, match, and sort field as view V-101, so the two views show the same queue
WARNING [near-duplicate-view] V-108: view has the same conditions as view V-101 but a different sort field or match, so the two views overlap

Views: 32, shared: 29, personal: 2, active: 30, inactive: 2, findings: 26, errors: 16, warnings: 10
Zero tickets: 2, idle: 2, never used: 1, duplicates: 2, near duplicates: 1, deleted groups: 2, deleted fields: 1, impossible conditions: 1, redundant conditions: 1, shared with no group: 1, departed owner: 1, oversized: 2, no sort field: 2, sorted by updated: 1

Per-view health table (riskiest first):
view     title                    type      status   tickets last used  errors warnings score risk  
V-111    Impossible status view   shared    active         0 2026-12-02      2        0    20 HIGH  
V-101    Duplicate id copy        shared    active         2 2026-12-01      1        0    10 MEDIUM
V-104    Empty queue              shared    active         0 2026-12-05      1        0    10 MEDIUM
V-107    Open tickets copy        shared    active       342 2026-12-05      1        0    10 MEDIUM
V-110    Open Support tickets     shared    active       210 2026-12-04      1        0    10 MEDIUM
V-112    Deleted group view       shared    active        45 2026-12-01      1        0    10 MEDIUM
V-113    Old region queue         shared    active        30 2026-11-28      1        0    10 MEDIUM
V-114    Deleted field view       shared    active        18 2026-11-20      1        0    10 MEDIUM
V-115    No group shared view     shared    active         5 2026-12-05      1        0    10 MEDIUM
V-116    Departed owner personal  personal  active        12 2026-11-15      1        0    10 MEDIUM
V-122    Bad count view           shared    active         - 2026-12-01      1        0    10 MEDIUM
V-123    Future date view         shared    active         9 2027-01-15      1        0    10 MEDIUM
V-124    Bad type view            public    active        10 2026-12-01      1        0    10 MEDIUM
V-105    Old VIP queue            shared    active        12 2026-05-20      0        1     3 LOW   
V-106    Never opened view        shared    active         8 never           0        1     3 LOW   
V-108    Open tickets by date     shared    active       342 2026-12-05      0        1     3 LOW   
V-117    Huge catch-all           shared    active      4520 2026-12-05      0        1     3 LOW   
V-118    No sort view             shared    active        64 2026-12-03      0        1     3 LOW   
V-119    Sorted by updated        shared    active        88 2026-12-02      0        1     3 LOW   
V-121    Inactive unsorted view   shared    inactive       3 2025-01-01      0        1     3 LOW   
V-125    Redundant condition view shared    active        40 2026-11-25      0        1     3 LOW   
V-129    Boundary idle 181 days   shared    active         4 2026-06-08      0        1     3 LOW   
V-131    Boundary 1001 tickets    shared    active      1001 2026-12-05      0        1     3 LOW   
V-101    All unsolved tickets     shared    active       342 2026-12-05      0        0     0 LOW   
V-102    Urgent tickets           shared    active        57 2026-12-04      0        0     0 LOW   
V-103    Billing refunds          shared    active        23 2026-12-03      0        0     0 LOW   
V-109    Support open tickets     shared    active       210 2026-12-04      0        0     0 LOW   
V-120    Inactive dead view       shared    inactive       0 2025-06-01      0        0     0 LOW   
V-126    Any match view           shared    active       150 2026-12-04      0        0     0 LOW   
V-127    My tickets               personal  active        22 2026-12-05      0        0     0 LOW   
V-128    Boundary idle exactly 18 shared    active         7 2026-06-09      0        0     0 LOW   
V-130    Boundary 1000 tickets    shared    active      1000 2026-12-05      0        0     0 LOW   

Ticket summary:
Total tickets across views: 8576
Average tickets per view: 276.6
Largest view: V-117 (Huge catch-all) with 4520 tickets
```

The sample has 34 rows; the malformed row 33 and the
row with no title are skipped, so 32 views are audited.
The headline numbers are 26 findings, 16 errors and 10
warnings, with 2 zero-ticket views, 2 idle views, 1
never-used view, 2 duplicates, 1 near-duplicate, 2
deleted groups, 1 deleted field, 1 impossible
condition, 1 redundant condition, 1 shared view with no
group, 1 departed owner, 2 oversized views, 2 views with
no sort field, and 1 view sorted by updated. The worst
case is V-111, which returns 0 tickets and can never
match one, because it asks for status open and status
solved under Meet ALL. V-107 duplicates V-101 exactly,
V-110 duplicates V-109 with the conditions in the
opposite order, and V-108 is only a near-duplicate of
V-101 because it sorts by created instead of priority.
V-117, the catch-all with no conditions, returns 4,520
tickets, more than half of the 8,576 tickets across all
views. V-120 is inactive and switched off, so its 0
tickets and last use in 2025 produce no findings, and
V-121, also inactive, still gets its no-sort-field
warning, because that check applies to every view. The
boundaries all behave as documented: V-128, last used
exactly 180 days before the audit date, passes, V-129,
181 days, fails, V-130 at exactly 1,000 tickets passes,
and V-131 at 1,001 warns. The two V-101 rows are two
export rows sharing one view id, scored separately by
source line.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 zendesk_view_doctor.py examples/sample.csv --groups-file examples/groups.txt --fields-file examples/fields.txt --departed-agents examples/departed-agents.txt --as-of 2026-12-06 --check
```

On `examples/clean.csv`, five clean views, it exits 0:

```

Views: 5, shared: 4, personal: 1, active: 4, inactive: 1, findings: 0, errors: 0, warnings: 0
Zero tickets: 0, idle: 0, never used: 0, duplicates: 0, near duplicates: 0, deleted groups: 0, deleted fields: 0, impossible conditions: 0, redundant conditions: 0, shared with no group: 0, departed owner: 0, oversized: 0, no sort field: 0, sorted by updated: 0

Per-view health table (riskiest first):
view     title                    type      status   tickets last used  errors warnings score risk  
C-201    All open tickets         shared    active       120 2026-12-05      0        0     0 LOW   
C-202    Billing queue            shared    active        45 2026-12-04      0        0     0 LOW   
C-203    My tickets               personal  active        18 2026-12-05      0        0     0 LOW   
C-204    Solved this week         shared    active        60 2026-12-03      0        0     0 LOW   
C-205    Old new tickets          shared    inactive       0 2025-01-01      0        0     0 LOW   

Ticket summary:
Total tickets across views: 243
Average tickets per view: 48.6
Largest view: C-201 (All open tickets) with 120 tickets

All views clean.
```

The clean file also passes at the default "now" (checked
2026-12-06); the `--as-of` date in the commands above
pins the run so the output stays reproducible.

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one idle view, one
oversized view, and one view with no sort field, so it
passes `--check` (exit 0) and fails
`--check --strict` (exit 1), with 3 findings, 0 errors,
and 3 warnings:

```
WARNING [idle-view] W-301: view was last used 2026-05-01, more than 180 days before the audit date
WARNING [oversized-view] W-302: view returns 2500 tickets, more than the usable queue size of 1000, so agents cannot work through it
WARNING [no-sort-field] W-303: view has no sort field, so tickets appear in no useful order

Views: 3, shared: 3, personal: 0, active: 3, inactive: 0, findings: 3, errors: 0, warnings: 3
Zero tickets: 0, idle: 1, never used: 0, duplicates: 0, near duplicates: 0, deleted groups: 0, deleted fields: 0, impossible conditions: 0, redundant conditions: 0, shared with no group: 0, departed owner: 0, oversized: 1, no sort field: 1, sorted by updated: 0

Per-view health table (riskiest first):
view     title                    type      status   tickets last used  errors warnings score risk  
W-301    Idle queue               shared    active        10 2026-05-01      0        1     3 LOW   
W-302    Huge queue               shared    active      2500 2026-12-05      0        1     3 LOW   
W-303    Unsorted queue           shared    active         5 2026-12-05      0        1     3 LOW   

Ticket summary:
Total tickets across views: 2515
Average tickets per view: 838.3
Largest view: W-302 (Huge queue) with 2500 tickets
```

Without the reference files the deleted-reference checks
are skipped, not failed, so the same sample run gives 22
findings, 12 errors, and 10 warnings, with 0 deleted
groups, 0 deleted fields, and 0 departed owners:

```bash
python3 zendesk_view_doctor.py examples/sample.csv --as-of 2026-12-06
```

With a shorter idle window the idle warnings grow:

```bash
python3 zendesk_view_doctor.py examples/sample.csv --groups-file examples/groups.txt --fields-file examples/fields.txt --departed-agents examples/departed-agents.txt --as-of 2026-12-06 --idle-days 30
```

That run gives 27 findings, 16 errors, and 11 warnings,
with 3 idle views instead of 2: V-128, last used
2026-06-09, joins the list, while V-114, last used
2026-11-20, still passes, because 16 days is inside the
30-day window. With a smaller usable queue
size the oversized warnings grow:

```bash
python3 zendesk_view_doctor.py examples/sample.csv --groups-file examples/groups.txt --fields-file examples/fields.txt --departed-agents examples/departed-agents.txt --as-of 2026-12-06 --max-tickets 100
```

That run gives 33 findings, 16 errors, and 17 warnings,
with 9 oversized views instead of 2, while V-102 at 57
tickets and V-118 at 64 tickets still pass, because both
sit below the 100-ticket limit.

You can also pipe a CSV in on stdin instead of passing
a file:

```bash
cat views.csv | python3 zendesk_view_doctor.py -
```

`--json` emits the summary, the per-view health table,
and the findings as JSON, and `--out` writes the report
to a file. The start of the JSON output for the sample
run looks like this:

```json
{
  "views": 32,
  "shared": 29,
  "personal": 2,
  "active": 30,
  "inactive": 2,
  "findings": [
    {
      "view": "V-122",
      "check": "invalid-count",
      "severity": "error",
      "message": "ticket_count 'abc' is not a valid non-negative whole number"
    },
    {
      "view": "V-123",
      "check": "future-timestamp",
      "severity": "error",
      "message": "last_used_at 2027-01-15 00:00 is after the as-of date 2026-12-06 00:00"
    },
    {
      "view": "V-124",
      "check": "invalid-view-type",
      "severity": "error",
      "message": "view type 'public' is not one of shared, personal, so the type checks were skipped"
```

## Options

| Flag | Meaning |
| --- | --- |
| `--idle-days` | A view last used more than this many days ago is idle (default: 180) |
| `--max-tickets` | A view returning more tickets than this is oversized (default: 1000) |
| `--groups-file` | Text file listing the groups that currently exist, one per line |
| `--fields-file` | Text file listing the fields that currently exist, one per line |
| `--departed-agents` | Text file listing agents who have left, one per line |
| `--as-of` | Date to compare last used dates against, for example 2026-12-06 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A row with no view title is an empty-title error and
  is skipped.
* A bad date is an invalid-timestamp error, and the row
  is still audited on the fields that did parse, so one
  bad date never hides the other problems on the view.
* A bad count is an invalid-count error, and the row is
  still audited; the ticket count is then unknown, so
  the view is skipped by the zero-ticket and oversized
  checks.
* Boundary rules are inclusive: a last used date exactly
  `--idle-days` before the audit date passes, one day
  more fails, and a ticket count exactly at
  `--max-tickets` passes, one more warns.
* Duplicate means the same normalized condition set, the
  same match, and the same sort field, so conditions in
  a different order still count as duplicates, while
  the same conditions with a different sort field or a
  different match count as near-duplicates instead.
  Condition comparison ignores case, and sort field
  comparison ignores case and separators, so
  `updated_at` and `Updated At` are the same sort.
* A repeated identical condition is kept in the
  normalized condition set, so a view with
  `status=open;status=open` does not look identical to
  the same view without the repeat; it gets a
  redundant-condition warning instead.
* Impossible conditions only apply under Meet ALL. The
  same two values under Meet ANY are fine, and the
  sample file has such a view, V-126, which is clean.
* A view with no conditions at all matches every ticket,
  so it is grouped with other condition-free views for
  the duplicate check; the sample catch-all V-117 is
  the only such view.
* Reference files list what currently exists, not what
  was deleted: a group or field missing from the file is
  treated as deleted. Built-in Zendesk fields (status,
  priority, type, group, assignee, requester,
  organization, created, updated, solved, tags,
  subject, brand, channel, form, via, satisfaction,
  and the rest listed in the code) are never flagged as
  deleted, so a fields file only needs the custom
  fields a team actually uses. A `group=` condition
  value is checked against the groups file, while other
  condition values are not, because only the group
  field names a group.
* The departed-owner check applies to personal views
  only. A shared view owned by a departed agent is not
  flagged, because a shared view does not belong to one
  agent. Owner names are compared case-insensitively,
  and a personal view with no owner recorded is skipped.
* The never-used warning only fires when the export has
  a last used column. Without that column the tool
  cannot tell a never-used view from an export with no
  usage data, so it says nothing.
* Inactive views (active flag false) skip the
  zero-ticket, idle, never-used, and oversized checks,
  because they are switched off on purpose, but every
  other check still applies to them, including
  shared-no-group, no-sort-field, and the duplicate
  checks.
* Findings are attributed to views by source line in
  the per-view health table, so two rows sharing one
  view id are scored separately.
* A blank line in the file is skipped silently. A view
  title longer than 24 characters is truncated in the
  health table.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp check compares against the current
  time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

112 tests, all passing: timestamp, count, flag,
condition, and sort field parsing, header aliases and
BOM handling, duplicate view ids, malformed rows, empty
titles, invalid and future timestamps, invalid counts,
invalid view types and flags, invalid conditions and
match values, zero-ticket and oversized boundaries
including the exact limit, idle boundaries at exactly
180 and 181 days, never-used including the missing
column case, duplicate and near-duplicate views
including order, sort, and match variants, impossible
conditions under all versus any, redundant conditions,
deleted groups from the groups column and from
conditions, deleted fields including the built-in
exemption, shared views with no group including the
inactive case, departed owners including the shared
view exemption and case-insensitive matching, no-sort
and sort-by-updated checks, inactive exemptions,
summary counts by type and status and the per-view
health table including attribution by source line,
text and JSON output, `--check` and `--strict` exit
codes, stdin input, `--out` file output, and bad flag
values, plus end-to-end runs of all three example files
and the boundary rows in the sample. The same 112 tests
pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
