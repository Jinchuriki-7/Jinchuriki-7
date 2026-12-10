#!/usr/bin/env python3
"""
Inspect and verify public contributions data directly from GitHub profile.
"""

import re
import sys
import urllib.request


def parse_public_contributions_html(html: str) -> tuple[dict[str, int], str | None]:
    """Parse daily contribution counts and total-in-last-year text from GitHub HTML."""
    m_total = re.search(r'([\d,]+)\s+contributions\s+in\s+the\s+last\s+year', html)
    header_total = m_total.group(1) if m_total else None

    tds = re.findall(r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"', html)
    tooltips = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>', html, re.DOTALL))

    daily = {}
    for date_str, comp_id in tds:
        tip = tooltips.get(comp_id, '')
        cnt_match = re.search(r'(\d+)\s+contribution', tip)
        daily[date_str] = int(cnt_match.group(1)) if cnt_match else 0

    return daily, header_total


def fetch_public_contributions(username: str = 'Jinchuriki-7') -> tuple[dict[str, int], str | None]:
    """Fetch daily public contribution counts and total-in-last-year text from GitHub."""
    url = f'https://github.com/users/{username}/contributions'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode('utf-8')

    return parse_public_contributions_html(html)


def main():
    username = sys.argv[1] if len(sys.argv) > 1 else 'Jinchuriki-7'
    try:
        daily, header_total = fetch_public_contributions(username)
        if header_total:
            print(f'Total in last year header: {header_total}')

        print(f'Total dates parsed: {len(daily)}')
        print(f'Sum of parsed counts: {sum(daily.values())}')
        sorted_dates = sorted(daily.keys())
        print('Recent 10 days:')
        for d in sorted_dates[-10:]:
            print(f'  {d}: {daily[d]} contributions')
    except Exception as e:
        print(f'Error fetching contributions: {e}')


if __name__ == '__main__':
    main()
