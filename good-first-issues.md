# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a view type filter

Title: Let teams audit one view type at a time

Description: Add a `--type` flag (shared or personal)
that audits only the views of that type, so a team can
clean up shared views without wading through personal
ones. The summary counts, the per-view health table,
and the ticket summary then cover only that type, and
duplicate and near-duplicate checks only compare views
inside the filter. Rows with no type (malformed rows,
rows with no title, and rows with an invalid view type)
are dropped from the report while the filter is active.

Difficulty: Easy

Acceptance criteria: with `--type shared` the sample
report covers 29 views with 22 findings, 12 errors,
and 10 warnings; with `--type personal` it covers 2
views with 1 finding, 1 error, and 0 warnings; a test
covers the filter; README documents the flag.

## 2. Export the dead view ids to a file

Title: Write the dead view ids to a file

Description: Add a `--dead-out` flag that writes the ids
of the zero-ticket, idle, never-used, and duplicate
views, one per line, to a file, so the list can go
straight into a Zendesk cleanup ticket. The text report
is unchanged. Deleted-group, deleted-field, and
bad-data findings do not contribute ids, because those
views may be fixable rather than dead.

Difficulty: Easy

Acceptance criteria: with `--dead-out dead.txt` the file
contains V-104, V-105, V-106, V-107, V-110, V-111, and
V-129 for the sample file, one id per line in id order;
the file is empty for the clean file; a test checks the
file contents.

## 3. Report the largest view in the summary counts

Title: Print the largest view on the summary line

Description: The ticket summary already names the
largest view, but only as a line inside that section.
Add the same fact to the one-line summary counts, as
`largest view: V-117 (Huge catch-all) with 4520
tickets`, so a support lead sees the worst case without
scrolling. When no view has a known ticket count, the
extra part is omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample
file naming V-117, Huge catch-all, with 4520 tickets;
it is absent for a file with no known ticket counts;
JSON output is unchanged; a test checks both cases.

## 4. Flag catch-all views with no conditions

Title: Report views that match every ticket

Description: Add a `catch-all-view` warning for active
views with no conditions at all, because they return
every ticket in the account and are almost never a
useful queue. A view with at least one condition does
not count, and an inactive view is skipped, because it
is switched off on purpose. The sample file has one
such view, V-117, so its counts change by exactly one
warning.

Difficulty: Easy

Acceptance criteria: the sample run gains exactly one
new finding, a `catch-all-view` warning on V-117; the
clean file is unchanged; a test checks the warning and
the inactive exemption; README documents the check.
