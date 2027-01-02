"""
Reads the data that's only in counties.db, not in counties.json.
build_database.py uses this.

Each function in kLoaders returns { metric id: { (date, fips): value } }.  The
ids have to be in metrics.json, without a "json" path.  None means that the
source lists the county but gives no number; leave out counties that it doesn't
list.  A value can also be a tuple, (value, low, high), with the ends of its 95%
confidence interval.
"""

import csv, math, os

pjoin = os.path.join

kHousingDir = pjoin('data', 'census-housing')

# Counties whose FIPS code changed, and cities that are now part of a county.
kCurrentFips = {
	'46113': '46102',  # Shannon County, SD -> Oglala Lakota County
	'02270': '02158',  # Wade Hampton Census Area, AK -> Kusilvak Census Area
	'51515': '51019',  # Bedford city, VA -> Bedford County
	'51560': '51005',  # Clifton Forge, VA -> Alleghany County
}
# Counties that were split up, so their data doesn't fit today's counties:
# Connecticut's old counties and parts of Alaska.
kSplitUp = {
	'09001', '09003', '09005', '09007', '09009', '09011', '09013', '09015',
	'02201', '02232', '02261', '02280',
}

# Column of the building permit files -> metric.  These are the Census
# Bureau's estimates, which fill in for permit offices that didn't report.
kPermitColumns = {
	'homes-permitted': [7, 10, 13, 16],
	'homes-permitted-single-family': [7],
	'homes-permitted-2-to-4-units': [10, 13],
	'homes-permitted-5-plus-units': [16],
	'homes-permitted-value': [8, 11, 14, 17],
}

# FEMA's column -> metric
kRiskColumns = {
	'RISK_SCORE': 'disaster-risk-score',
	'EAL_VALT': 'disaster-expected-loss',
	'EAL_VALB': 'disaster-expected-loss-buildings',
	'EAL_VALA': 'disaster-expected-loss-agriculture',
	'EAL_VALP': 'disaster-expected-deaths',
	'SOVI_SCORE': 'social-vulnerability',
	'RESL_SCORE': 'community-resilience',
}
kHazards = {
	'AVLN': 'avalanche', 'CFLD': 'coastal-flooding', 'CWAV': 'cold-wave', 'DRGT': 'drought',
	'ERQK': 'earthquake', 'HAIL': 'hail', 'HWAV': 'heat-wave', 'HRCN': 'hurricane',
	'ISTM': 'ice-storm', 'IFLD': 'inland-flooding', 'LNDS': 'landslide', 'LTNG': 'lightning',
	'SWND': 'strong-wind', 'TRND': 'tornado', 'TSUN': 'tsunami', 'VLCN': 'volcano',
	'WFIR': 'wildfire', 'WNTW': 'winter-weather',
}
for code, hazard in kHazards.items():
	kRiskColumns[f'{code}_RISKS'] = f'{hazard}-risk-score'
	kRiskColumns[f'{code}_EALT'] = f'{hazard}-expected-loss'
	kRiskColumns[f'{code}_AFREQ'] = f'{hazard}-frequency'


