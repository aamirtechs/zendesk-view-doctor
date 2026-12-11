"""Tests for zendesk-view-doctor."""

import io
import json
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import zendesk_view_doctor as doctor

AS_OF = datetime(2026, 12, 6, tzinfo=timezone.utc)

HEADER = ("view_id,view_title,view_type,active,owner,groups,"
          "conditions,conditions_match,columns,sort_field,"
          "ticket_count,last_used_at,created_at,updated_at")

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")


def row(**overrides):
    """Build one CSV row with defaults, overridden as given."""
    values = {
        "view_id": "V-1",
        "view_title": "Test view",
        "view_type": "shared",
        "active": "true",
        "owner": "Maya Chen",
        "groups": "Support",
        "conditions": "status=open",
        "conditions_match": "all",
        "columns": "id;subject",
        "sort_field": "created",
        "ticket_count": "10",
        "last_used_at": "2026-12-05",
        "created_at": "2026-01-10",
        "updated_at": "2026-12-01",
    }
    values.update(overrides)
    fields = HEADER.split(",")
    return ",".join(values[field] for field in fields)


def make_csv(rows):
    """Build CSV text from a list of row strings."""
    return HEADER + "\n" + "\n".join(rows) + "\n"


def run_csv(text, **kwargs):
    """Parse and audit CSV text, returning (views, findings)."""
    views, findings = doctor.parse_csv_text(text, AS_OF)
    findings = findings + doctor.audit(views, AS_OF, **kwargs)
    return views, findings


def checks(findings, check):
    """Return the findings with one check name."""
    return [item for item in findings if item.check == check]


def has_check(findings, check):
    """Return True when a finding with the check name exists."""
    return any(item.check == check for item in findings)


