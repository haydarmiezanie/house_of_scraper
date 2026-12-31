"""Collect posts about brands on X and fill the "Templat postingan" sheet of a requirements workbook.

Usage: python x_posts.py "Kebutuhan data uji.xlsx" [--plan searches/tahap2.yaml]

The searches and the number of posts per brand come from the "Kata kunci" sheet of that workbook, or from the
parts of a plan file. Each group of a plan gets its own workbook. Posts are saved after every page: run the
same command again to continue where it stopped.
"""
import argparse
import csv
import re
from datetime import datetime
from pathlib import Path

import yaml
from openpyxl import load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from x_comments import JAKARTA, pause_between_pages, read_rows, search_x, text_of, tweet_in

COLUMNS = ['Brand', 'Platform', 'Tanggal', 'Judul', 'Teks postingan', 'Link', 'Akun penulis', 'Kata kunci', 'Kelompok']
CSV_FILE = Path('result/csv/x_posts.csv')
TEMPLATE_SHEET = 'Templat postingan'
# The requirements let these brands go back to 2023, because few people write about them.
OWN_BRANDS = ('Richeese Factory', 'Nabati Snack', 'Pinus Merah Abadi')
OFFICIAL_ACCOUNTS = {'hokben', 'kfcindonesia', 'mcdonalds_id', 'nabati_id', 'nabati_official', 'temannabati', 'rf_idn', 'richeesefactor',
                     'pinus_merah', 'infopinusmerah', 'pizzahut_id', 'pizzahutindo', 'phd_id'}


def read_searches(workbook):
    """Returns (brand, query, number of posts) for every X search in the requirements workbook."""
    rows = load_workbook(workbook, read_only=True)['Kata kunci'].iter_rows(max_col=4, values_only=True)
    searches = []
    for source, brand, query, target in rows:
        if source == 'X':
            query = query.replace('lang:id', 'lang:in')  # X's own code for Indonesian; lang:id finds nothing
            if brand in OWN_BRANDS:
                query = query.replace('since:2025-01-01', 'since:2023-01-01')
            searches.append((brand, query, int(target)))
    return searches


def keywords_in(text, query):
    """Returns the search words found in the text, for example "richeese kecewa, basi"; empty without the brand."""
    groups = [[word.strip('" ') for word in group.split(' OR ')] for group in re.findall(r'\(([^)]*)\)', query)]
    brand_words, issue_words = (groups + [[]])[:2]
    text = ' '.join(re.sub("['\u2019]", '', text.lower()).split())
    brand = next((word for word in brand_words if word.lower() in text), None)
    return f"{brand} {', '.join(word for word in issue_words if word.lower() in text)}".strip() if brand else ''


def is_result(entry):
    """Tells posts found by the search apart from ads and page cursors."""
    return entry.get('entry_id', '').startswith('tweet-') and bool(tweet_in(entry))


def post_row(entry, brand, query, group='Isu'):
    """Returns the template row for a search entry, or None for ads, replies and posts by the brands.

    X also matches account names, so a post that does not name the brand in its text is left out too.
    """
    tweet = tweet_in(entry)
    if not is_result(entry) or (tweet.get('reply_to_results') or {}).get('rest_id'):
        return None
    user = tweet['core']['user_results']['result']['core']['screen_name']
    text = text_of(tweet)
    keywords = keywords_in(text, query)
    if user.lower() in OFFICIAL_ACCOUNTS or not keywords:
        return None
    return {
        'Brand': brand,
        'Platform': 'X',
        'Tanggal': datetime.fromtimestamp(tweet['details']['created_at_ms'] / 1000, JAKARTA).strftime('%Y-%m-%d'),
        'Judul': '',
        'Teks postingan': text,
        'Link': f"https://x.com/{user}/status/{tweet['rest_id']}",
        'Akun penulis': user,
        'Kata kunci': keywords,
        'Kelompok': group,
    }


def post_id(row):
    return int(row['Link'].rsplit('/', 1)[1])


def append_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new_file = not path.exists()
    with path.open('a', encoding='utf-8-sig' if is_new_file else 'utf-8', newline='') as file:
        writer = csv.DictWriter(file, COLUMNS)
        if is_new_file:
            writer.writeheader()
        writer.writerows(rows)


