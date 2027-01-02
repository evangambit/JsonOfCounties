"""
Downloads the input files that create_json.py and build_database.py need but that aren't kept
in the repository.  Files that already exist are skipped, so this is safe
to re-run.

  python download_data.py

Downloads about 515 MB:
  data/tl_2025_us_county/              Census TIGER/Line 2025 county shapefile
  data/cb_2025_us_county_500k/         Census county shapes clipped to the shoreline, 2025
  data/cc-est2019-alldata.csv          Census county population by age/sex/race, 2010-2019
  data/cc-est2025-alldata.csv          Census county population by age/sex/race, 2020-2025
  data/cbp23co.txt                     Census County Business Patterns, 2023
  data/gazetteer/                      Census Gazetteer: centers of places, towns and zip codes
  data/covid-vaccinations-monthly.csv  CDC county vaccination rates, first day of each month
  data/ers-*.csv                       USDA county education, poverty, unemployment and rural-urban codes
  data/ers-ruggedness.csv              USDA terrain ruggedness by census tract, 2020
  data/chr-analytic-data-2025.csv      County Health Rankings, 2025
  data/fatal-police-shootings-data-v2.csv   Washington Post fatal police shootings, 2015-2024
  data/2024_US_County_Level_Presidential_Results.csv
  data/zillow-*.csv                    Zillow home values and rents (updated monthly)
  data/irs-county-*.csv                IRS county-to-county migration, 2023-2024
  data/census-housing/                 Census building permits since 2000, and housing units since 2010
  data/fema-national-risk-index.csv    FEMA National Risk Index, December 2025
  data/census-acs/                     Census American Community Survey tables, 2020-2024 (only the counties)

One input can't be downloaded by a script, because bls.gov refuses
automated downloads: the BLS county labor force files for 2022 onward.
Save them from https://www.bls.gov/lau/tables.htm ("Labor force data by
county, YYYY annual averages", XLSX) as data/bls/laucnty22.xlsx,
laucnty23.xlsx, and so on.
"""

import csv, io, os, zipfile

import requests

pjoin = os.path.join

kDataDir = 'data'

# Some servers (e.g. usda.gov) refuse requests without a browser-like
# User-Agent.
kHeaders = {'User-Agent': 'Mozilla/5.0 (JsonOfCounties download_data.py)'}


def download(url):
	print('Downloading', url)
	r = requests.get(url, headers=kHeaders, timeout=600)
	r.raise_for_status()
	return r.content


def download_zip(url, destdir, members):
	"""Downloads a zip file and extracts `members` into `destdir`."""
	if all(os.path.exists(pjoin(destdir, m)) for m in members):
		print('Already have', ', '.join(pjoin(destdir, m) for m in members))
		return
	os.makedirs(destdir, exist_ok=True)
	with zipfile.ZipFile(io.BytesIO(download(url))) as z:
		for m in members:
			with open(pjoin(destdir, m), 'wb') as f:
				f.write(z.read(m))


def download_file(url, path):
	if os.path.exists(path):
		print('Already have', path)
		return
	content = download(url)
	with open(path + '.part', 'wb') as f:
		f.write(content)
	os.replace(path + '.part', path)

def download_arcgis(url, path):
	"""Downloads every row of an ArcGIS table, without shapes, as a CSV."""
	if os.path.exists(path):
		print('Already have', path)
		return
	print('Downloading', url)
	r = requests.get(url + '/query', headers=kHeaders, timeout=600, params={
		'where': '1=1', 'returnCountOnly': 'true', 'f': 'json',
	})
	r.raise_for_status()
	count = r.json()
	if 'error' in count:
		raise RuntimeError(count['error'])
	rows = []
	while True:
		r = requests.get(url + '/query', headers=kHeaders, timeout=600, params={
			'where': '1=1', 'outFields': '*', 'returnGeometry': 'false',
			'orderByFields': 'OBJECTID', 'resultOffset': len(rows), 'f': 'json',
		})
		r.raise_for_status()
		page = r.json()
		if 'error' in page:
			raise RuntimeError(page['error'])
		rows += [f['attributes'] for f in page['features']]
		if not page.get('exceededTransferLimit'):
			break
	if len(rows) != count['count']:
		raise RuntimeError(f"Got {len(rows)} of {count['count']} rows from {url}")
	with open(path + '.part', 'w', newline='', encoding='utf-8') as f:
		writer = csv.DictWriter(f, rows[0].keys())
		writer.writeheader()
		writer.writerows(rows)
	os.replace(path + '.part', path)