class TestParseHelpers(unittest.TestCase):
    def test_parse_timestamp_iso(self):
        parsed = doctor.parse_timestamp("2026-12-05")
        self.assertEqual(parsed, datetime(2026, 12, 5,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_zulu(self):
        parsed = doctor.parse_timestamp("2026-12-05T09:30:00Z")
        self.assertEqual(parsed, datetime(2026, 12, 5, 9, 30,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_datetime(self):
        parsed = doctor.parse_timestamp("2026-12-05 09:30:00")
        self.assertEqual(parsed, datetime(2026, 12, 5, 9, 30,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_day_month(self):
        parsed = doctor.parse_timestamp("05/12/2026")
        self.assertEqual(parsed, datetime(2026, 12, 5,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_invalid(self):
        self.assertIsNone(doctor.parse_timestamp("not a date"))

    def test_parse_timestamp_empty(self):
        self.assertIsNone(doctor.parse_timestamp(""))
        self.assertIsNone(doctor.parse_timestamp(None))

    def test_parse_count_valid(self):
        self.assertEqual(doctor.parse_count("1,234"), (1234, True))

    def test_parse_count_empty(self):
        self.assertEqual(doctor.parse_count(""), (None, True))

    def test_parse_count_negative(self):
        self.assertEqual(doctor.parse_count("-5"), (None, False))

    def test_parse_count_text(self):
        self.assertEqual(doctor.parse_count("abc"), (None, False))

    def test_parse_flag_variants(self):
        self.assertEqual(doctor.parse_flag("yes", False),
                         (True, True))
        self.assertEqual(doctor.parse_flag("0", True),
                         (False, True))
        self.assertEqual(doctor.parse_flag("inactive", True),
                         (False, True))
        self.assertEqual(doctor.parse_flag("", True), (True, True))

    def test_parse_flag_invalid(self):
        self.assertEqual(doctor.parse_flag("maybe", True),
                         (True, False))

    def test_parse_conditions(self):
        conditions, error = doctor.parse_conditions(
            "status=open;group=Support")
        self.assertIsNone(error)
        self.assertEqual(conditions, [("status", "open"),
                                      ("group", "Support")])

    def test_parse_conditions_field_lowercased(self):
        conditions, error = doctor.parse_conditions("Status=Open")
        self.assertIsNone(error)
        self.assertEqual(conditions, [("status", "Open")])

    def test_parse_conditions_empty(self):
        conditions, error = doctor.parse_conditions("")
        self.assertIsNone(error)
        self.assertEqual(conditions, [])

    def test_parse_conditions_missing_equals(self):
        _conditions, error = doctor.parse_conditions("status")
        self.assertIsNotNone(error)

    def test_parse_conditions_empty_value(self):
        _conditions, error = doctor.parse_conditions("status=")
        self.assertIsNotNone(error)

    def test_parse_conditions_empty_field(self):
        _conditions, error = doctor.parse_conditions("=open")
        self.assertIsNotNone(error)

    def test_normalize_condition_set_order(self):
        first = doctor.normalize_condition_set(
            [("status", "open"), ("group", "Support")])
        second = doctor.normalize_condition_set(
            [("group", "support"), ("STATUS", "OPEN")])
        self.assertEqual(first, second)

    def test_normalize_condition_set_keeps_repeat(self):
        single = doctor.normalize_condition_set(
            [("status", "open")])
        repeated = doctor.normalize_condition_set(
            [("status", "open"), ("status", "open")])
        self.assertNotEqual(single, repeated)

    def test_normalize_sort_field(self):
        self.assertEqual(
            doctor.normalize_sort_field("updated_at"),
            "updated at")
        self.assertEqual(
            doctor.normalize_sort_field("Updated At"),
            "updated at")
        self.assertEqual(doctor.normalize_sort_field(""), "")

    def test_load_names(self):
        path = os.path.join(EXAMPLES, "groups.txt")
        names = doctor.load_names(path)
        self.assertEqual(names, {"support", "billing", "sales",
                                 "engineering"})

    def test_load_names_missing_file(self):
        with self.assertRaises(ValueError):
            doctor.load_names("/nonexistent/groups.txt")


class TestZeroTickets(unittest.TestCase):
    def test_zero_tickets_error(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="0")]))
        self.assertTrue(has_check(findings, "zero-tickets"))
        self.assertEqual(checks(findings, "zero-tickets")[0].severity,
                         "error")

    def test_nonzero_tickets_clean(self):
        _views, findings = run_csv(make_csv([row()]))
        self.assertFalse(has_check(findings, "zero-tickets"))

    def test_inactive_zero_tickets_skipped(self):
        _views, findings = run_csv(make_csv(
            [row(active="false", ticket_count="0")]))
        self.assertFalse(has_check(findings, "zero-tickets"))

    def test_missing_count_skipped(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="")]))
        self.assertFalse(has_check(findings, "zero-tickets"))


class TestIdle(unittest.TestCase):
    def test_idle_warning(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="2026-06-08")]))
        self.assertTrue(has_check(findings, "idle-view"))

    def test_idle_boundary_exactly_180_passes(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="2026-06-09")]))
        self.assertFalse(has_check(findings, "idle-view"))

    def test_idle_boundary_181_fails(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="2026-06-08")]))
        self.assertTrue(has_check(findings, "idle-view"))

    def test_idle_custom_days(self):
        _views, findings = run_csv(
            make_csv([row(last_used_at="2026-11-20")]),
            idle_days=30)
        self.assertFalse(has_check(findings, "idle-view"))
        _views, findings = run_csv(
            make_csv([row(last_used_at="2026-11-01")]),
            idle_days=30)
        self.assertTrue(has_check(findings, "idle-view"))

    def test_idle_inactive_skipped(self):
        _views, findings = run_csv(make_csv(
            [row(active="false", last_used_at="2025-01-01")]))
        self.assertFalse(has_check(findings, "idle-view"))

    def test_never_used_warning(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="")]))
        self.assertTrue(has_check(findings, "never-used"))

    def test_never_used_inactive_skipped(self):
        _views, findings = run_csv(make_csv(
            [row(active="false", last_used_at="")]))
        self.assertFalse(has_check(findings, "never-used"))

    def test_no_last_used_column_skips_never_used(self):
        text = ("view_id,view_title,view_type,active,owner,"
                "groups,conditions,conditions_match,columns,"
                "sort_field,ticket_count,created_at,updated_at\n"
                "V-1,Test view,shared,true,Maya Chen,Support,"
                "status=open,all,id;subject,created,10,"
                "2026-01-10,2026-12-01\n")
        _views, findings = run_csv(text)
        self.assertFalse(has_check(findings, "never-used"))
        self.assertFalse(has_check(findings, "idle-view"))


