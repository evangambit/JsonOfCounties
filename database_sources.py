"""
Reads the data that's only in counties.db, not in counties.json.
build_database.py uses this.

Each function in kLoaders returns { metric id: { (date, fips): value } }.  The
ids have to be in metrics.json, without a "json" path.  None means that the
source lists the county but gives no number; leave out counties that it doesn't
list.
"""

import csv, os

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

kLoaders = [get_permits, get_housing_units, get_disaster_risk]
