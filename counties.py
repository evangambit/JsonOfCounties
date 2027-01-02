"""
Looks things up in counties.db, a database of US counties.

  python counties.py search rent                 What data is there?
  python counties.py info home-value             What does it mean, and where is it from?
  python counties.py show "Dane, WI"             Everything about one county
  python counties.py export rent poverty-rate    A table, one row per county
  python counties.py sql "SELECT ..."            Anything else
  python counties.py update                      Get the newest database

Add --help to any of these for its options.  This only needs Python (3.8 or
later).  It uses the counties.db next to this file; if there isn't one, it
downloads it (about 50 MB).
"""

import argparse, csv, errno, gzip, json, os, re, shutil, sqlite3, sys, unicodedata, urllib.request, zlib

kDatabase = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'counties.db')
kDownloadUrl = 'https://github.com/evangambit/JsonOfCounties/releases/latest/download/counties.db.gz'

# The version of the database's format.  build_database.py stores it in the
# database.  Increase it when a change to the tables would break this program.
kVersion = 1

kStates = {
	'alabama': 'AL', 'alaska': 'AK', 'arizona': 'AZ', 'arkansas': 'AR', 'california': 'CA',
	'colorado': 'CO', 'connecticut': 'CT', 'delaware': 'DE', 'district of columbia': 'DC',
	'florida': 'FL', 'georgia': 'GA', 'hawaii': 'HI', 'idaho': 'ID', 'illinois': 'IL',
	'indiana': 'IN', 'iowa': 'IA', 'kansas': 'KS', 'kentucky': 'KY', 'louisiana': 'LA',
	'maine': 'ME', 'maryland': 'MD', 'massachusetts': 'MA', 'michigan': 'MI', 'minnesota': 'MN',
	'mississippi': 'MS', 'missouri': 'MO', 'montana': 'MT', 'nebraska': 'NE', 'nevada': 'NV',
	'new hampshire': 'NH', 'new jersey': 'NJ', 'new mexico': 'NM', 'new york': 'NY',
	'north carolina': 'NC', 'north dakota': 'ND', 'ohio': 'OH', 'oklahoma': 'OK', 'oregon': 'OR',
	'pennsylvania': 'PA', 'rhode island': 'RI', 'south carolina': 'SC', 'south dakota': 'SD',
	'tennessee': 'TN', 'texas': 'TX', 'utah': 'UT', 'vermont': 'VT', 'virginia': 'VA',
	'washington': 'WA', 'west virginia': 'WV', 'wisconsin': 'WI', 'wyoming': 'WY',
}

# "Dane", "Dane County" and "dane county" are all the same place.
kSuffixes = re.compile(
	r' (county|parish|borough|census area|municipality|city and borough|planning region|city)$')


class Error(Exception):
	"""Something the user can fix.  Shown without a stack trace."""


def connect(path):
	"""Opens a database, after checking that this program can use it."""
	# Read-only, so that the sql command can't change anything.
	uri = 'file:' + urllib.request.pathname2url(os.path.abspath(path)) + '?mode=ro'
	db = None
	try:
		db = sqlite3.connect(uri, uri=True)
		version = db.execute('PRAGMA user_version').fetchone()[0]
		if version == 0:
			raise Error(f"{path} isn't a counties database, or it's from before they had versions.\n"
				'Delete it to download a new one.')
		if version > kVersion:
			raise Error(f'{path} is too new for this copy of counties.py.\n'
				'Get the latest counties.py from https://github.com/evangambit/JsonOfCounties')
		db.execute('SELECT built FROM about')
	except sqlite3.Error as e:
		if db:
			db.close()
		raise Error(f"Can't use {path} as a database: {e}")
	except Error:
		db.close()
		raise
	# ATTACH (and VACUUM INTO, which uses it) could write to other files.
	db.set_authorizer(lambda action, *_: sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_ATTACH else sqlite3.SQLITE_OK)
	db.row_factory = sqlite3.Row
	return db

def get_built(path):
	"""When a database was built, like "2026-12-31 18:05 UTC"."""
	db = connect(path)
	try:
		return db.execute('SELECT built FROM about').fetchone()[0]
	finally:
		db.close()