class TestDuplicates(unittest.TestCase):
    def test_duplicate_same_conditions(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Copy"),
        ]))
        dupes = checks(findings, "duplicate-view")
        self.assertEqual(len(dupes), 1)
        self.assertEqual(dupes[0].view, "V-2")
        self.assertIn("V-1", dupes[0].message)

    def test_duplicate_order_insensitive(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1",
                conditions="status=open;group=Support"),
            row(view_id="V-2", view_title="Copy",
                conditions="group=Support;status=open"),
        ]))
        self.assertEqual(len(checks(findings, "duplicate-view")),
                         1)

    def test_near_duplicate_different_sort(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Copy",
                sort_field="priority"),
        ]))
        self.assertFalse(has_check(findings, "duplicate-view"))
        near = checks(findings, "near-duplicate-view")
        self.assertEqual(len(near), 1)
        self.assertEqual(near[0].view, "V-2")
        self.assertEqual(near[0].severity, "warning")

    def test_near_duplicate_different_match(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1",
                conditions="status=open;status=solved"),
            row(view_id="V-2", view_title="Copy",
                conditions="status=open;status=solved",
                conditions_match="any"),
        ]))
        self.assertFalse(has_check(findings, "duplicate-view"))
        self.assertEqual(
            len(checks(findings, "near-duplicate-view")), 1)

    def test_different_conditions_no_duplicate(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Other",
                conditions="status=pending"),
        ]))
        self.assertFalse(has_check(findings, "duplicate-view"))
        self.assertFalse(
            has_check(findings, "near-duplicate-view"))

    def test_invalid_conditions_excluded_from_grouping(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1", conditions="status"),
            row(view_id="V-2", view_title="Other",
                conditions="status"),
        ]))
        self.assertFalse(has_check(findings, "duplicate-view"))
        self.assertEqual(
            len(checks(findings, "invalid-conditions")), 2)

    def test_third_view_same_sort_is_duplicate(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Copy",
                sort_field="priority"),
            row(view_id="V-3", view_title="Another copy",
                sort_field="priority"),
        ]))
        self.assertEqual(len(checks(findings, "duplicate-view")),
                         1)
        self.assertEqual(
            checks(findings, "duplicate-view")[0].view, "V-3")
        self.assertEqual(
            len(checks(findings, "near-duplicate-view")), 1)


class TestImpossibleConditions(unittest.TestCase):
    def test_impossible_under_all(self):
        _views, findings = run_csv(make_csv([
            row(conditions="status=open;status=solved"),
        ]))
        errors = checks(findings, "impossible-conditions")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_impossible_allowed_under_any(self):
        _views, findings = run_csv(make_csv([
            row(conditions="status=open;status=solved",
                conditions_match="any"),
        ]))
        self.assertFalse(
            has_check(findings, "impossible-conditions"))

    def test_same_value_twice_is_redundant_not_impossible(self):
        _views, findings = run_csv(make_csv([
            row(conditions="status=open;status=open"),
        ]))
        self.assertFalse(
            has_check(findings, "impossible-conditions"))
        self.assertEqual(
            len(checks(findings, "redundant-condition")), 1)
        self.assertEqual(
            checks(findings, "redundant-condition")[0].severity,
            "warning")

    def test_two_fields_impossible_reports_both(self):
        _views, findings = run_csv(make_csv([
            row(conditions="status=open;status=solved;"
                  "priority=high;priority=low"),
        ]))
        self.assertEqual(
            len(checks(findings, "impossible-conditions")), 2)