# The American Community Survey.  Each measure is the sum of some columns of a
# table divided by another column: metric -> (table, columns, total).  Add up
# the group itself, not everyone else: the margins of error come out wrong for
# a group that's nearly the whole total.
kSurveyYears = '2020-2024'
kSurveyShares = {
	'foreign-born': ('B05002', [13], 1),
	'noncitizens': ('B05001', [6], 1),
	'born-in-state': ('B05002', [3], 1),
	'speak-other-language': ('C16001', list(range(3, 39, 3)), 1),
	'speak-spanish': ('C16001', [3], 1),
	'limited-english': ('C16001', list(range(5, 39, 3)), 1),
	'veterans': ('B21001', [2], 1),
	'disability': ('C18108', [3, 4, 7, 8, 11, 12], 1),
	'living-alone': ('B11001', [8], 1),
	'households-with-children': ('B11005', [2], 1),
	'never-married': ('B12001', [3, 12], 1),
	'married': ('B12001', [4, 13], 1),
	'divorced': ('B12001', [10, 19], 1),
	'moved-last-year': ('B07003', [7, 10, 13, 16], 1),
	'commute-over-60-minutes': ('B08303', [12, 13], 1),
	'commute-drive-alone': ('B08301', [3], 1),
	'commute-carpool': ('B08301', [4], 1),
	'commute-transit': ('B08301', [10], 1),
	'commute-walk': ('B08301', [19], 1),
	'commute-bike': ('B08301', [18], 1),
	'work-from-home': ('B08301', [21], 1),
	'work-outside-county': ('B08007', [4, 5], 1),
	'work-outside-state': ('B08007', [5], 1),
	'no-vehicle-households': ('B08201', [2], 1),
}
for ancestry, column in {
	'american': 5, 'arab': 6, 'dutch': 34, 'english': 36, 'finnish': 39, 'french': 40,
	'german': 42, 'irish': 49, 'italian': 51, 'norwegian': 59, 'polish': 61,
	'portuguese': 62, 'scottish': 67, 'sub-saharan-african': 73, 'swedish': 89,
	'west-indian': 94,
}.items():
	kSurveyShares[f'ancestry-{ancestry}'] = ('B04006', [column], 1)
# Measures that are in a table as they are: metric -> (table, column).
kSurveyValues = {
	'median-age': ('B01002', 1),
	'household-size': ('B25010', 1),
}


def to_number(text):
	return float(text) if '.' in text or 'e' in text.lower() else int(text)

def get_permits(counties):
	r = { metric: {} for metric in kPermitColumns }
	for year in range(2000, 2026):
		rows = {}  # Fips in the file -> row
		with open(pjoin(kHousingDir, f'co{year}a.txt'), 'r', encoding='latin-1') as f:
			for row in csv.reader(f):
				if len(row) < 18 or not row[0].strip().isdigit():
					continue  # Header
				fips = row[1].strip().zfill(2) + row[2].strip().zfill(3)
				# 2014 and 2015 list four places in Alaska twice, under two names.
				assert fips not in rows or rows[fips][7:] == row[7:], (year, row)
				rows[fips] = row
		for old_fips, row in rows.items():
			# 000 is the part of a state that isn't in any county.  The 2000 file
			# also has Puerto Rico (43) and the Virgin Islands (52).
			if old_fips in kSplitUp or old_fips.endswith('000') or old_fips[:2] in ('43', '52'):
				continue
			fips = kCurrentFips.get(old_fips, old_fips)
			assert fips in counties, (year, row)
			for metric, columns in kPermitColumns.items():
				at = (str(year), fips)
				r[metric][at] = r[metric].get(at, 0) + sum(int(row[i]) for i in columns)
	return r

def get_housing_units(counties):
	r = {}
	with open(pjoin(kHousingDir, 'HU-EST2020_ALL.csv'), 'r', encoding='latin-1') as f:
		for row in csv.DictReader(f):
			fips = row['STATE'] + row['COUNTY']
			if row['SUMLEV'] != '050' or fips in kSplitUp:
				continue
			assert fips in counties, row
			for year in range(2010, 2020):
				r[(str(year), fips)] = int(row[f'HUESTIMATE{year}'])

	import openpyxl
	by_name = { f'{c["name"]}, {c["state_name"]}': fips for fips, c in counties.items() }
	sheet = openpyxl.load_workbook(pjoin(kHousingDir, 'CO-EST2025-HU.xlsx'), read_only=True).active
	rows = list(sheet.iter_rows(values_only=True))
	years = rows[3][2:]
	assert years == (2020, 2021, 2022, 2023, 2024, 2025), years
	found = set()
	for row in rows[4:]:
		if row[1] is None or row[0] == 'United States':  # Notes at the end
			continue
		fips = by_name[row[0].lstrip('.')]  # Benson County, ND has no dot
		found.add(fips)
		for year, units in zip(years, row[2:]):
			r[(str(year), fips)] = int(units)
	assert found == set(counties), set(counties) - found
	return { 'housing-units': r }