def download_database(path):
	"""Downloads the latest database, unless the one at `path` is as new."""
	old = get_built(path) if os.path.exists(path) else None
	print(f'Downloading {kDownloadUrl}', file=sys.stderr)
	temp = path + '.part'
	try:
		with urllib.request.urlopen(kDownloadUrl, timeout=60) as r, \
				gzip.open(r) as g, open(temp, 'wb') as f:
			shutil.copyfileobj(g, f)
		new = get_built(temp)
		if old is None or new > old:
			os.replace(temp, path)
	except (OSError, EOFError, zlib.error) as e:
		raise Error(f"Couldn't download the database: {e}\n"
			'You can build it instead; see "How to (Re)Generate" in README.md.')
	finally:
		if os.path.exists(temp):
			os.remove(temp)
	return old, new

def open_database(path):
	if not os.path.exists(path):
		if path != kDatabase:
			raise Error(f"There's no database at {path}")
		download_database(path)
	db = connect(path)
	version = db.execute('PRAGMA user_version').fetchone()[0]
	if version < kVersion:
		db.close()
		raise Error(f'{path} is too old for this copy of counties.py.  Run "python counties.py update".')
	return db

def normalize(name):
	"""Ignores case, accents, spaces and punctuation: "St. Mary's" -> "stmarys"."""
	name = unicodedata.normalize('NFKD', name.lower())
	name = re.sub(r'\bsaint(e?)\b', r'st\1', name)
	return re.sub(r'[^a-z0-9]', '', name)

def simplify(name):
	return normalize(kSuffixes.sub('', name.lower().strip()))

def parse_state(text):
	"""Accepts "WI" and "Wisconsin"."""
	text = text.replace('.', '').strip()
	return kStates.get(text.lower(), text.upper())

def find_county(db, text):
	"""Finds a county by FIPS code or by name, e.g. "Dane, WI"."""
	counties = db.execute('SELECT * FROM counties ORDER BY fips').fetchall()
	text = text.strip()
	if re.match(r'^\d{4,5}$', text):
		matches = [c for c in counties if c['fips'] == text.zfill(5)]
	else:
		name, _, state = text.partition(',')
		state = parse_state(state)
		if (normalize(name), state) in [('washington', 'DC'), ('washingtondc', '')]:
			name = 'District of Columbia'
		in_state = [c for c in counties if state in ('', c['state'])]
		# From strictest to loosest.  "James City" has to find James City County
		# before the "City" is taken for a suffix.
		for same in [
			lambda c: normalize(c['name']) == normalize(name),
			lambda c: simplify(c['name']) == normalize(name),
			lambda c: simplify(c['name']) == simplify(name),
		]:
			matches = [c for c in in_state if same(c)]
			if matches:
				break
	if len(matches) == 1:
		return matches[0]
	if not matches:
		raise Error(f'No county matches "{text}".  Try a name and state, like "Dane, WI", or a FIPS code.')
	options = '\n'.join(f'  {c["fips"]}  {c["name"]}, {c["state"]}' for c in matches[:40])
	raise Error(f'{len(matches)} counties match "{text}".  Use the full name and state, or the FIPS code:\n{options}')

def search_metrics(db, words):
	"""Metrics that contain every word, best matches first."""
	results = []
	for m in db.execute('SELECT * FROM metrics ORDER BY key'):
		title = f'{m["id"]} {m["name"]}'.lower()
		text = f'{title} {m["topic"]} {m["unit"]} {m["description"]}'.lower()
		# Matches the starts of words, so "rent" doesn't find "parent".
		found = lambda where: all(re.search(r'\b' + re.escape(w.lower()), where) for w in words)
		if found(text):
			exact = m['id'] == '-'.join(words).lower()
			results.append((not exact, not found(title), m))
	return [m for *_, m in sorted(results, key=lambda r: r[:2])]