class TestDeletedReferences(unittest.TestCase):
    def test_deleted_group_in_groups_column(self):
        _views, findings = run_csv(
            make_csv([row(groups="Legacy Support")]),
            groups={"support", "billing"})
        errors = checks(findings, "deleted-group")
        self.assertEqual(len(errors), 1)
        self.assertIn("Legacy Support", errors[0].message)

    def test_deleted_group_in_conditions(self):
        _views, findings = run_csv(
            make_csv([row(conditions="group=Legacy Support")]),
            groups={"support", "billing"})
        self.assertEqual(
            len(checks(findings, "deleted-group")), 1)

    def test_group_present_is_clean(self):
        _views, findings = run_csv(
            make_csv([row(groups="Support;Billing")]),
            groups={"support", "billing"})
        self.assertFalse(has_check(findings, "deleted-group"))

    def test_deleted_group_skipped_without_file(self):
        _views, findings = run_csv(
            make_csv([row(groups="Legacy Support")]))
        self.assertFalse(has_check(findings, "deleted-group"))

    def test_deleted_field(self):
        _views, findings = run_csv(
            make_csv([row(conditions="legacy_region=EMEA")]),
            fields={"region", "status"})
        errors = checks(findings, "deleted-field")
        self.assertEqual(len(errors), 1)
        self.assertIn("legacy_region", errors[0].message)

    def test_builtin_field_never_flagged(self):
        _views, findings = run_csv(
            make_csv([row(conditions="status=open")]),
            fields={"region"})
        self.assertFalse(has_check(findings, "deleted-field"))

    def test_field_in_file_is_clean(self):
        _views, findings = run_csv(
            make_csv([row(conditions="region=EMEA")]),
            fields={"region", "status"})
        self.assertFalse(has_check(findings, "deleted-field"))

    def test_deleted_field_skipped_without_file(self):
        _views, findings = run_csv(
            make_csv([row(conditions="legacy_region=EMEA")]))
        self.assertFalse(has_check(findings, "deleted-field"))

    def test_two_deleted_fields_reported(self):
        _views, findings = run_csv(
            make_csv([row(conditions="old_a=1;old_b=2")]),
            fields={"region"})
        self.assertEqual(
            len(checks(findings, "deleted-field")), 2)


class TestSharedNoGroup(unittest.TestCase):
    def test_shared_no_group_error(self):
        _views, findings = run_csv(make_csv([row(groups="")]))
        errors = checks(findings, "shared-no-group")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_shared_with_group_clean(self):
        _views, findings = run_csv(make_csv([row()]))
        self.assertFalse(has_check(findings, "shared-no-group"))

    def test_personal_no_group_clean(self):
        _views, findings = run_csv(make_csv([
            row(view_type="personal", groups="")]))
        self.assertFalse(has_check(findings, "shared-no-group"))

    def test_inactive_shared_no_group_still_fails(self):
        _views, findings = run_csv(make_csv([
            row(active="false", groups="")]))
        self.assertTrue(has_check(findings, "shared-no-group"))


class TestDepartedOwner(unittest.TestCase):
    def test_personal_departed_owner(self):
        _views, findings = run_csv(
            make_csv([row(view_type="personal", groups="",
                          owner="Alex Rivera")]),
            departed={"alex rivera", "sam ortiz"})
        errors = checks(findings, "departed-owner")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_departed_match_case_insensitive(self):
        _views, findings = run_csv(
            make_csv([row(view_type="personal", groups="",
                          owner="ALEX RIVERA")]),
            departed={"alex rivera"})
        self.assertTrue(has_check(findings, "departed-owner"))

    def test_personal_current_owner_clean(self):
        _views, findings = run_csv(
            make_csv([row(view_type="personal", groups="",
                          owner="Maya Chen")]),
            departed={"alex rivera"})
        self.assertFalse(has_check(findings, "departed-owner"))

    def test_shared_departed_owner_not_flagged(self):
        _views, findings = run_csv(
            make_csv([row(owner="Alex Rivera")]),
            departed={"alex rivera"})
        self.assertFalse(has_check(findings, "departed-owner"))

    def test_departed_skipped_without_file(self):
        _views, findings = run_csv(make_csv([
            row(view_type="personal", groups="",
                owner="Alex Rivera")]))
        self.assertFalse(has_check(findings, "departed-owner"))


