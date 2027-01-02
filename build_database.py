"""
Builds counties.db, a SQLite database with everything in counties.json and
migration.csv, plus population by age, sex and race for every year, and the
measures in database_sources.py.

  python build_database.py [--gzip]

Run create_json.py first.  metrics.json describes every measure and says where
to find it in counties.json, if it's there.  --gzip also writes counties.db.gz, the file that
counties.py downloads from the repo's GitHub releases.

Afterwards it checks that counties.json can be rebuilt from the database, and
that population by age, sex and race adds up to the population.  That shows that
no data was lost, not that the units, dates and descriptions in metrics.json are
right; check those by hand.
"""

import csv, datetime, gzip, json, os, re, shutil, sqlite3, sys

from counties import kStates, kVersion
from database_sources import kLoaders

pjoin = os.path.join

kDatabase = 'counties.db'

kSchema = f"""
PRAGMA user_version = {kVersion};

-- This has one row.
CREATE TABLE about (
	built TEXT NOT NULL  -- When this database was built, e.g. '2026-12-31 18:05 UTC'
);

CREATE TABLE counties (
	fips TEXT PRIMARY KEY,  -- Five digits, e.g. '01001'
	name TEXT NOT NULL,  -- e.g. 'Autauga County'
	state TEXT NOT NULL,  -- e.g. 'AL'
	latitude REAL NOT NULL,  -- Of the center of the county's convex hull
	longitude REAL NOT NULL,
	land_area_km2 REAL NOT NULL,
	area_km2 REAL NOT NULL  -- Including water
) WITHOUT ROWID;

CREATE TABLE sources (
	id TEXT PRIMARY KEY,
	name TEXT NOT NULL,
	url TEXT NOT NULL,
	terms TEXT  -- Restrictions on using the data, if there are any
) WITHOUT ROWID;

-- What each measure means.  Generated from metrics.json.
CREATE TABLE metrics (
	key INTEGER PRIMARY KEY,
	id TEXT NOT NULL UNIQUE,  -- e.g. 'median-household-income'
	name TEXT NOT NULL,
	topic TEXT NOT NULL,
	unit TEXT NOT NULL,
	description TEXT NOT NULL,
	notes TEXT,
	source TEXT NOT NULL REFERENCES sources (id),
	json_path TEXT,  -- Where it is in counties.json, or null if it's only here
	first_date TEXT NOT NULL,
	last_date TEXT NOT NULL,
	counties INTEGER NOT NULL  -- How many have a value for any date
);

-- The values themselves.  The county_data view is easier to use.
-- A null value means that the source lists the county but gives no number
-- (usually because it's too small); counties that a source doesn't cover have
-- no row.
CREATE TABLE metric_values (
	metric INTEGER NOT NULL REFERENCES metrics (key),
	date TEXT NOT NULL,  -- '2025', '2025-12', '2023-07-01' or '2019-2023'
	fips TEXT NOT NULL REFERENCES counties (fips),
	value,  -- No type, so that whole numbers stay whole
	low REAL,  -- 95% confidence interval, where the source gives one
	high REAL,
	PRIMARY KEY (metric, date, fips)
) WITHOUT ROWID;

CREATE VIEW county_data AS
	SELECT
		v.fips, c.name AS county, c.state, m.id AS metric, v.date,
		CAST(CASE WHEN length(v.date) = 9 THEN substr(v.date, 6) ELSE substr(v.date, 1, 4) END AS INTEGER) AS year,
		v.value, v.low, v.high, m.unit
	FROM metric_values v
	JOIN metrics m ON m.key = v.metric
	JOIN counties c ON c.fips = v.fips;

-- Each pair of neighbors is listed in both directions.
CREATE TABLE neighbors (
	fips TEXT NOT NULL REFERENCES counties (fips),
	neighbor TEXT NOT NULL REFERENCES counties (fips),
	PRIMARY KEY (fips, neighbor)
) WITHOUT ROWID;

CREATE TABLE zip_codes (
	fips TEXT NOT NULL REFERENCES counties (fips),
	zip_code TEXT NOT NULL,
	PRIMARY KEY (fips, zip_code)
) WITHOUT ROWID;

-- People who moved from one county to another between filing tax returns in
-- 2023 and 2024.  A pair that isn't here is unpublished, not zero.
CREATE TABLE migration_flows (
	from_fips TEXT NOT NULL REFERENCES counties (fips),
	to_fips TEXT NOT NULL REFERENCES counties (fips),
	households INTEGER NOT NULL,
	people INTEGER NOT NULL,
	income INTEGER NOT NULL,  -- Dollars
	PRIMARY KEY (from_fips, to_fips)
) WITHOUT ROWID;
CREATE INDEX migration_flows_to ON migration_flows (to_fips);
"""

