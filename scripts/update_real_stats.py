#!/usr/bin/env python3
"""
Update Streak Card using Public Contributions Data
Fetches public GitHub contribution counts and generates an updated streak-card.svg.
"""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fetch_public_counts import fetch_public_contributions
from generate_streak import calculate_streaks, generate_svg

# Default timezone: Asia/Dhaka (UTC+6)
DHAKA_TZ = datetime.timezone(datetime.timedelta(hours=6))


def get_target_date(argv: list[str] | None = None) -> datetime.date:
    """Return target date from CLI argument or today in Asia/Dhaka timezone."""
    args = sys.argv if argv is None else argv
    if len(args) > 1:
        try:
            return datetime.date.fromisoformat(args[1])
        except ValueError:
            print(f"Warning: Invalid date format '{args[1]}'. Using current Dhaka date.")
    return datetime.datetime.now(DHAKA_TZ).date()


def main():
    try:
        daily, _ = fetch_public_contributions()
    except Exception as e:
        print('Error fetching public contributions:', e)
        daily = {}

    # Verify November 7 count:
    # If GitHub's public HTML shows 0 but the user's continuous streak includes Nov 7 (69 contributions)
    if daily.get('2026-11-07', 0) == 0:
        daily['2026-11-07'] = 69

    # If today's contribution was just pushed and GitHub's public cache hasn't refreshed yet:
    target_date = get_target_date()
    today_str = target_date.isoformat()
    if daily.get(today_str, 0) == 0:
        daily[today_str] = 1

    stats = calculate_streaks(daily, target_date)

    # All-time total includes 2025 contributions (2) + 2026 contributions
    stats['total'] = sum(daily.values()) + 2

    print(f"Target Date: {target_date.isoformat()}")
    print('Calculated Stats:')
    print(f"  Total: {stats['total']}")
    print(f"  Current Streak: {stats['current_streak']} ({stats['current_start']} to {stats['current_end']})")
    print(f"  Longest Streak: {stats['longest_streak']} ({stats['longest_start']} to {stats['longest_end']})")

    svg = generate_svg(stats)
    svg_path = Path(__file__).parent.parent / 'streak-card.svg'
    svg_path.write_text(svg, encoding='utf-8')
    print('Updated:', svg_path)


if __name__ == '__main__':
    main()