def download_survey_table(url, path):
	"""
	Downloads the counties in an American Community Survey table.  They're near
	the start of the file, so this stops before the many smaller places.
	"""
	if os.path.exists(path):
		print('Already have', path)
		return
	print('Downloading', url)
	lines = []
	with requests.get(url, headers=kHeaders, timeout=600, stream=True) as r:
		r.raise_for_status()
		for line in r.iter_lines(chunk_size=1 << 16):
			if not lines or line.startswith(b'0500000US'):
				lines.append(line)
			elif len(lines) > 1:
				break  # Past the last county
		else:
			raise RuntimeError(f'{url} ended early')
	with open(path + '.part', 'wb') as f:
		f.write(b'\n'.join(lines) + b'\n')
	os.replace(path + '.part', path)


if __name__ == '__main__':
	census = 'https://www2.census.gov'

	download_zip(
		f'{census}/geo/tiger/TIGER2025/COUNTY/tl_2025_us_county.zip',
		pjoin(kDataDir, 'tl_2025_us_county'),
		[f'tl_2025_us_county.{ext}' for ext in ['shp', 'shx', 'dbf', 'prj', 'cpg']],
	)
	download_zip(
		f'{census}/geo/tiger/GENZ2025/shp/cb_2025_us_county_500k.zip',
		pjoin(kDataDir, 'cb_2025_us_county_500k'),
		[f'cb_2025_us_county_500k.{ext}' for ext in ['shp', 'shx', 'dbf', 'prj', 'cpg']],
	)

	# Note: these files are Latin-1 encoded; create_json.py reads them as such.
	for years in ['2010-2019', '2020-2025']:
		fn = f'cc-est{years[-4:]}-alldata.csv'
		download_file(
			f'{census}/programs-surveys/popest/datasets/{years}/counties/asrh/{fn}',
			pjoin(kDataDir, fn),
		)

	download_zip(
		f'{census}/programs-surveys/cbp/datasets/2023/cbp23co.zip',
		kDataDir,
		['cbp23co.txt'],
	)

	for kind in ['place', 'cousubs', 'zcta']:
		download_zip(
			f'{census}/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_{kind}_national.zip',
			pjoin(kDataDir, 'gazetteer'),
			[f'2025_Gaz_{kind}_national.txt'],
		)

	# The full CDC dataset (https://data.cdc.gov/d/8xkx-amqh) is about two
	# million rows, so we ask its API for only the columns and days we use.
	# The dataset stopped updating on 2023-05-10.
	download_file(
		'https://data.cdc.gov/resource/8xkx-amqh.csv?'
		'$select=date,fips,recip_county,recip_state,series_complete_pop_pct'
		'&$where=date_extract_d(date)=1'
		'&$order=date,fips'
		'&$limit=500000',
		pjoin(kDataDir, 'covid-vaccinations-monthly.csv'),
	)

	# https://www.ers.usda.gov/data-products/county-level-data-sets/county-level-data-sets-download-data
	ers = 'https://www.ers.usda.gov/media'
	for fn, path in [
		('ers-education.csv', '5495/educational-attainment-for-adults-age-25-and-older-for-the-united-states-states-and-counties-1970-2023.csv'),
		('ers-poverty.csv', '5496/poverty-estimates-for-the-united-states-states-and-counties-2023.csv'),
		('ers-unemployment.csv', '5497/unemployment-and-median-household-income-for-the-united-states-states-and-counties-2000-23.csv'),
		('ers-rural-urban-codes.csv', '5768/2023-rural-urban-continuum-codes.csv'),
	]:
		download_file(f'{ers}/{path}', pjoin(kDataDir, fn))

	# https://www.ers.usda.gov/data-products/area-and-road-ruggedness-scales
	download_file(
		f'{ers}/5414/2020-area-and-road-ruggedness-scales.csv',
		pjoin(kDataDir, 'ers-ruggedness.csv'),
	)

	download_file(
		'https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_data2025.csv',
		pjoin(kDataDir, 'chr-analytic-data-2025.csv'),
	)

	download_file(
		'https://raw.githubusercontent.com/washingtonpost/data-police-shootings/master/v2/fatal-police-shootings-data.csv',
		pjoin(kDataDir, 'fatal-police-shootings-data-v2.csv'),
	)

	download_file(
		'https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master/2024_US_County_Level_Presidential_Results.csv',
		pjoin(kDataDir, '2024_US_County_Level_Presidential_Results.csv'),
	)

	# Zillow replaces these every month.  Delete them to get the latest.
	zillow = 'https://files.zillowstatic.com/research/public_csvs'
	download_file(
		f'{zillow}/zhvi/County_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv',
		pjoin(kDataDir, 'zillow-home-values.csv'),
	)
	download_file(
		f'{zillow}/zori/County_zori_uc_sfrcondomfr_sm_month.csv',
		pjoin(kDataDir, 'zillow-rents.csv'),
	)

	# https://www.irs.gov/statistics/soi-tax-stats-migration-data
	for direction in ['in', 'out']:
		download_file(
			f'https://www.irs.gov/pub/irs-soi/county{direction}flow2324.csv',
			pjoin(kDataDir, f'irs-county-{direction}flow-2023-2024.csv'),
		)

	# Annual building permits, https://www.census.gov/construction/bps/
	housing = pjoin(kDataDir, 'census-housing')
	os.makedirs(housing, exist_ok=True)
	for year in range(2000, 2026):
		download_file(f'{census}/econ/bps/County/co{year}a.txt', pjoin(housing, f'co{year}a.txt'))
	popest = f'{census}/programs-surveys/popest'
	download_file(
		f'{popest}/datasets/2010-2020/housing/HU-EST2020_ALL.csv',
		pjoin(housing, 'HU-EST2020_ALL.csv'),
	)
	download_file(
		f'{popest}/tables/2020-2025/housing/totals/CO-EST2025-HU.xlsx',
		pjoin(housing, 'CO-EST2025-HU.xlsx'),
	)

	# https://www.fema.gov/flood-maps/products-tools/national-risk-index
	download_arcgis(
		'https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0',
		pjoin(kDataDir, 'fema-national-risk-index.csv'),
	)

	# https://www.census.gov/programs-surveys/acs/data/summary-file.html
	os.makedirs(pjoin(kDataDir, 'census-acs'), exist_ok=True)
	for table in [
		'b01002', 'b04006', 'b05001', 'b05002', 'b07003', 'b08007', 'b08013', 'b08201', 'b08301',
		'b08303', 'b11001', 'b11005', 'b12001', 'b21001', 'b25010', 'c16001', 'c18108',
	]:
		fn = f'acsdt5y2024-{table}.dat'
		download_survey_table(
			f'{census}/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/{fn}',
			pjoin(kDataDir, 'census-acs', fn),
		)

	missing = [
		f'laucnty{yy}.xlsx' for yy in ['22', '23', '24', '25']
		if not os.path.exists(pjoin(kDataDir, 'bls', f'laucnty{yy}.xlsx'))
	]
	if missing:
		print()
		print('Still needed, and must be saved by hand from https://www.bls.gov/lau/tables.htm')
		print('into data/bls/:', ', '.join(missing))