def get_disaster_risk(counties):
	r = { metric: {} for metric in kRiskColumns.values() }
	found = set()
	with open(pjoin('data', 'fema-national-risk-index.csv'), 'r', encoding='utf-8') as f:
		for row in csv.DictReader(f):
			# If this fails, FEMA has a new version.  Update the date here, and
			# check the descriptions in metrics.json against its documentation.
			assert row['NRI_VER'] == 'December 2025', row['NRI_VER']
			fips = row['STCOFIPS']
			if fips not in counties:
				assert row['STATEABBRV'] in ['PR', 'AS', 'MP', 'VI', 'GU'], row['COUNTY']
				continue
			found.add(fips)
			for column, metric in kRiskColumns.items():
				# Blank if the hazard doesn't apply there, or FEMA has no data.
				r[metric][('2025-12', fips)] = to_number(row[column]) if row[column] else None
	assert found == set(counties), set(counties) - found
	return r

def read_survey_table(table):
	"""{ fips: { column: (estimate, margin of error) } }.  Either can be None."""
	r = {}
	with open(pjoin('data', 'census-acs', f'acsdt5y2024-{table.lower()}.dat'), 'r', encoding='utf-8') as f:
		for row in csv.DictReader(f, delimiter='|'):
			r[row['GEO_ID'].removeprefix('0500000US')] = columns = {}
			for name, estimate in row.items():
				if name.startswith(f'{table}_E'):
					margin = float(row[name.replace('_E', '_M')] or 'nan')
					# Large negative numbers are codes.  This one means that the
					# estimate is set from other data, so it has no sampling error.
					if margin == -555555555:
						margin = 0
					estimate = float(estimate or 'nan')
					columns[int(name[-3:])] = (
						estimate if estimate >= 0 else None, margin if margin >= 0 else None)
	return r

def add_columns(cells):
	"""Adds up estimates and their margins of error, as the Census Bureau advises."""
	if any(estimate is None or margin is None for estimate, margin in cells):
		return None, None
	# Of the estimates that are zero, only the largest margin counts.
	zeros = [margin for estimate, margin in cells if estimate == 0]
	margins = [margin for estimate, margin in cells if estimate > 0] + ([max(zeros)] if zeros else [])
	return sum(estimate for estimate, _ in cells), math.hypot(*margins)

def get_survey(counties):
	tables = {}
	for table in { t for t, *_ in [*kSurveyShares.values(), *kSurveyValues.values()] } | {'B08013'}:
		tables[table] = read_survey_table(table)
		missing = set(counties) - set(tables[table])
		# Loving County, TX, with under 100 people, has no commute times.
		assert missing == ({'48301'} if table == 'B08013' else set()), (table, missing)

	def ratio_margin(part_margin, ratio, whole_margin, whole):
		# The bureau's formula for a share, and its fallback for when that would
		# be the square root of a negative number.
		square = part_margin ** 2 - (ratio * whole_margin) ** 2
		if square < 0:
			square = part_margin ** 2 + (ratio * whole_margin) ** 2
		return math.sqrt(square) / whole

	# The published margins are for 90% intervals, and the database has 95% ones.
	def with_range(value, margin, most=math.inf):
		if value is None or margin is None:
			return value
		margin *= 1.96 / 1.645
		return round(value, 3), round(max(value - margin, 0), 3), round(min(value + margin, most), 3)

	r = { metric: {} for metric in [*kSurveyShares, *kSurveyValues, 'commute-minutes'] }
	for fips in counties:
		at = (kSurveyYears, fips)
		for metric, (table, columns, total) in kSurveyShares.items():
			cells = tables[table][fips]
			part, part_margin = add_columns([cells[c] for c in columns])
			whole, whole_margin = cells[total]
			if part is None or whole_margin is None or not whole:
				r[metric][at] = None
				continue
			share = part / whole
			margin = ratio_margin(part_margin, share, whole_margin, whole)
			r[metric][at] = with_range(100 * share, 100 * margin, 100)
		for metric, (table, column) in kSurveyValues.items():
			r[metric][at] = with_range(*tables[table][fips][column])

		if fips not in tables['B08013']:
			continue
		minutes, minutes_margin = tables['B08013'][fips][1]
		workers, workers_margin = tables['B08303'][fips][1]
		if minutes is None or minutes_margin is None or not workers:
			r['commute-minutes'][at] = None
		else:
			mean = minutes / workers
			# The bureau has another formula for averages, but it assumes that the
			# minutes and the workers vary separately, and gives ranges about 40%
			# wider than the published ones.  This one comes close to them.
			r['commute-minutes'][at] = with_range(mean, ratio_margin(minutes_margin, mean, workers_margin, workers))
	return r

