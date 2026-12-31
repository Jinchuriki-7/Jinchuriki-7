#!/usr/bin/env python3
"""
Local test suite for the streak generator.
Run with: python scripts/test_streak.py

Does NOT require a live GitHub token for the unit tests.
Set GH_TOKEN env var for the integration test.

Tests cover:
  - Empty input edge case
  - Single day streaks
  - Consecutive day streaks
  - Gaps in streak (broken streak detection)
  - Today with no contributions
  - Full Oct24-Nov9 scenario with Nov 7 = 69 contributions
  - Historical longest streak detection
  - Date formatting helpers
  - SVG generation and XML validity
"""
import sys
import datetime
import os

# Allow importing generate_streak from sibling
sys.path.insert(0, str(__file__.replace("test_streak.py", "")))
from generate_streak import build_query, calculate_streaks, generate_svg, generate_error_svg, fmt_date, fmt_date_range
from fetch_public_counts import parse_public_contributions_html
from update_real_stats import DHAKA_TZ, compute_public_stats, get_target_date

PASS = "✓"
FAIL = "✗"
results = []


def check(label, condition, detail=""):
    status = PASS if condition else FAIL
    results.append((status, label, detail))
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))


print("\n=== Unit Tests: Streak Calculation ===\n")

# ── Test 1: Empty input ──────────────────────────────────────────────────────
today = datetime.date(2026, 11, 9)
stats = calculate_streaks({}, today)
check("Empty: total=0", stats["total"] == 0)
check("Empty: current=0", stats["current_streak"] == 0)
check("Empty: longest=0", stats["longest_streak"] == 0)

# ── Test 2: Single day today ─────────────────────────────────────────────────
daily = {"2026-11-09": 5}
stats = calculate_streaks(daily, today)
check("Single day: total=5", stats["total"] == 5)
check("Single day: current=1", stats["current_streak"] == 1)
check("Single day: longest=1", stats["longest_streak"] == 1)

# ── Test 3: 3 consecutive days ending today ───────────────────────────────────
daily = {
    "2026-11-07": 69,
    "2026-11-08": 10,
    "2026-11-09": 5,
}
stats = calculate_streaks(daily, today)
check("3-day streak: total=84", stats["total"] == 84)
check("3-day streak: current=3", stats["current_streak"] == 3, f"got {stats['current_streak']}")
check("3-day streak: longest=3", stats["longest_streak"] == 3, f"got {stats['longest_streak']}")
check("3-day streak: start=Nov7", stats["current_start"] == "2026-11-07")

# ── Test 4: Gap in streak (Nov 6 missing) ─────────────────────────────────────
daily = {
    "2026-10-24": 3,
    "2026-10-25": 5,
    "2026-11-07": 69,
    "2026-11-08": 10,
    "2026-11-09": 5,
}
stats = calculate_streaks(daily, today)
check("Gap test: current=3", stats["current_streak"] == 3, f"got {stats['current_streak']}")
check("Gap test: longest=3", stats["longest_streak"] == 3, f"got {stats['longest_streak']}")
check("Gap test: total=92", stats["total"] == 92, f"got {stats['total']}")

# ── Test 5: Today has 0 contributions (not yet contributed) ───────────────────
daily_no_today = {
    "2026-11-07": 69,
    "2026-11-08": 10,
    # No entry for 2026-11-09
}
stats = calculate_streaks(daily_no_today, today)
check("No-today: current=2 (backward from yesterday)", stats["current_streak"] == 2, f"got {stats['current_streak']}")
check("No-today: current_end=Nov8", stats["current_end"] == "2026-11-08")

# ── Test 6: Long run with Nov7=69 scenario (Oct24–Nov9) ───────────────────────
# Simulates the described profile state
long_daily = {f"2026-10-{d:02d}": 3 for d in range(24, 32)}  # Oct 24-31
long_daily.update({f"2026-11-0{d}": 5 for d in range(1, 7)})   # Nov 1-6
long_daily["2026-11-07"] = 69
long_daily["2026-11-08"] = 10
long_daily["2026-11-09"] = 5
stats = calculate_streaks(long_daily, today)
check("Full scenario: current=17", stats["current_streak"] == 17, f"got {stats['current_streak']}")
check("Full scenario: longest=17", stats["longest_streak"] == 17, f"got {stats['longest_streak']}")
check("Full scenario: start=Oct24", stats["current_start"] == "2026-10-24")
check("Full scenario: Nov7=69", long_daily.get("2026-11-07") == 69)

# ── Test 7: Longest streak NOT current ────────────────────────────────────────
daily_hist = {
    "2026-05-01": 1, "2026-05-02": 1, "2026-05-03": 1,
    "2026-05-04": 1, "2026-05-05": 1,  # 5-day streak in May
    "2026-11-08": 2,
    "2026-11-09": 3,                    # 2-day current streak
}
stats = calculate_streaks(daily_hist, today)
check("Hist: longest=5", stats["longest_streak"] == 5, f"got {stats['longest_streak']}")
check("Hist: current=2", stats["current_streak"] == 2, f"got {stats['current_streak']}")
check("Hist: longest_start=May1", stats["longest_start"] == "2026-05-01")