class TestOversized(unittest.TestCase):
    def test_oversized_warning(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="1001")]))
        warnings = checks(findings, "oversized-view")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].severity, "warning")

    def test_oversized_boundary_exactly_1000_passes(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="1000")]))
        self.assertFalse(has_check(findings, "oversized-view"))

    def test_oversized_custom_limit(self):
        _views, findings = run_csv(
            make_csv([row(ticket_count="150")]), max_tickets=100)
        self.assertTrue(has_check(findings, "oversized-view"))
        _views, findings = run_csv(
            make_csv([row(ticket_count="100")]), max_tickets=100)
        self.assertFalse(has_check(findings, "oversized-view"))

    def test_oversized_inactive_skipped(self):
        _views, findings = run_csv(make_csv(
            [row(active="false", ticket_count="5000")]))
        self.assertFalse(has_check(findings, "oversized-view"))


class TestSortField(unittest.TestCase):
    def test_no_sort_warning(self):
        _views, findings = run_csv(make_csv(
            [row(sort_field="")]))
        warnings = checks(findings, "no-sort-field")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].severity, "warning")

    def test_no_sort_inactive_still_flagged(self):
        _views, findings = run_csv(make_csv(
            [row(active="false", sort_field="")]))
        self.assertTrue(has_check(findings, "no-sort-field"))

    def test_sort_by_updated_warning(self):
        _views, findings = run_csv(make_csv(
            [row(sort_field="updated")]))
        self.assertTrue(has_check(findings, "sort-by-updated"))

    def test_sort_by_updated_at_warning(self):
        _views, findings = run_csv(make_csv(
            [row(sort_field="updated_at")]))
        self.assertTrue(has_check(findings, "sort-by-updated"))

    def test_sort_by_sla_clean(self):
        _views, findings = run_csv(make_csv(
            [row(sort_field="next_sla_breach")]))
        self.assertFalse(has_check(findings, "sort-by-updated"))
        self.assertFalse(has_check(findings, "no-sort-field"))

    def test_sort_by_created_clean(self):
        _views, findings = run_csv(make_csv([row()]))
        self.assertFalse(has_check(findings, "sort-by-updated"))