def get_ruggedness(counties):
	# Each census tract has the number of grid squares in it, and the mean and
	# standard deviation of their scores.  That's enough to get both for the
	# whole county, as if from the squares themselves.
	#
	# The ocean isn't in the file, but many lakes and bays are, and score about 0.
	# Where there are at least 20% more squares than fit in the county's land, we
	# assume that the extra ones are flat water, and leave them out of the average.
	# Real flat land still counts.  With less water than that, it's mostly rivers
	# and narrow lakes, which aren't flat at this scale, and the plain average is
	# closer to the truth.  We tested this with elevation data and water shapes.
	totals = {}  # (kind, fips) -> [squares, sum of scores, sum of squared scores]
	with open(pjoin('data', 'ers-ruggedness.csv'), 'r', encoding='latin-1') as f:
		for row in csv.DictReader(f):
			for kind in ['Area', 'Road']:
				squares = int(row[f'{kind}TRI_Count'])
				mean, deviation = float(row[f'{kind}TRI_Mean']), float(row[f'{kind}TRI_StdDev'])
				# CountyFIPS23 has Connecticut's planning regions; CountyFIPS20 doesn't.
				total = totals.setdefault((kind, row['CountyFIPS23']), [0, 0, 0])
				total[0] += squares
				total[1] += squares * mean
				total[2] += squares * (mean ** 2 + deviation ** 2)
	found = { fips for _, fips in totals }
	assert found == set(counties), found ^ set(counties)

	r = { 'terrain-ruggedness': {}, 'terrain-ruggedness-variation': {}, 'road-ruggedness': {} }
	for (kind, fips), (squares, total, total_squared) in totals.items():
		at = ('2020', fips)
		if kind == 'Road':
			r['road-ruggedness'][at] = round(total / squares, 2)
		else:
			county = counties[fips]
			# Squares are 7.5 seconds of latitude by 7.5 seconds of longitude.
			height = 40008 / 360 * 7.5 / 3600  # km
			width = 40075 / 360 * 7.5 / 3600 * math.cos(math.radians(county['latitude']))
			land_squares = county['land_area_km2'] / (height * width)
			# The second part is false where the extra squares can't all be flat,
			# because the scores don't vary enough: St. Bernard Parish, LA.
			if squares >= 1.2 * land_squares and total_squared / land_squares > (total / land_squares) ** 2:
				squares = land_squares
			mean = total / squares
			r['terrain-ruggedness'][at] = round(mean, 2)
			r['terrain-ruggedness-variation'][at] = round(math.sqrt(total_squared / squares - mean ** 2), 2)
	return r

kLoaders = [get_permits, get_housing_units, get_disaster_risk, get_survey, get_ruggedness]