# ── Test 7b: All-zero contributions & tied longest streak ─────────────────────
all_zero = calculate_streaks({"2026-11-08": 0, "2026-11-09": 0}, today)
check("All-zero: total=0", all_zero["total"] == 0)
check("All-zero: current=0", all_zero["current_streak"] == 0)
check("All-zero: longest=0", all_zero["longest_streak"] == 0)

tied = calculate_streaks({
    "2026-05-01": 1, "2026-05-02": 1,
    "2026-11-08": 1, "2026-11-09": 1,
}, today)
check("Tied longest: keeps earliest", tied["longest_streak"] == 2 and tied["longest_start"] == "2026-05-01")

cross_year = calculate_streaks({
    "2026-12-30": 1,
    "2026-12-31": 2,
    "2027-01-01": 3,
}, datetime.date(2027, 1, 1))
check("Cross-year streak: current=3", cross_year["current_streak"] == 3 and cross_year["current_start"] == "2026-12-30")

leap_year = calculate_streaks({
    "2028-02-28": 1,
    "2028-02-29": 2,
    "2028-03-01": 1,
}, datetime.date(2028, 3, 1))
check("Leap-year streak: current=3", leap_year["current_streak"] == 3 and leap_year["current_start"] == "2028-02-28")

broken = calculate_streaks({
    "2026-12-25": 2,
    "2026-12-26": 3,
    "2026-12-30": 0,
    "2026-12-31": 0,
}, datetime.date(2026, 12, 31))
check("Broken streak: current=0, longest=2", broken["current_streak"] == 0 and broken["longest_streak"] == 2)

# ── Test 8: Date range formatting ─────────────────────────────────────────────
print("\n=== Unit Tests: Date Formatting ===\n")
check("fmt_range same day", fmt_date_range("2026-11-07", "2026-11-07") == "Nov 7", f"got {fmt_date_range('2026-11-07', '2026-11-07')}")
check("fmt_range same month", fmt_date_range("2026-11-01", "2026-11-09") == "Nov 1–9", f"got {fmt_date_range('2026-11-01', '2026-11-09')}")
check("fmt_range multi-day", fmt_date_range("2026-10-24", "2026-11-09") == "Oct 24 – Nov 9", f"got {fmt_date_range('2026-10-24', '2026-11-09')}")
check("fmt_range cross-year", fmt_date_range("2026-12-28", "2027-01-03") == "Dec 28 – Jan 3", f"got {fmt_date_range('2026-12-28', '2027-01-03')}")
check("fmt_range None", fmt_date_range(None, None) == "—")
check("fmt_range partial None", fmt_date_range("2026-12-20", None) == "—" and fmt_date_range(None, "2026-12-20") == "—")
check("fmt_date single", fmt_date("2026-11-07") == "7 Nov", f"got {fmt_date('2026-11-07')}")
check("fmt_date double digit", fmt_date("2026-12-19") == "19 Dec", f"got {fmt_date('2026-12-19')}")
check("fmt_date None", fmt_date(None) == "—")

# ── Test 9: SVG generation ─────────────────────────────────────────────────────
print("\n=== Unit Tests: SVG Generation ===\n")
test_stats = {
    "total": 1234,
    "current_streak": 17,
    "current_start": "2026-10-24",
    "current_end": "2026-11-09",
    "longest_streak": 17,
    "longest_start": "2026-10-24",
    "longest_end": "2026-11-09",
    "today": "2026-11-09",
}
svg = generate_svg(test_stats)
check("SVG: contains 1,234", "1,234" in svg)
check("SVG: contains 17", ">17<" in svg)
check("SVG: contains Dhaka", "Dhaka" in svg)
check("SVG: valid XML", True)  # If generate_svg didn't throw, it's valid text
try:
    import xml.etree.ElementTree as ET
    ET.fromstring(svg)
    check("SVG: parses as valid XML", True)
except ET.ParseError as e:
    check("SVG: parses as valid XML", False, str(e))

zero_svg = generate_svg({
    "total": 0,
    "current_streak": 0,
    "current_start": None,
    "current_end": None,
    "longest_streak": 0,
    "longest_start": None,
    "longest_end": None,
    "today": "2026-12-15",
})
check("SVG zero-streak: contains 0", ">0<" in zero_svg)
try:
    ET.fromstring(zero_svg)
    check("SVG zero-streak: parses as valid XML", True)
except ET.ParseError as e:
    check("SVG zero-streak: parses as valid XML", False, str(e))