def find_metric(db, id):
	m = db.execute('SELECT * FROM metrics WHERE id = ?', (id,)).fetchone()
	if m:
		return m
	similar = [s['id'] for s in search_metrics(db, re.findall(r'\w+', id))][:8]
	hint = f'Did you mean: {", ".join(similar)}?' if similar else 'Use "search" to see what there is.'
	raise Error(f'There\'s no measure called "{id}".  {hint}')

def dates_of(m):
	return m['first_date'] if m['first_date'] == m['last_date'] else f'{m["first_date"]} to {m["last_date"]}'

def describe_dates(dates):
	"""['2000', '2001', '2002', '2005'] -> "2000 to 2002, 2005", so that gaps show."""
	def index(date):  # Consecutive years or months have consecutive numbers
		if len(date) == 9:  # '2019-2023'
			return None
		return int(date) if len(date) == 4 else int(date[:4]) * 12 + int(date[5:7])
	runs = []
	for date in dates:
		if runs and index(date) is not None and index(runs[-1][-1]) == index(date) - 1:
			runs[-1].append(date)
		else:
			runs.append([date])
	return ', '.join(f'{r[0]} to {r[-1]}' if len(r) > 2 else ', '.join(r) for r in runs)

def years_of(date):
	"""The first and last year that a date covers."""
	return int(date[:4]), int(date[5:] if len(date) == 9 else date[:4])

def print_table(rows, right=()):
	rows = [[str(x) for x in row] for row in rows]
	widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
	for row in rows:
		print('  '.join(
			x.rjust(w) if i in right else x.ljust(w) for i, (x, w) in enumerate(zip(row, widths))
		).rstrip())

def format_value(value):
	if value is None:
		return '-'
	if isinstance(value, float) and value != int(value):
		return f'{value:,.4f}' if abs(value) < 1 else f'{value:,.2f}'
	return f'{int(value):,}'


def search(db, args):
	metrics = search_metrics(db, args.words)
	if not metrics:
		raise Error('Nothing matches.  Run "search" on its own to list everything.')
	print_table([('MEASURE', 'UNIT', 'DATES', 'COUNTIES')] + [
		(m['id'], m['unit'], dates_of(m), f'{m["counties"]:,}') for m in metrics
	], right=[3])

def info(db, args):
	if args.metric is None:
		count = lambda table: f'{db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]:,}'
		print_table([
			('Database:', os.path.abspath(args.db)),
			('Built:', db.execute('SELECT built FROM about').fetchone()[0]),
			('Measures:', count('metrics')),
			('Counties:', count('counties')),
		])
		return
	m = find_metric(db, args.metric)
	source = db.execute('SELECT * FROM sources WHERE id = ?', (m['source'],)).fetchone()
	has_range = db.execute('SELECT 1 FROM metric_values WHERE metric = ? AND low IS NOT NULL LIMIT 1', (m['key'],)).fetchone()
	total = db.execute('SELECT count(*) FROM counties').fetchone()[0]
	dates = [r[0] for r in db.execute(
		'SELECT DISTINCT date FROM metric_values WHERE metric = ? AND value IS NOT NULL ORDER BY date', (m['key'],))]
	print(f'{m["name"]} ({m["id"]})\n\n{m["description"]}\n')
	rows = [('Unit:', m['unit']), ('Dates:', describe_dates(dates)), ('Counties:', f'{m["counties"]:,} of {total:,}')]
	if has_range:
		rows.append(('Range:', '95% confidence interval (export --ranges)'))
	rows += [('Source:', source['name']), ('', source['url'])]
	if source['terms']:
		rows.append(('Terms:', source['terms']))
	if m['notes']:
		rows.append(('Notes:', m['notes']))
	print_table(rows)