# Population by age, sex and race.  These groups don't overlap, so they add up
# to the total: everyone is either Hispanic or not, and one race or several.
kOrigins = [('nh', 'NH'), ('hispanic', 'H')]
kRaces = [
	('white', 'WA'), ('black', 'BA'), ('american_indian', 'IA'),
	('asian', 'AA'), ('pacific_islander', 'NA'), ('multiracial', 'TOM'),
]
kSexes = [('male', 'MALE'), ('female', 'FEMALE')]
kDetailColumns = {
	f'{origin}_{race}_{sex}': f'{o}{r}_{s}'
	for origin, o in kOrigins for race, r in kRaces for sex, s in kSexes
}

kDetailSchema = f"""
-- July 1 population by age, sex and race.  "nh" is not Hispanic.  The groups
-- don't overlap, so the columns add up to the total.
CREATE TABLE population_detail (
	fips TEXT NOT NULL REFERENCES counties (fips),
	year INTEGER NOT NULL,
	min_age INTEGER NOT NULL,  -- 0, 5, 10, ... 85
	age TEXT NOT NULL,  -- '0-4', '5-9', '10-14', ... '85+'
	total INTEGER NOT NULL,
	{', '.join(f'{c} INTEGER NOT NULL' for c in kDetailColumns)},
	PRIMARY KEY (fips, year, min_age)
) WITHOUT ROWID;
"""

# (file, first year, that year's code in the YEAR column).  Lower codes are
# April estimates; see get_demographics in create_json.py.
kPopulationFiles = [('cc-est2019-alldata.csv', 2010, 3), ('cc-est2025-alldata.csv', 2020, 2)]

# Fields of counties.json that aren't metrics...
kCountyColumns = {
	'latitude': 'latitude (deg)',
	'longitude': 'longitude (deg)',
	'land_area_km2': 'land_area (km^2)',
	'area_km2': 'area (km^2)',
}
kOtherFields = {'name', 'fips', 'state', 'zip-codes', 'neighbors', *kCountyColumns.values()}
# ...or that the database leaves out, because they're null for every county.
kEmptyFields = {'health/Violent Crime Rate'}
# These come from migration_flows.
kTopFlows = {'migration/top-origins', 'migration/top-destinations'}


def flatten(j, prefix=''):
	"""{ "a": { "b": 1 } } -> { "a/b": 1 }"""
	r = {}
	for k, v in j.items():
		if isinstance(v, dict):
			r.update(flatten(v, prefix + k + '/'))
		else:
			r[prefix + k] = v
	return r

def flatten_county(county):
	county = dict(county)
	# A null here stands for all three of its numbers.
	county['migration'] = {
		k: { 'households': None, 'people': None, 'income': None } if v is None else v
		for k, v in county['migration'].items()
	}
	return flatten(county)

def load_catalog():
	with open('metrics.json', 'r', encoding='utf-8') as f:
		return json.load(f)