class TestBadData(unittest.TestCase):
    def test_malformed_row(self):
        text = HEADER + "\n" + "V-1,Test view,shared\n"
        views, findings = run_csv(text)
        self.assertEqual(len(views), 0)
        self.assertEqual(
            len(checks(findings, "malformed-row")), 1)

    def test_empty_title(self):
        _views, findings = run_csv(make_csv(
            [row(view_title="")]))
        self.assertEqual(len(_views), 0)
        self.assertEqual(len(checks(findings, "empty-title")), 1)

    def test_duplicate_view_id(self):
        _views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-1", view_title="Copy",
                conditions="status=pending"),
        ]))
        self.assertEqual(
            len(checks(findings, "duplicate-view-id")), 1)

    def test_invalid_view_type(self):
        _views, findings = run_csv(make_csv(
            [row(view_type="public")]))
        errors = checks(findings, "invalid-view-type")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].severity, "error")

    def test_invalid_count(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="abc")]))
        self.assertEqual(
            len(checks(findings, "invalid-count")), 1)

    def test_negative_count(self):
        _views, findings = run_csv(make_csv(
            [row(ticket_count="-3")]))
        self.assertEqual(
            len(checks(findings, "invalid-count")), 1)

    def test_invalid_timestamp(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="yesterday")]))
        self.assertEqual(
            len(checks(findings, "invalid-timestamp")), 1)

    def test_future_timestamp(self):
        _views, findings = run_csv(make_csv(
            [row(last_used_at="2027-01-15")]))
        errors = checks(findings, "future-timestamp")
        self.assertEqual(len(errors), 1)

    def test_invalid_flag(self):
        _views, findings = run_csv(make_csv(
            [row(active="maybe")]))
        self.assertEqual(len(checks(findings, "invalid-flag")), 1)

    def test_invalid_conditions(self):
        _views, findings = run_csv(make_csv(
            [row(conditions="status")]))
        self.assertEqual(
            len(checks(findings, "invalid-conditions")), 1)

    def test_invalid_conditions_match(self):
        _views, findings = run_csv(make_csv(
            [row(conditions_match="sometimes")]))
        self.assertEqual(
            len(checks(findings, "invalid-conditions-match")), 1)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            doctor.parse_csv_text("", AS_OF)

    def test_no_view_id_column(self):
        text = "title,type\nTest view,shared\n"
        with self.assertRaises(ValueError):
            doctor.parse_csv_text(text, AS_OF)

    def test_blank_rows_skipped(self):
        text = make_csv([row()]) + "\n\n"
        views, findings = run_csv(text)
        self.assertEqual(len(views), 1)
        self.assertEqual(len(findings), 0)


class TestSummary(unittest.TestCase):
    def test_summary_counts_by_type_and_status(self):
        views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Personal",
                view_type="personal", groups="",
                conditions="status=pending"),
            row(view_id="V-3", view_title="Inactive",
                active="false", conditions="status=solved"),
        ]))
        summary = doctor.summarize(views, findings, AS_OF)
        self.assertEqual(summary["views"], 3)
        self.assertEqual(summary["shared"], 2)
        self.assertEqual(summary["personal"], 1)
        self.assertEqual(summary["active"], 2)
        self.assertEqual(summary["inactive"], 1)

    def test_summary_totals_and_largest(self):
        views, findings = run_csv(make_csv([
            row(view_id="V-1", ticket_count="10"),
            row(view_id="V-2", view_title="Big",
                ticket_count="500", conditions="status=pending"),
        ]))
        summary = doctor.summarize(views, findings, AS_OF)
        self.assertEqual(summary["total_tickets"], 510)
        self.assertEqual(summary["average_tickets"], 255.0)
        self.assertEqual(summary["largest_view"]["view"], "V-2")

    def test_per_view_table_riskiest_first(self):
        views, findings = run_csv(make_csv([
            row(view_id="V-1"),
            row(view_id="V-2", view_title="Empty",
                ticket_count="0", conditions="status=pending"),
        ]))
        summary = doctor.summarize(views, findings, AS_OF)
        self.assertEqual(summary["per_view"][0]["view"], "V-2")
        self.assertEqual(summary["per_view"][0]["score"], 10)
        self.assertEqual(summary["per_view"][0]["risk"], "MEDIUM")
        self.assertEqual(summary["per_view"][1]["risk"], "LOW")

    def test_risk_levels(self):
        self.assertEqual(doctor.risk_level(20), "HIGH")
        self.assertEqual(doctor.risk_level(19), "MEDIUM")
        self.assertEqual(doctor.risk_level(6), "MEDIUM")
        self.assertEqual(doctor.risk_level(5), "LOW")
        self.assertEqual(doctor.risk_level(0), "LOW")

    def test_json_output(self):
        views, findings = run_csv(make_csv([row()]))
        summary = doctor.summarize(views, findings, AS_OF)
        report = json.loads(
            doctor.render_json(views, findings, summary))
        self.assertEqual(report["views"], 1)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["per_view"][0]["view"], "V-1")

    def test_text_output_clean_message(self):
        views, findings = run_csv(make_csv([row()]))
        summary = doctor.summarize(views, findings, AS_OF)
        text = doctor.render_text(views, findings, summary)
        self.assertIn("All views clean.", text)
        self.assertIn("Views: 1, shared: 1", text)