def show(db, args):
	c = find_county(db, args.county)
	rows = db.execute("""
		SELECT m.*, v.date, v.value, v.low, v.high
		FROM metric_values v JOIN metrics m ON m.key = v.metric
		WHERE v.fips = ? ORDER BY m.key, v.date""", (c['fips'],)).fetchall()
	if args.topic:
		topics = sorted({ r['topic'] for r in rows })
		if args.topic not in topics:
			raise Error(f'There\'s no topic called "{args.topic}".  Topics: {", ".join(topics)}')
		rows = [r for r in rows if r['topic'] == args.topic]
	if not args.all_dates:
		rows = list({ r['id']: r for r in rows }.values())  # The latest of each

	print(f'{c["name"]}, {c["state"]} ({c["fips"]})')
	if not args.topic:
		print(f'{c["land_area_km2"]:,.0f} km2 of land, centered on {c["latitude"]:.3f}, {c["longitude"]:.3f}')
		neighbors = db.execute("""
			SELECT c.name, c.state FROM neighbors n JOIN counties c ON c.fips = n.neighbor
			WHERE n.fips = ? ORDER BY c.name""", (c['fips'],))
		print('Neighbors:', '; '.join(f'{n["name"]}, {n["state"]}' for n in neighbors) or 'none')
	table = []
	for r in rows:
		interval = f'({format_value(r["low"])} to {format_value(r["high"])})' if r['low'] is not None else ''
		table.append((r['topic'], r['id'], format_value(r['value']), r['unit'], r['date'], interval))
	print()
	print_table([('TOPIC', 'MEASURE', 'VALUE', 'UNIT', 'DATE', 'RANGE')] + table, right=[2])

def export(db, args):
	metrics = [find_metric(db, id) for id in dict.fromkeys(args.metrics)]
	where, params = '', []
	if args.state:
		states = [parse_state(s) for s in args.state]
		known = { r[0] for r in db.execute('SELECT DISTINCT state FROM counties') }
		if set(states) - known:
			raise Error(f'Not a state: {", ".join(sorted(set(states) - known))}.  Use abbreviations, like WI.')
		where = f' WHERE state IN ({", ".join("?" * len(states))})'
		params = states
	counties = db.execute('SELECT fips, name, state FROM counties' + where + ' ORDER BY fips', params).fetchall()

	# The dates to use for each measure
	dates = {}
	for m in metrics:
		available = [r[0] for r in db.execute("""
			SELECT DISTINCT date FROM metric_values WHERE metric = ? AND value IS NOT NULL
			ORDER BY date""", (m['key'],))]
		chosen = available
		if args.year is not None:
			# For dates like 2019-2023, the last year is best, but any will do.
			chosen = [d for d in available if years_of(d)[1] == args.year] or [
				d for d in available if years_of(d)[0] <= args.year <= years_of(d)[1]]
		if not chosen:
			raise Error(f'{m["id"]} has no data for {args.year}.  It has: {describe_dates(available)}')
		dates[m['id']] = chosen if args.all_dates else chosen[-1:]

	values = {}
	for m in metrics:
		for date in dates[m['id']]:
			for r in db.execute('SELECT fips, value, low, high FROM metric_values WHERE metric = ? AND date = ?', (m['key'], date)):
				values[(r['fips'], m['id'], date)] = r

	for m in metrics:
		if not any(values.get((c['fips'], m['id'], date), {'value': None})['value'] is not None
				for c in counties for date in dates[m['id']]):
			print(f'{m["id"]} has no data for these counties and dates', file=sys.stderr)

	if args.all_dates:
		names = ['fips', 'name', 'state', 'metric', 'date', 'value'] + (['low', 'high'] if args.ranges else [])
	else:
		names = ['fips', 'name', 'state'] + [
			m['id'] + end for m in metrics for end in (['', ' (low)', ' (high)'] if args.ranges else [''])]
	rows = []
	for c in counties:
		if args.all_dates:
			for m in metrics:
				for date in dates[m['id']]:
					v = values.get((c['fips'], m['id'], date))
					if v is None:
						continue
					row = {**dict(c), 'metric': m['id'], 'date': date, 'value': v['value']}
					if args.ranges:
						row.update({ 'low': v['low'], 'high': v['high'] })
					rows.append(row)
		else:
			row = dict(c)
			for m in metrics:
				v = values.get((c['fips'], m['id'], dates[m['id']][0]))
				row[m['id']] = v['value'] if v else None
				if args.ranges:
					row[m['id'] + ' (low)'] = v['low'] if v else None
					row[m['id'] + ' (high)'] = v['high'] if v else None
			rows.append(row)
	if not args.all_dates:
		print('Dates: ' + ', '.join(f'{id} {d[0]}' for id, d in dates.items()), file=sys.stderr)
	write_rows(names, rows, args)

