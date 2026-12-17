"""
Generates data/noaa-weather/normals-1991-2020.csv from NOAA's 1991-2020
U.S. Climate Normals (https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals):
one row per weather station, with its location and the normals that
create_json.py uses.  Units: degrees Fahrenheit, inches, and meters
(elevation).  Takes a minute or two; downloads about 84 MB.

  python generate_weather_data.py

To use archives you've already downloaded instead:

  python generate_weather_data.py ANNUAL.tar.gz MONTHLY.tar.gz
"""

import csv, io, os, sys, tarfile

import requests

kAnnualUrl = 'https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/archive/us-climate-normals_1991-2020_v1.0.1_annualseasonal_multivariate_by-station_c20230404.tar.gz'
kMonthlyUrl = 'https://www.ncei.noaa.gov/data/normals-monthly/1991-2020/archive/us-climate-normals_1991-2020_v1.0.1_monthly_multivariate_by-station_c20230404.tar.gz'

kOutput = os.path.join('data', 'noaa-weather', 'normals-1991-2020.csv')


def open_archive(path_or_url):
	if os.path.exists(path_or_url):
		return tarfile.open(path_or_url)
	print('Downloading', path_or_url)
	r = requests.get(path_or_url, timeout=600)
	r.raise_for_status()
	return tarfile.open(fileobj=io.BytesIO(r.content))


def read_stations(archive):
	"""Yields each station's rows (a list of dicts) from a by-station archive."""
	for member in archive.getmembers():
		if not member.isfile() or not member.name.endswith('.csv'):
			continue
		with archive.extractfile(member) as f:
			rows = list(csv.DictReader(io.TextIOWrapper(f, encoding='utf-8')))
		yield [{k.strip(): v.strip() for k, v in row.items()} for row in rows]


def number(x):
	"""NOAA leaves values blank when there isn't enough data."""
	return float(x) if x not in ('', None) else None


if __name__ == '__main__':
	annual_src, monthly_src = sys.argv[1:3] if len(sys.argv) == 3 else (kAnnualUrl, kMonthlyUrl)

	stations = {}
	for rows in read_stations(open_archive(annual_src)):
		row = rows[0]
		stations[row['STATION']] = {
			'station': row['STATION'],
			'latitude': row['LATITUDE'],
			'longitude': row['LONGITUDE'],
			'elevation': row['ELEVATION'],
			'prcp': number(row.get('ANN-PRCP-NORMAL')),
			'snow': number(row.get('ANN-SNOW-NORMAL')),
			'temp': number(row.get('ANN-TAVG-NORMAL')),
		}

	for rows in read_stations(open_archive(monthly_src)):
		s = stations.setdefault(rows[0]['STATION'], {
			'station': rows[0]['STATION'],
			'latitude': rows[0]['LATITUDE'],
			'longitude': rows[0]['LONGITUDE'],
			'elevation': rows[0]['ELEVATION'],
		})
		for row in rows:
			month = {'01': 'jan', '04': 'apr', '07': 'jul', '10': 'oct'}.get(row['month'])
			if month is not None:
				s[f'temp-{month}'] = number(row.get('MLY-TAVG-NORMAL'))

	columns = ['station', 'latitude', 'longitude', 'elevation', 'prcp', 'snow', 'temp', 'temp-jan', 'temp-apr', 'temp-jul', 'temp-oct']
	with open(kOutput, 'w', newline='') as f:
		writer = csv.DictWriter(f, fieldnames=columns)
		writer.writeheader()
		for station in sorted(stations):
			s = stations[station]
			writer.writerow({k: '' if s.get(k) is None else s[k] for k in columns})
	print(f'Wrote {len(stations)} stations to {kOutput}')