class TestCli(unittest.TestCase):
    def run_main(self, argv, stdin_text=None):
        """Run main with argv, capturing stdout and stderr."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        old_stdout, old_stderr, old_stdin = (
            sys.stdout, sys.stderr, sys.stdin)
        sys.stdout, sys.stderr = stdout, stderr
        if stdin_text is not None:
            sys.stdin = io.StringIO(stdin_text)
        try:
            code = doctor.main(argv)
        finally:
            sys.stdout, sys.stderr, sys.stdin = (
                old_stdout, old_stderr, old_stdin)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_sample_check_exit_1(self):
        code, out, _err = self.run_main([
            os.path.join(EXAMPLES, "sample.csv"),
            "--groups-file", os.path.join(EXAMPLES, "groups.txt"),
            "--fields-file", os.path.join(EXAMPLES, "fields.txt"),
            "--departed-agents",
            os.path.join(EXAMPLES, "departed-agents.txt"),
            "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("findings: 26, errors: 16, warnings: 10",
                      out)

    def test_cli_clean_exit_0(self):
        code, out, _err = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 0)
        self.assertIn("All views clean.", out)

    def test_cli_warnings_only_check_and_strict(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, _out, _err = self.run_main(
            [path, "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 0)
        code, _out, _err = self.run_main(
            [path, "--as-of", "2026-12-06", "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_cli_json(self):
        code, out, _err = self.run_main([
            os.path.join(EXAMPLES, "clean.csv"),
            "--as-of", "2026-12-06", "--json"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["views"], 5)
        self.assertEqual(report["findings"], [])

    def test_cli_out_file(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        out_path = "/tmp/zendesk-view-doctor-test-out.txt"
        code, _out, _err = self.run_main(
            [path, "--as-of", "2026-12-06", "--out", out_path])
        self.assertEqual(code, 0)
        with open(out_path, encoding="utf-8") as handle:
            self.assertIn("All views clean.", handle.read())
        os.remove(out_path)

    def test_cli_stdin(self):
        code, out, _err = self.run_main(
            ["-", "--as-of", "2026-12-06"],
            stdin_text=make_csv([row()]))
        self.assertEqual(code, 0)
        self.assertIn("All views clean.", out)

    def test_cli_bad_as_of(self):
        code, _out, err = self.run_main(
            [os.path.join(EXAMPLES, "clean.csv"),
             "--as-of", "not a date"])
        self.assertEqual(code, 2)
        self.assertIn("not a readable date", err)

    def test_cli_negative_idle_days(self):
        code, _out, err = self.run_main(
            [os.path.join(EXAMPLES, "clean.csv"),
             "--idle-days", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("--idle-days", err)

    def test_cli_negative_max_tickets(self):
        code, _out, err = self.run_main(
            [os.path.join(EXAMPLES, "clean.csv"),
             "--max-tickets", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("--max-tickets", err)

    def test_cli_missing_csv(self):
        code, _out, err = self.run_main(["/nonexistent.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_cli_missing_groups_file(self):
        code, _out, err = self.run_main(
            [os.path.join(EXAMPLES, "clean.csv"),
             "--groups-file", "/nonexistent/groups.txt"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_cli_flag_variations(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        base = [path, "--groups-file",
                os.path.join(EXAMPLES, "groups.txt"),
                "--fields-file",
                os.path.join(EXAMPLES, "fields.txt"),
                "--departed-agents",
                os.path.join(EXAMPLES, "departed-agents.txt"),
                "--as-of", "2026-12-06"]
        code, out, _err = self.run_main(base + ["--idle-days", "30"])
        self.assertEqual(code, 0)
        self.assertIn("findings: 27, errors: 16, warnings: 11",
                      out)
        code, out, _err = self.run_main(
            base + ["--max-tickets", "100"])
        self.assertEqual(code, 0)
        self.assertIn("findings: 33, errors: 16, warnings: 17",
                      out)


class TestSampleFiles(unittest.TestCase):
    def load_sample(self, extra_args):
        views, findings = doctor.parse_csv(
            os.path.join(EXAMPLES, "sample.csv"), AS_OF)
        groups = doctor.load_names(
            os.path.join(EXAMPLES, "groups.txt"))
        fields = doctor.load_names(
            os.path.join(EXAMPLES, "fields.txt"))
        departed = doctor.load_names(os.path.join(
            EXAMPLES, "departed-agents.txt"))
        findings = findings + doctor.audit(
            views, AS_OF, groups=groups, fields=fields,
            departed=departed, **extra_args)
        return views, findings

    def test_sample_counts(self):
        views, findings = self.load_sample({})
        self.assertEqual(len(views), 32)
        self.assertEqual(len(findings), 26)
        errors = [item for item in findings
                  if item.severity == "error"]
        warnings = [item for item in findings
                    if item.severity == "warning"]
        self.assertEqual(len(errors), 16)
        self.assertEqual(len(warnings), 10)

    def test_sample_without_reference_files(self):
        views, findings = doctor.parse_csv(
            os.path.join(EXAMPLES, "sample.csv"), AS_OF)
        findings = findings + doctor.audit(views, AS_OF)
        self.assertEqual(len(findings), 22)
        errors = [item for item in findings
                  if item.severity == "error"]
        self.assertEqual(len(errors), 12)

    def test_sample_boundaries_pass(self):
        views, findings = self.load_sample({})
        by_view = {}
        for item in findings:
            by_view.setdefault(item.view, []).append(item)
        self.assertNotIn("V-128", by_view)
        self.assertNotIn("V-130", by_view)
        self.assertEqual(
            [item.check for item in by_view["V-129"]],
            ["idle-view"])
        self.assertEqual(
            [item.check for item in by_view["V-131"]],
            ["oversized-view"])

    def test_sample_headline_cases(self):
        views, findings = self.load_sample({})
        by_view = {}
        for item in findings:
            by_view.setdefault(item.view, []).append(item)
        self.assertEqual(
            sorted(item.check for item in by_view["V-111"]),
            ["impossible-conditions", "zero-tickets"])
        self.assertEqual(
            [item.check for item in by_view["V-107"]],
            ["duplicate-view"])
        self.assertEqual(
            [item.check for item in by_view["V-108"]],
            ["near-duplicate-view"])
        self.assertEqual(
            [item.check for item in by_view["V-116"]],
            ["departed-owner"])
        self.assertEqual(
            [item.check for item in by_view["V-117"]],
            ["oversized-view"])
        self.assertEqual(by_view.get("V-120", []), [])

    def test_clean_file(self):
        views, findings = doctor.parse_csv(
            os.path.join(EXAMPLES, "clean.csv"), AS_OF)
        groups = doctor.load_names(
            os.path.join(EXAMPLES, "groups.txt"))
        fields = doctor.load_names(
            os.path.join(EXAMPLES, "fields.txt"))
        departed = doctor.load_names(os.path.join(
            EXAMPLES, "departed-agents.txt"))
        findings = findings + doctor.audit(
            views, AS_OF, groups=groups, fields=fields,
            departed=departed)
        self.assertEqual(len(views), 5)
        self.assertEqual(len(findings), 0)

    def test_warnings_only_file(self):
        views, findings = doctor.parse_csv(
            os.path.join(EXAMPLES, "warnings-only.csv"), AS_OF)
        findings = findings + doctor.audit(views, AS_OF)
        self.assertEqual(len(views), 3)
        self.assertEqual(len(findings), 3)
        self.assertTrue(all(item.severity == "warning"
                            for item in findings))


if __name__ == "__main__":
    unittest.main()