def insert_metrics(db, catalog, counties, extra):
	"""Fills in metrics and metric_values."""
	fixed = { m['json']: (key, m['date']) for key, m in enumerate(catalog['metrics']) if 'json' in m and 'date' in m }
	dated = [
		(re.compile(re.escape(m['json']).replace(re.escape('{date}'), r'(\d{4}(?:-\d\d)*)') + '$'), key)
		for key, m in enumerate(catalog['metrics']) if 'json' in m and 'date' not in m
	]
	used = {}  # path -> (key, date)
	unknown = set()

	rows = {}  # (key, date, fips) -> value
	ranges = {}  # (key, date, fips) -> { 'low': ..., 'high': ... }
	for county in counties:
		for path, value in flatten_county(county).items():
			if path in kOtherFields or path in kTopFlows:
				continue
			if path in kEmptyFields:
				assert value is None, f'{path} has data now; add it to metrics.json'
				continue
			base, bound = path, None
			if path.startswith('health/') and path.endswith((' (Low)', ' (High)')):
				base, bound = path.rsplit(' (', 1)
				bound = bound[:-1].lower()
			if base not in used:
				matches = [fixed[base]] if base in fixed else [
					(key, regex.match(base).group(1)) for regex, key in dated if regex.match(base)
				]
				if len(matches) != 1:
					unknown.add(base)
					continue
				used[base] = matches[0]
			at = (*used[base], county['fips'])
			if bound is None:
				rows[at] = value
			else:
				ranges.setdefault(at, {})[bound] = value
	assert not unknown, f'not in metrics.json: {sorted(unknown)}'

	only_here = { m['id']: key for key, m in enumerate(catalog['metrics']) if 'json' not in m }
	assert set(extra) == set(only_here), f'only in one of metrics.json and database_sources.py: {set(extra) ^ set(only_here)}'
	for id, values in extra.items():
		for (date, fips), value in values.items():
			at = (only_here[id], date, fips)
			if isinstance(value, tuple):
				value, low, high = value
				ranges[at] = { 'low': low, 'high': high }
			rows[at] = value

	covered = {}
	dates = {}
	for (key, date, fips), value in rows.items():
		if value is not None:
			covered.setdefault(key, set()).add(fips)
			dates.setdefault(key, set()).add(date)
	unused = [m['id'] for key, m in enumerate(catalog['metrics']) if key not in covered]
	assert not unused, f'no data for: {unused}'

	db.executemany('INSERT INTO metrics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', [
		(
			key, m['id'], m['name'], m['topic'], m['unit'], m['description'], m.get('notes'),
			m['source'], m.get('json'), min(dates[key]), max(dates[key]), len(covered[key]),
		) for key, m in enumerate(catalog['metrics'])
	])
	db.executemany('INSERT INTO metric_values VALUES (?, ?, ?, ?, ?, ?)', (
		(*at, rows[at], ranges.get(at, {}).get('low'), ranges.get(at, {}).get('high'))
		for at in sorted(rows)
	))

def read_population_detail(fips_codes):
	names = {}
	rows = []
	for fn, first_year, first_code in kPopulationFiles:
		with open(pjoin('data', fn), 'r', encoding='latin-1') as f:
			reader = csv.reader(f)
			header = next(reader)
			columns = [header.index(c) for c in ['TOT_POP', *kDetailColumns.values()]]
			for row in reader:
				fips = row[1] + row[2]
				# The 2010-2019 file has some counties that no longer exist.
				if fips not in fips_codes:
					continue
				names[fips] = row[4]
				code, group = int(row[5]), int(row[6])
				if code < first_code or group == 0:  # Group 0 is all ages
					continue
				min_age = (group - 1) * 5
				age = '85+' if min_age == 85 else f'{min_age}-{min_age + 4}'
				counts = [int(row[i]) for i in columns]
				assert counts[0] == sum(counts[1:]), (fn, row[:7])
				rows.append((fips, first_year + code - first_code, min_age, age, *counts))
	return names, rows

def rebuild_json(db):
	"""The contents of counties.json (except kEmptyFields), from the database."""
	counties = {}
	for row in db.execute(f'SELECT fips, name, state, {", ".join(kCountyColumns)} FROM counties'):
		fips, name, state, *rest = row
		counties[fips] = {
			'name': name.lower(), 'fips': fips, 'state': state,
			**dict(zip(kCountyColumns.values(), rest)),
			'zip-codes': set(), 'neighbors': set(),
		}
	for fips, zip_code in db.execute('SELECT * FROM zip_codes'):
		counties[fips]['zip-codes'].add(zip_code)
	for fips, neighbor in db.execute('SELECT * FROM neighbors'):
		counties[fips]['neighbors'].add(neighbor)

	with_ranges = { row[0] for row in db.execute(
		'SELECT DISTINCT metric FROM metric_values WHERE low IS NOT NULL') }
	for key, path, date, fips, value, low, high in db.execute("""
			SELECT m.key, m.json_path, v.date, v.fips, v.value, v.low, v.high
			FROM metric_values v JOIN metrics m ON m.key = v.metric
			WHERE m.json_path IS NOT NULL"""):
		path = path.replace('{date}', date)
		counties[fips][path] = value
		if key in with_ranges:
			counties[fips][path + ' (Low)'] = low
			counties[fips][path + ' (High)'] = high

	for field, here, there in [('top-origins', 'to_fips', 'from_fips'), ('top-destinations', 'from_fips', 'to_fips')]:
		for fips in counties:
			counties[fips]['migration/' + field] = [row[0] for row in db.execute(
				f'SELECT {there} FROM migration_flows WHERE {here} = ? ORDER BY people DESC, {there} LIMIT 5', (fips,))]
	return counties