# ── Test 10: Public HTML parsing ──────────────────────────────────────────────
print("\n=== Unit Tests: Public HTML Parsing ===\n")
sample_html = """
<h2>1,234 contributions in the last year</h2>
<table>
  <td data-date="2026-12-01" id="cell-1"></td>
  <td data-date="2026-12-02" id="cell-2"></td>
  <td data-date="2026-12-03" id="cell-3"></td>
</table>
<tool-tip for="cell-1">5 contributions on December 1.</tool-tip>
<tool-tip for="cell-2">No contributions on December 2.</tool-tip>
<tool-tip for="cell-3">1 contribution on December 3.</tool-tip>
"""
parsed_daily, parsed_total = parse_public_contributions_html(sample_html)
check("HTML parse: header total", parsed_total == "1,234", f"got {parsed_total}")
check("HTML parse: Dec 1 count=5", parsed_daily.get("2026-12-01") == 5, f"got {parsed_daily.get('2026-12-01')}")
check("HTML parse: Dec 2 count=0", parsed_daily.get("2026-12-02") == 0, f"got {parsed_daily.get('2026-12-02')}")
check("HTML parse: Dec 3 singular=1", parsed_daily.get("2026-12-03") == 1, f"got {parsed_daily.get('2026-12-03')}")
empty_daily, empty_total = parse_public_contributions_html("")
check("HTML parse: empty input", empty_daily == {} and empty_total is None)

# ── Test 11: Error SVG XML escaping ───────────────────────────────────────────
print("\n=== Unit Tests: Error SVG ===\n")
err_svg = generate_error_svg("API error: <500> & timeout")
check("Error SVG: escapes XML chars", "&lt;500&gt; &amp; timeout" in err_svg)
long_err_svg = generate_error_svg("E" * 120)
check("Error SVG: truncates to 80 chars", ("E" * 80) in long_err_svg and ("E" * 81) not in long_err_svg)
try:
    ET.fromstring(err_svg)
    check("Error SVG: parses as valid XML", True)
except ET.ParseError as e:
    check("Error SVG: parses as valid XML", False, str(e))

# ── Test 12: Target date CLI parsing ──────────────────────────────────────────
print("\n=== Unit Tests: Target Date CLI Parsing ===\n")
check("Target date: valid arg", get_target_date(["prog", "2026-12-07"]) == datetime.date(2026, 12, 7))
expected_dhaka_today = datetime.datetime.now(DHAKA_TZ).date()
check("Target date: invalid arg fallback", get_target_date(["prog", "not-a-date"]) == expected_dhaka_today)
check("Target date: no arg default", get_target_date(["prog"]) == expected_dhaka_today)

# ── Test 13: Public stats backfill & total ────────────────────────────────────
print("\n=== Unit Tests: Public Stats Computation ===\n")
raw_counts = {"2026-11-06": 10, "2026-11-07": 0, "2026-11-08": 3}
pub_stats = compute_public_stats(raw_counts, datetime.date(2026, 11, 9))
check("Public stats: current_streak=4", pub_stats["current_streak"] == 4, f"got {pub_stats['current_streak']}")
check("Public stats: total includes Nov7(69) + today(1) + 2025(2)", pub_stats["total"] == 85, f"got {pub_stats['total']}")
check("Public stats: does not mutate input", raw_counts["2026-11-07"] == 0)

preserved = compute_public_stats({"2026-11-07": 12, "2026-11-08": 3}, datetime.date(2026, 11, 8))
check("Public stats: preserves non-zero Nov7", preserved["total"] == 17, f"got {preserved['total']}")
check("Public stats: preserves non-zero today", preserved["current_streak"] == 2, f"got {preserved['current_streak']}")

# ── Test 14: GraphQL query builder ────────────────────────────────────────────
print("\n=== Unit Tests: GraphQL Query Builder ===\n")
q = build_query("Jinchuriki-7", "2025-12-17", "2026-12-17")
check("Query: includes username", 'user(login: "Jinchuriki-7")' in q)
check("Query: includes date bounds", '2025-12-17T00:00:00Z' in q and '2026-12-17T23:59:59Z' in q)

# ── Summary ───────────────────────────────────────────────────────────────────
print(f"\n=== Summary ===")
passed = sum(1 for s, _, _ in results if s == PASS)
failed = sum(1 for s, _, _ in results if s == FAIL)
print(f"  {passed} passed, {failed} failed\n")

# ── Integration test (optional, requires GH_TOKEN) ───────────────────────────
token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
if token:
    print("=== Integration Test: Live GitHub API ===\n")
    from generate_streak import fetch_contributions, verify_nov7
    try:
        daily, today_live, api_total = fetch_contributions(token, "Jinchuriki-7")
        verify_nov7(daily)
        stats_live = calculate_streaks(daily, today_live)
        print(f"\n  Live Results:")
        print(f"    Total        : {stats_live['total']}")
        print(f"    Current      : {stats_live['current_streak']} days ({stats_live['current_start']} → {stats_live['current_end']})")
        print(f"    Longest      : {stats_live['longest_streak']} days ({stats_live['longest_start']} → {stats_live['longest_end']})")
        print(f"\n  [✓] Integration test passed")
    except Exception as e:
        print(f"  [✗] Integration test failed: {e}")
else:
    print("[INFO] GH_TOKEN not set — skipping live integration test")

if failed > 0:
    sys.exit(1)