def collect_section(searches, total, path, group, known=(), search=search_x, pause=pause_between_pages):
    """Adds posts to the CSV, one page per brand in turn, until it holds `total` rows or none are left.

    Posts whose link is in `known` are left out.
    """
    rows = read_rows(path)
    seen = {row['Link'] for row in rows}
    count, first, active = len(rows), True, list(searches)
    oldest = {brand: min((post_id(row) for row in rows if row['Brand'] == brand), default=None) for brand, _ in searches}
    while active and count < total:
        for brand, query in list(active):
            if count >= total:
                break
            if not first:
                pause()
            first = False
            entries = search(query, oldest[brand])
            ids = [int(tweet_in(entry)['rest_id']) for entry in entries if is_result(entry)]
            if not ids or (oldest[brand] and min(ids) >= oldest[brand]):
                active.remove((brand, query))
                print(f'{path.stem}: {brand} has no more posts', flush=True)
                continue
            oldest[brand] = min(ids)
            found = [row for row in (post_row(entry, brand, query, group) for entry in entries) if row]
            new = [row for row in found if row['Link'] not in seen and row['Link'] not in known][:total - count]
            append_rows(path, new)
            seen.update(row['Link'] for row in new)
            count += len(new)
            print(f'{path.stem}: {brand} +{len(new)} ({count} of {total})', flush=True)


def collect_plan(plan, workbook):
    """Collects every part of a plan and writes one workbook per group.

    Complaints that an earlier run or part already found are left out. Random posts are kept as they come,
    because leaving out known complaints would make them look better than they are.
    """
    groups = {}
    complaints = {row['Link'] for row in read_rows(CSV_FILE)}
    for name, part in plan['x'].items():
        path = CSV_FILE.with_name(f'x_{name}.csv')
        collect_section(part['searches'], part['total'], path, part['group'], complaints if part['group'] == 'Isu' else ())
        rows = read_rows(path)
        groups.setdefault(part['group'], []).extend(rows)
        if part['group'] == 'Isu':
            complaints.update(row['Link'] for row in rows)
    for group, rows in groups.items():
        output = Path(f'result/x_posts_{group.lower()}.xlsx')
        fill_template(workbook, rows, output)
        print(f'Saved {len(rows)} posts in {output}')


def collect_posts(searches, path, search=search_x, pause=pause_between_pages):
    """Adds posts to the CSV, brand by brand, until each brand has its number of posts or none are left."""
    rows = read_rows(path)
    seen = {row['Link'] for row in rows}
    first = True
    for brand, query, target in searches:
        saved = [post_id(row) for row in rows if row['Brand'] == brand]
        count, oldest = len(saved), min(saved, default=None)
        while count < target:
            if not first:
                pause()
            first = False
            entries = search(query, oldest)
            ids = [int(tweet_in(entry)['rest_id']) for entry in entries if is_result(entry)]
            if not ids or (oldest and min(ids) >= oldest):
                print(f'{brand}: no more posts ({count} of {target})', flush=True)
                break
            oldest = min(ids)
            found = [row for row in (post_row(entry, brand, query) for entry in entries) if row]
            new = [row for row in found if row['Link'] not in seen][:target - count]
            append_rows(path, new)
            seen.update(row['Link'] for row in new)
            count += len(new)
            print(f'{brand}: +{len(new)} ({count} of {target})', flush=True)


def fill_template(workbook, rows, output):
    """Writes the rows into a copy of the template sheet, in place of its example row."""
    book = load_workbook(workbook)
    for name in book.sheetnames:
        if name != TEMPLATE_SHEET:
            del book[name]
    sheet = book[TEMPLATE_SHEET]
    sheet.delete_rows(2, sheet.max_row)
    for number, row in enumerate(rows, 2):
        for column, name in enumerate(COLUMNS, 1):
            cell = sheet.cell(number, column, ILLEGAL_CHARACTERS_RE.sub('', row[name]) or None)
            if cell.data_type == 'f':  # a post that starts with "=" is text, not a formula
                cell.data_type = 's'
    book.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--output', type=Path, default=Path('result/x_posts.xlsx'))
    parser.add_argument('--plan', type=Path)
    args = parser.parse_args()
    if args.plan:
        plan = yaml.safe_load(args.plan.read_text(encoding='utf-8'))
        return collect_plan({'x': {name: {**part, 'searches': [tuple(item) for item in part['searches']]}
                                   for name, part in plan['x'].items()}}, args.workbook)
    collect_posts(read_searches(args.workbook), CSV_FILE)
    rows = read_rows(CSV_FILE)
    fill_template(args.workbook, rows, args.output)
    print(f'Saved {len(rows)} posts in {args.output}')


if __name__ == '__main__':
    main()