def check(db, counties):
	assert db.execute('PRAGMA foreign_key_check').fetchall() == []
	rebuilt = rebuild_json(db)
	assert len(rebuilt) == len(counties)
	for county in counties:
		a = { k: v for k, v in flatten_county(county).items() if k not in kEmptyFields }
		# The order of these doesn't mean anything.  (counties.json also
		# repeats a few of Connecticut's zip codes.)
		for k in ['zip-codes', 'neighbors']:
			a[k] = set(a[k])
		b = rebuilt[county['fips']]
		if a != b:
			different = [k for k in {*a, *b} if a.get(k, 'missing') != b.get(k, 'missing')]
			raise AssertionError(f'{county["fips"]} differs from counties.json: {different[:10]}')
	print('Checked: counties.json can be rebuilt from the database')

	different = db.execute("""
		WITH a AS (
			SELECT fips, CAST(date AS INTEGER) AS year, value AS people FROM metric_values
			WHERE metric = (SELECT key FROM metrics WHERE id = 'population') AND value IS NOT NULL
		), b AS (
			SELECT fips, year, sum(total) AS people FROM population_detail GROUP BY fips, year
		)
		SELECT * FROM (SELECT * FROM a EXCEPT SELECT * FROM b)
		UNION SELECT * FROM (SELECT * FROM b EXCEPT SELECT * FROM a)""").fetchall()
	assert not different, f"population_detail doesn't add up to population: {different[:10]}"
	print('Checked: population_detail adds up to population')

def main():
	with open('counties.json', 'r', encoding='utf-8') as f:
		counties = json.load(f)
	catalog = load_catalog()
	fips_codes = { c['fips'] for c in counties }
	names, detail = read_population_detail(fips_codes)

	state_names = { v: k.title().replace(' Of ', ' of ') for k, v in kStates.items() }
	info = {
		c['fips']: {
			'name': names[c['fips']], 'state_name': state_names[c['state']],
			**{ column: c[field] for column, field in kCountyColumns.items() },
		} for c in counties
	}
	extra = {}
	for load in kLoaders:
		extra.update(load(info))

	temp = kDatabase + '.part'
	if os.path.exists(temp):
		os.remove(temp)
	db = sqlite3.connect(temp)
	db.executescript(kSchema + kDetailSchema)
	db.execute('INSERT INTO about VALUES (?)', (
		datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),))
	db.executemany('INSERT INTO counties VALUES (?, ?, ?, ?, ?, ?, ?)', [
		(c['fips'], names[c['fips']], c['state'], *(c[k] for k in kCountyColumns.values()))
		for c in sorted(counties, key=lambda c: c['fips'])
	])
	db.executemany('INSERT INTO sources VALUES (?, ?, ?, ?)', [
		(id, s['name'], s['url'], s.get('terms')) for id, s in catalog['sources'].items()
	])
	insert_metrics(db, catalog, counties, extra)
	db.executemany('INSERT INTO neighbors VALUES (?, ?)', sorted((c['fips'], n) for c in counties for n in c['neighbors']))
	db.executemany('INSERT INTO zip_codes VALUES (?, ?)', sorted({ (c['fips'], z) for c in counties for z in c['zip-codes'] }))
	with open('migration.csv', 'r') as f:
		db.executemany('INSERT INTO migration_flows VALUES (:from, :to, :households, :people, :income)', csv.DictReader(f))
	db.executemany(f'INSERT INTO population_detail VALUES ({", ".join("?" * len(detail[0]))})', sorted(detail))
	db.execute('CREATE INDEX metric_values_fips ON metric_values (fips)')
	db.commit()
	check(db, counties)
	db.execute('VACUUM')
	db.close()
	os.replace(temp, kDatabase)
	print(f'Wrote {kDatabase} ({os.path.getsize(kDatabase) / 1e6:.0f} MB)')

	if '--gzip' in sys.argv[1:]:
		with open(kDatabase, 'rb') as f, gzip.open(kDatabase + '.gz', 'wb') as g:
			shutil.copyfileobj(f, g)
		print(f'Wrote {kDatabase}.gz ({os.path.getsize(kDatabase + ".gz") / 1e6:.0f} MB)')

if __name__ == '__main__':
	main()
