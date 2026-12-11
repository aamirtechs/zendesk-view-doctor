# Changelog

## 1.0.0 - 2026-12-06

Initial release.

* Zendesk views audit over a views CSV export: views
  returning zero tickets, views not used in 6 months,
  duplicate and near-duplicate views (same normalized
  condition set ignoring case and order), views
  referencing a deleted group or field (via optional
  --groups-file and --fields-file), views with
  impossible conditions (two values of the same field
  under Meet ALL), shared views visible to no group,
  personal views owned by a departed agent (via
  optional --departed-agents), views returning more
  than a usable queue size of tickets, and views with
  no sort field or sorted by updated time instead of
  SLA.
* Conditions format: semicolon-separated field=value
  pairs in the conditions column, for example
  "status=open;group=Support", with a conditions_match
  column holding all (Meet all of the following
  conditions, the default when the column is missing or
  empty) or any (Meet any of the following conditions).
  Groups format: semicolon-separated group names in
  the groups column, for example "Support;Billing".
  Columns format: semicolon-separated column names in
  the columns column, for example
  "id;subject;requester;priority"; the columns column
  is recorded but not audited.
* Reference files list what currently exists, not what
  was deleted: --groups-file lists the groups that
  currently exist, --fields-file lists the fields that
  currently exist, and --departed-agents lists the
  agents who have left, one name per line, blank lines
  and # comments skipped. A group or field missing
  from its file is treated as deleted. Without a
  reference file its checks are skipped, not failed.
* Built-in Zendesk fields (status, priority, type,
  group, assignee, requester, organization, created,
  updated, solved, tags, subject, brand, channel,
  form, via, satisfaction, due_date, first_reply_time,
  next_sla_breach, agent, submitter, id, ticket_id,
  comment, description) are never flagged as deleted
  fields, so a fields file only needs the custom fields
  a team actually uses. A group= condition value is
  checked against the groups file, while other
  condition values are not, because only the group
  field names a group.
* Duplicate means the same normalized condition set,
  the same match, and the same sort field, so
  conditions in a different order still count as
  duplicates, while the same conditions with a
  different sort field or a different match count as
  near-duplicates instead, which are warnings. A
  repeated identical condition is kept in the
  normalized condition set, so a view with
  status=open;status=open does not look identical to
  the same view without the repeat; it gets a
  redundant-condition warning instead. Views whose
  conditions could not be parsed are left out of the
  duplicate grouping.
* Impossible conditions only apply under Meet ALL. The
  same two values under Meet ANY are fine. A view with
  no conditions at all matches every ticket, so it is
  grouped with other condition-free views for the
  duplicate check.
* The departed-owner check applies to personal views
  only. A shared view owned by a departed agent is not
  flagged, because a shared view does not belong to one
  agent. Owner names are compared case-insensitively,
  and a personal view with no owner recorded is
  skipped.
* The shared-no-group check and the no-sort-field check
  apply even when the view is inactive. The
  zero-ticket, idle, never-used, and oversized checks
  skip inactive views, because they are switched off
  on purpose.
* The never-used warning only fires when the export has
  a last used column. Without that column the tool
  cannot tell a never-used view from an export with no
  usage data, so it says nothing.
* Sort by updated time covers updated, updated_at, and
  case and separator variants (last updated and last
  updated at included). Sort field comparison ignores
  case and separators.
* Data quality checks: duplicate view ids, malformed
  rows, empty view titles, invalid or future
  timestamps, invalid counts, invalid view types,
  invalid flags, invalid conditions, and invalid
  conditions match values.
* Per-view health table ranked riskiest first, with
  errors, warnings, and a risk score (10 per error, 3
  per warning; HIGH 20+, MEDIUM 6+), counts by type
  (shared, personal) and status (active, inactive),
  and a ticket summary with the total tickets across
  views, the average tickets per view, and the largest
  view. Findings are attributed to views by source
  line, so two rows sharing one view id are scored
  separately.
* Boundary rules are inclusive: a last used date exactly
  --idle-days before the audit date passes, one day
  more fails, and a ticket count exactly at
  --max-tickets passes, one more warns.
* Defensive timestamp parsing (ISO 8601 with or without
  a timezone, plus common day/month/year forms); a bad
  row is reported as a finding and never crashes the
  run. UTF-8 BOM headers and extra columns handled.
  A CSV can be read from a file or from stdin with "-".
* Findings carry a view id, a check name, a severity
  (error or warning), and a message; errors and warnings
  are counted in the summary.
* Text and --json output, --out file output, --idle-days,
  --max-tickets, --groups-file, --fields-file,
  --departed-agents, and --as-of thresholds, and a
  --check CI gate that exits 1 on errors (and on warnings
  with --strict).
* Zero dependencies, Python 3.9 or newer.