def write_rows(names, rows, args):
	def write(f):
		if args.format == 'json':
			json.dump(rows, f, indent=1, ensure_ascii=False)
			f.write('\n')
		elif names:
			writer = csv.DictWriter(f, names, lineterminator='\n')
			writer.writeheader()
			writer.writerows(rows)
	if args.output:
		try:
			with open(args.output, 'w', newline='', encoding='utf-8') as f:
				write(f)
		except OSError as e:
			raise Error(f"Couldn't write to {args.output}: {e.strerror}")
	else:
		write(sys.stdout)
	if not rows:
		print('No rows', file=sys.stderr)

def sql(db, args):
	try:
		cursor = db.execute(args.query)
		names = []
		for column in cursor.description or []:
			name, i = column[0], 2
			while name in names:  # Two columns can have the same name
				name, i = f'{column[0]}_{i}', i + 1
			names.append(name)
		rows = [dict(zip(names, row)) for row in cursor]
	except (sqlite3.Error, sqlite3.Warning) as e:
		tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name")]
		raise Error(f'SQL error: {e}\nTables: {", ".join(tables)}')
	write_rows(names, rows, args)

def update(args):
	old, new = download_database(args.db)
	if old is None or new > old:
		print(f'Downloaded the database built {new}' + (f' (yours was built {old})' if old else ''))
	else:
		print(f'Kept your database, built {old}.  The latest release was built {new}.')


def main():
	parser = argparse.ArgumentParser(
		description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument('--db', default=kDatabase, help='the database to use (default: %(default)s)')
	commands = parser.add_subparsers(dest='command', required=True, metavar='command')

	p = commands.add_parser('search', help='list the measures that match some words, or all of them')
	p.add_argument('words', nargs='*')
	p.set_defaults(run=search)

	p = commands.add_parser('info', help='describe a measure: unit, dates, source and caveats')
	p.add_argument('metric', nargs='?', help='leave it out to describe the database itself')
	p.set_defaults(run=info)

	p = commands.add_parser('show', help='show the latest data for one county')
	p.add_argument('county', help='like "Dane, WI", or a FIPS code')
	p.add_argument('--topic', help='only this topic, e.g. housing')
	p.add_argument('--all-dates', action='store_true', help='every date, not just the latest')
	p.set_defaults(run=show)

	p = commands.add_parser('export', help='write measures for every county, as CSV or JSON')
	p.add_argument('metrics', nargs='+', metavar='metric')
	p.add_argument('--year', type=int, help='use this year (default: the latest of each measure)')
	p.add_argument('--all-dates', action='store_true', help='every date, with one row per value')
	p.add_argument('--state', action='append', help='only this state, e.g. WI or Wisconsin (can be repeated)')
	p.add_argument('--ranges', action='store_true', help='add 95%% confidence intervals')
	p.set_defaults(run=export)

	q = commands.add_parser('sql', help='run an SQL query')
	q.add_argument('query')
	q.set_defaults(run=sql)

	for p in [p, q]:
		p.add_argument('--format', choices=['csv', 'json'], default='csv')
		p.add_argument('-o', '--output', help='write to this file')

	p = commands.add_parser('update', help='download the newest database')
	p.set_defaults(run=None)

	args = parser.parse_args()
	for stream in [sys.stdout, sys.stderr]:
		stream.reconfigure(encoding='utf-8')
	try:
		if args.command == 'update':
			update(args)
		else:
			args.run(open_database(args.db), args)
		sys.stdout.flush()
	except Error as e:
		print(e, file=sys.stderr)
		return 1
	except OSError as e:
		# The reader stopped early, e.g. "| head".  Windows calls this EINVAL.
		if e.errno not in (errno.EPIPE, errno.EINVAL):
			raise
		# Python flushes stdout again when it exits, so give it somewhere to go.
		os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
	return 0

if __name__ == '__main__':
	sys.exit(main())
