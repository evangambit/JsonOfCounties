# -*- coding: utf-8 -*-

import copy, csv, json, math, os, re

import shapefile

import matplotlib.pyplot as plt
import numpy as np

import os

pjoin = os.path.join

from shapely import geometry
from shapely.geometry import Point
from shapely.strtree import STRtree

import pandas as pd

def flatten_json(j, r = None, prefix = [], delimiter = '/'):
	if r is None:
		r = {}
	for k in j:
		assert delimiter not in k, k
		if type(j[k]) is dict:
			flatten_json(j[k], r, prefix + [k])
		else:
			r[delimiter.join(prefix + [k])] = j[k]
	return r

def pad(t, n, c=' '):
	t = str(t)
	return max(n - len(t), 0) * c + t

state_abbreviation_to_name = {
	"AL": "Alabama",
	"AK": "Alaska",
	"AZ": "Arizona",
	"AR": "Arkansas",
	"CA": "California",
	"CO": "Colorado",
	"CT": "Connecticut",
	"DE": "Delaware",
	"DC": "District of Columbia",
	"FL": "Florida",
	"GA": "Georgia",
	"GU": "Guam",
	"HI": "Hawaii",
	"ID": "Idaho",
	"IL": "Illinois",
	"IN": "Indiana",
	"IA": "Iowa",
	"KS": "Kansas",
	"KY": "Kentucky",
	"LA": "Louisiana",
	"ME": "Maine",
	"MD": "Maryland",
	"MA": "Massachusetts",
	"MI": "Michigan",
	"MN": "Minnesota",
	"MS": "Mississippi",
	"MO": "Missouri",
	"MT": "Montana",
	"NE": "Nebraska",
	"NV": "Nevada",
	"NH": "New Hampshire",
	"NJ": "New Jersey",
	"NM": "New Mexico",
	"NY": "New York",
	"NC": "North Carolina",
	"ND": "North Dakota",
	"OH": "Ohio",
	"OK": "Oklahoma",
	"OR": "Oregon",
	"PA": "Pennsylvania",
	"RI": "Rhode Island",
	"SC": "South Carolina",
	"SD": "South Dakota",
	"TN": "Tennessee",
	"TX": "Texas",
	"UT": "Utah",
	"VT": "Vermont",
	"VI": "Virgin Islands",
	"VA": "Virginia",
	"WA": "Washington",
	"WV": "West Virginia",
	"WI": "Wisconsin",
	"WY": "Wyoming",
}

state_name_to_abbreviation = {}
for k in state_abbreviation_to_name:
	state_name_to_abbreviation[state_abbreviation_to_name[k]] = k

fips_code_to_name = {
	"01": "Alabama",
	"02": "Alaska",
	"04": "Arizona",
	"05": "Arkansas",
	"06": "California",
	"08": "Colorado",
	"09": "Connecticut",
	"10": "Delaware",
	"11": "District of Columbia",
	"12": "Florida",
	"13": "Georgia",
	"15": "Hawaii",
	"16": "Idaho",
	"17": "Illinois",
	"18": "Indiana",
	"19": "Iowa",
	"20": "Kansas",
	"21": "Kentucky",
	"22": "Louisiana",
	"23": "Maine",
	"24": "Maryland",
	"25": "Massachusetts",
	"26": "Michigan",
	"27": "Minnesota",
	"28": "Mississippi",
	"29": "Missouri",
	"30": "Montana",
	"31": "Nebraska",
	"32": "Nevada",
	"33": "New Hampshire",
	"34": "New Jersey",
	"35": "New Mexico",
	"36": "New York",
	"37": "North Carolina",
	"38": "North Dakota",
	"39": "Ohio",
	"40": "Oklahoma",
	"41": "Oregon",
	"42": "Pennsylvania",
	"44": "Rhode Island",
	"45": "South Carolina",
	"46": "South Dakota",
	"47": "Tennessee",
	"48": "Texas",
	"49": "Utah",
	"50": "Vermont",
	"51": "Virginia",
	"53": "Washington",
	"54": "West Virginia",
	"55": "Wisconsin",
	"56": "Wyoming",
	"60": "American Samoa",
	"66": "Guam",
	"69": "Northern Mariana Islands",
	"72": "Puerto Rico",
	"78": "Virgin Islands",
}

state_name_to_fips_code = {
	"Alabama": "01",
	"Alaska": "02",
	"Arizona": "04",
	"Arkansas": "05",
	"California": "06",
	"Colorado": "08",
	"Connecticut": "09",
	"Delaware": "10",
	"District of Columbia": "11",
	"Florida": "12",
	"Georgia": "13",
	"Hawaii": "15",
	"Idaho": "16",
	"Illinois": "17",
	"Indiana": "18",
	"Iowa": "19",
	"Kansas": "20",
	"Kentucky": "21",
	"Louisiana": "22",
	"Maine": "23",
	"Maryland": "24",
	"Massachusetts": "25",
	"Michigan": "26",
	"Minnesota": "27",
	"Mississippi": "28",
	"Missouri": "29",
	"Montana": "30",
	"Nebraska": "31",
	"Nevada": "32",
	"New Hampshire": "33",
	"New Jersey": "34",
	"New Mexico": "35",
	"New York": "36",
	"North Carolina": "37",
	"North Dakota": "38",
	"Ohio": "39",
	"Oklahoma": "40",
	"Oregon": "41",
	"Pennsylvania": "42",
	"Rhode Island": "44",
	"South Carolina": "45",
	"South Dakota": "46",
	"Tennessee": "47",
	"Texas": "48",
	"Utah": "49",
	"Vermont": "50",
	"Virginia": "51",
	"Washington": "53",
	"West Virginia": "54",
	"Wisconsin": "55",
	"Wyoming": "56",
	"American Samoa": "60",
	"Guam": "66",
	"Northern Mariana Islands": "69",
	"Puerto Rico": "72",
	"Virgin Islands": "78",
}

not_states = set([
	"American Samoa",
	"Guam",
	"Northern Mariana Islands",
	"Puerto Rico",
	"Virgin Islands",
])

# Maps formly independent cities to the counties they
# now belong to.  This way we can add the deaths from
# these cities (which the CDC keeps separate, since its
# data goes back to 1999) to the counties the cities
# now belong to.
#
# Keyed by FIPS code: former city -> county it merged into.
former_independent_city_fips_to_county_fips = {
	"51560": "51005",  # clifton forge city, VA -> alleghany county, VA
	"51515": "51019",  # bedford city, VA -> bedford county, VA
}

# Counties whose FIPS code changed: old code -> current code.
kFipsRenames = {
	# Shannon County, SD renamed to Oglala Lakota County (2015)
	"46113": "46102",
	# Wade Hampton Census Area, AK renamed to Kusilvak Census Area (2015)
	"02270": "02158",
}
kFipsRenamesReversed = {v: k for k, v in kFipsRenames.items()}

def all_fips(state=None):
	with open('base.json', 'r') as f:
		base = json.load(f)
	return [
		c['fips']
		for state_name in base if state is None or state_name == state
		for c in base[state_name].values()
	]

class CountyNameMerger:
	kHardCoded = {
		"Alabama": {
			"de kalb": "dekalb county",	
		},
		"Alaska": {
			"anchorage borough": "anchorage municipality",
			"juneau borough": "juneau city and borough",
			"petersburg borough/census area": "petersburg borough",
			"sitka borough": "sitka city and borough",
			"skagway-hoonah-angoon census area" : "skagway municipality",
			"wrangell-petersburg census area": "wrangell city and borough",
			"yakutat borough": "yakutat city and borough",
			# Formerly known as Wade Hampton Census Area
			"wade hampton census area": "kusilvak census area",
			# Renamed in 2008
			"prince of wales-outer ketchikan census area": "prince of wales-hyder census area",

			"anchorage borough/municipality": "anchorage municipality",
			"juneau borough/city": "juneau city and borough",
			"sitka borough/city": "sitka city and borough",
			"wrangell borough/city": "wrangell city and borough",
			"yakutat borough/city": "yakutat city and borough",

			"municipality of anchorage": "anchorage municipality",
			"city and borough of juneau": "juneau city and borough",
			"petersburg census area": "petersburg borough",
		},
		"California": {
			"san francisco county/city": "san francisco county",
		},
		"Colorado": {
			"broomfield county/city": "broomfield county",
		},
		"District of Columbia": {
			"washington": "district of columbia",
			"district of columbia county": "district of columbia",
		},
		"Florida": {
			"de soto": "desoto county",
		},
		"Georgia": {
			"de kalb": "dekalb county",
		},
		"Idaho": {
			"fremont (includes yellowstone park)": "fremont county"
		},
		"Illinois": {
			"la salle": "lasalle county",
			"du page": "dupage county",
			"de kalb": "dekalb county",
		},
		"Indiana": {
			"de kalb": "dekalb county",
			"de kalb county": "dekalb county",
			"la porte county": "laporte county",
			"la porte": "laporte county",
			"de kalb": "dekalb county",
			"la grange": "lagrange county",
		},
		"Iowa": {
			"o brien": "o'brien county",
		},
		"Louisiana": {
			"la salle parish": "lasalle parish",
			"la salle": "lasalle parish",
		},
		"Maryland": {
			"baltimore (independent city)": "baltimore city",
			"baltimore city county": "baltimore city",
			"prince georges": "prince george's county",
			"queen annes": "queen anne's county",
			"st. marys": "st. mary's county",
		},
		"Mississippi": {
			"de soto": "desoto county",
		},
		"Missouri": {
			"jackson county (including other portions of kansas city)": "jackson county",
			"city of st. louis": "st. louis city",
			"st. louis city county": "st. louis city",
			"Jackson County (including other portions of Kansas City)": "Jackson County",
			"de kalb": "dekalb county",
		},
		"Nevada": {
			"carson city county": "carson city"
		},
		"New Mexico": {
			"debaca county": "de baca county",
			"dona ana county": "doña ana county",
			"dona ana": "doña ana county",
		},
		"North Dakota": {
			"la moure": "lamoure county",
		},
		"Pennsylvania": {
			"mc kean county": "mckean county",
		},
		"South Dakota": {
			"shannon county": "oglala lakota county",
			"shannon": "oglala lakota county",
		},
		"Tennessee": {
			"de kalb": "dekalb county",	
		},
		"Texas": {
			"de witt": "dewitt county",
		},
		"Virginia": {
			"colonial heights cit": "colonial heights city"
		}
	}


# if county not in states[state] and county + ' county' in states[state]:
# 	county = county + ' county'
# if county not in states[state] and county + ' parish' in states[state]:
# 	county = county + ' parish'
# assert county in states[state], f'{county}, {state}'


	def __init__(self):
		with open('base.json', 'r') as f:
			self.states = json.load(f)

	def candidate_names(self, state, name):
		"""
		The names in base.json that a data source's county name could refer
		to, most likely first, e.g. "de kalb" -> ["dekalb county", ...].
		"""
		hardCoded = CountyNameMerger.kHardCoded.get(state, {})
		county = name.lower()
		if county[:3] == 'st ':
			county = 'st. ' + county[3:]

		if county[-19:] == ' (independent city)':
			if county[-23:-18] != 'city ':
				county = county[:-19] + ' city'
			else:
				county = county[:-19]

		if county[-12:] == ' county/city':
			county = county[:-5]
		if county[-12:] == ' county/town':
			county = county[:-5]

		candidates = [hardCoded.get(county), county, county + ' county']
		if state == 'Louisiana':
			candidates.append(county + ' parish')
		if state == 'Connecticut':
			candidates.append(county + ' planning region')
		if state == 'Alaska':
			candidates += [county + suffix for suffix in [' borough', ' census area', ' city and borough', ' municipality']]
		base_names = self.states.get(state, {})
		return county, [c for c in candidates if c in base_names]

	def match_names(self, state, source_names, stale):
		"""
		Maps each county name used by a data source to the name used in
		base.json, e.g. "de kalb" -> "dekalb county".  Every source name
		must match a county, unless it is listed in `stale` (counties that
		no longer exist, like Connecticut's pre-2022 counties).
		"""
		M = {}
		for name in source_names:
			county, candidates = self.candidate_names(state, name)
			for candidate in candidates:
				if candidate not in M.values():
					M[name] = candidate
					break
			else:
				assert name in stale or county in stale, f'{state}: no county matches "{name}"'

		return M

	def fips_of(self, state, name):
		"""The FIPS code of the county called `name`, or None."""
		_, candidates = self.candidate_names(state, name)
		return self.states[state][candidates[0]]['fips'] if candidates else None

	def merge_with_fips(self, counties, missing=set()):
		"""
		Adds counties[fips] to every county in base.json.  Every county must
		be present in `counties` unless its FIPS code is in `missing`.
		"""
		for state_name in self.states:
			for county_name in self.states[state_name]:
				county = self.states[state_name][county_name]
				fips = county["fips"]
				# Prefer a county's current code, but accept its old one.
				for candidate in [kFipsRenames.get(fips, fips), fips, kFipsRenamesReversed.get(fips)]:
					if candidate in counties:
						fips = candidate
						break
				if fips in missing:
					continue
				self.add_to_json(county, counties[fips])

	def merge(self, states, allow_missing=False, missing=set(), stale={}):
		"""
		Like merge_with_fips, but `states` is keyed by state name and then
		county name, e.g. { "Alabama": { "de kalb": {...} } }.
		"""
		matched = set()
		for state in states:
			M = self.match_names(state, list(states[state].keys()), stale.get(state, set()))
			for county in M:
				base = self.states[state][M[county]]
				self.add_to_json(base, states[state][county])
				matched.add(base['fips'])

		if not allow_missing:
			unmatched = set(all_fips()) - matched - set(missing)
			assert len(unmatched) == 0, f'no data for {sorted(unmatched)}'

	def add_to_json(self, base, addition):
		for k in addition:
			assert k not in base, f'base already has "{k}"'
			base[k] = addition[k]

def get_geometry():
	counties = {}

	sf = shapefile.Reader(pjoin('data', 'tl_2025_us_county', 'tl_2025_us_county.shp'))

	# Add geometric data for countries.
	for s in sf:
		state = fips_code_to_name[s.record.STATEFP]
		if state in not_states:
			continue
		fips = s.record.GEOID
		county_name = s.record.NAMELSAD.lower()

		# There is one county that crosses from negative
		# to positive longitudes, which screws up center-point
		# computations.  To fix this we subtact 360 from
		# positive longitudes.
		poly = geometry.Polygon([(x - 360 if x > 0 else x, y) for x, y in s.shape.points])

		# We explicitly compute centroids rather than use
		# s.record.INTPTLAT and s.record.INTPTLON, since
		# I can't find any documentation of how these
		# points are actually picked.  We use the convex
		# hull since some 'polygons' are weird, due to some
		# islands containing islands of territory (figuratively
		# and literally).
		center = poly.convex_hull.centroid

		counties[fips] = {
			"land_area (km^2)": s.record.ALAND / 1e6,
			"area (km^2)": (s.record.ALAND + s.record.AWATER) / 1e6,

			# NOTE: we don't undo the "- 360" transformation
			# above, since most use cases probably *prefer*
			# not having to deal with the wrapping behavior.
			"longitude (deg)": center.x,
			"latitude (deg)": center.y,
		}

	return counties

def get_bordering_pairs(*path):
	"""
	Returns (fips, fips) for every two counties in a shapefile that share a
	border.  Such counties share its exact vertices, so we look for line
	segments in common.  Counties that only touch at a corner don't count.
	"""
	owners = {}
	for s in shapefile.Reader(pjoin(*path)):
		if fips_code_to_name[s.record.STATEFP] in not_states:
			continue
		ends = list(s.shape.parts[1:]) + [len(s.shape.points)]
		for start, end in zip(s.shape.parts, ends):
			ring = s.shape.points[start:end]
			for a, b in zip(ring, ring[1:]):
				if a != b:
					owners.setdefault((min(a, b), max(a, b)), set()).add(s.record.GEOID)
	return { (a, b) for fipses in owners.values() for a in fipses for b in fipses if a != b }

# Counties separated by open water but connected by a bridge or tunnel.
# Checked against the roads in the Census Bureau's TIGER/Line files.
kBridges = {
	('06001', '06081'),  # Alameda - San Mateo, CA: San Mateo-Hayward and Dumbarton
	('06013', '06041'),  # Contra Costa - Marin, CA: Richmond-San Rafael
	('12081', '12103'),  # Manatee - Pinellas, FL: Sunshine Skyway
	('24003', '24035'),  # Anne Arundel - Queen Anne's, MD: Chesapeake Bay Bridge
	('24017', '51099'),  # Charles, MD - King George, VA: Nice
	('26031', '26097'),  # Cheboygan - Mackinac, MI: Mackinac
	('34017', '36085'),  # Hudson, NJ - Staten Island, NY: Bayonne
	('34023', '36085'),  # Middlesex, NJ - Staten Island, NY: Outerbridge Crossing
	('34039', '36085'),  # Union, NJ - Staten Island, NY: Goethals
	('36047', '36085'),  # Brooklyn - Staten Island, NY: Verrazzano-Narrows
	('37015', '37041'),  # Bertie - Chowan, NC: Chowan River
	('37041', '37187'),  # Chowan - Washington, NC: Albemarle Sound
	('37055', '37177'),  # Dare - Tyrrell, NC: Alligator River
	('39043', '39123'),  # Erie - Ottawa, OH: Sandusky Bay
	('41007', '53049'),  # Clatsop, OR - Pacific, WA: Astoria-Megler
	('44001', '44005'),  # Bristol - Newport, RI: Mount Hope
	('44005', '44009'),  # Newport - Washington, RI: Jamestown Verrazzano
	('51093', '51700'),  # Isle of Wight - Newport News, VA: James River
	('51103', '51119'),  # Lancaster - Middlesex, VA: Norris
	('51131', '51810'),  # Northampton - Virginia Beach, VA: Chesapeake Bay Bridge-Tunnel
	('51650', '51710'),  # Hampton - Norfolk, VA: Hampton Roads
	('51700', '51800'),  # Newport News - Suffolk, VA: Monitor-Merrimac
	('53029', '53057'),  # Island - Skagit, WA: Deception Pass
	('53031', '53035'),  # Jefferson - Kitsap, WA: Hood Canal
}

# Island counties with no bridge or land border, linked to the counties
# they're most naturally connected to.
kIslandNeighbors = {
	('02013', '02016'),  # Aleutians East - Aleutians West, AK
	('15001', '15009'),  # Hawaii - Maui, HI
	('15003', '15007'),  # Honolulu - Kauai, HI
	('15003', '15009'),  # Honolulu - Maui, HI
	('25001', '25007'),  # Barnstable - Dukes (Martha's Vineyard), MA
	('25007', '25019'),  # Dukes - Nantucket, MA
	('53055', '53057'),  # San Juan - Skagit, WA
}

def get_neighbors():
	"""
	Lists the counties that share a border with each county, or that are
	connected to it by a bridge or tunnel across open water.

	Counties in the TIGER shapefile extend into the water, so ones on
	opposite shores share a border.  Those in the cartographic boundary file
	are clipped to the shoreline, but they're also simplified, which makes a
	few counties that only touch at a corner share a border.  So neighbors
	must share a border in both, or be listed above.
	"""
	pairs = (
		get_bordering_pairs('data', 'tl_2025_us_county', 'tl_2025_us_county.shp') &
		get_bordering_pairs('data', 'cb_2025_us_county_500k', 'cb_2025_us_county_500k.shp')
	)
	for a, b in kBridges | kIslandNeighbors:
		pairs |= { (a, b), (b, a) }
	neighbors = { fips: [] for fips in all_fips() }
	for a, b in sorted(pairs):
		neighbors[a].append(b)
	return { fips: { 'neighbors': n } for fips, n in neighbors.items() }

class Locator:
	"""
	Finds the county (as of the shapefile's vintage) that contains a point,
	or that a city, town or zip code lies in, using the Census Bureau's
	Gazetteer files for the centers of places, towns and zip codes.
	"""
	_instance = None

	@classmethod
	def get(cls):
		if cls._instance is None:
			cls._instance = Locator()
		return cls._instance

	def __init__(self):
		sf = shapefile.Reader(pjoin('data', 'tl_2025_us_county', 'tl_2025_us_county.shp'))
		self.fips = []
		shapes = []
		for s in sf.iterShapeRecords():
			self.fips.append(s.record.GEOID)
			shapes.append(geometry.shape(s.shape.__geo_interface__))
		self.shapes = shapes
		self.tree = STRtree(shapes)

		def read(fn):
			with open(pjoin('data', 'gazetteer', fn), 'r', encoding='utf-8') as f:
				return [{k.strip(): v.strip() for k, v in row.items()} for row in csv.DictReader(f, delimiter='|')]

		self.zcta = {r['GEOID']: (float(r['INTPTLAT']), float(r['INTPTLONG'])) for r in read('2025_Gaz_zcta_national.txt')}

		# (state, lowercase name without "city", "town", etc.) -> set of county FIPS
		self.cousubs = {}
		for r in read('2025_Gaz_cousubs_national.txt'):
			self.cousubs.setdefault((r['USPS'], Locator.bare_name(r['NAME'])), set()).add(r['GEOID'][:5])
		self.places = {}
		for r in read('2025_Gaz_place_national.txt'):
			point = (float(r['INTPTLAT']), float(r['INTPTLONG']))
			self.places.setdefault((r['USPS'], Locator.bare_name(r['NAME'])), []).append(point)
			# Consolidated city-counties are listed as e.g. "Nashville-Davidson
			# metropolitan government (balance)"; also index them as "nashville".
			if r['NAME'].endswith('(balance)') and '-' in r['NAME']:
				self.places.setdefault((r['USPS'], r['NAME'].split('-')[0].lower()), []).append(point)

	@staticmethod
	def bare_name(name):
		"""'Indianapolis city (balance)' -> 'indianapolis'; 'Abanda CDP' -> 'abanda'."""
		name = re.sub(r"\s*\(.*\)$", "", name)
		words = name.split(' ')
		while len(words) > 1 and (words[-1].islower() or words[-1] == 'CDP'):
			words.pop()
		return ' '.join(words).lower()

	def county_at(self, lat, lon):
		p = Point(lon, lat)
		for i in self.tree.query(p):
			if self.shapes[i].covers(p):
				return self.fips[i]
		return None

	def county_of_zip(self, zipcode):
		if zipcode not in self.zcta:
			return None
		return self.county_at(*self.zcta[zipcode])

	def county_of_city(self, state, city):
		"""Returns None if the city isn't found or is ambiguous."""
		name = re.sub(r"\s*\(.*\)$", "", city).lower()
		# "Shelby Township" is "Shelby charter township" to the Census Bureau.
		for name in [name, re.sub(r" (township|city|town|village)$", "", name)]:
			key = (state, name)
			counties = self.cousubs.get(key, set())
			if len(counties) == 1:
				return next(iter(counties))
			counties = {self.county_at(*p) for p in self.places.get(key, [])} - {None}
			if len(counties) == 1:
				return next(iter(counties))
		return None

# Counties that no longer exist: Connecticut's eight counties (replaced by
# nine planning regions in 2022) and Valdez-Cordova Census Area, AK (split
# into Chugach and Copper River Census Areas in 2019).
kDefunctFips = {'09001', '09003', '09005', '09007', '09009', '09011', '09013', '09015', '02261'}

# The counties that replaced them.  Sources older than these counties have
# no data for them.
kNewFips = {'09110', '09120', '09130', '09140', '09150', '09160', '09170', '09180', '09190', '02063', '02066'}

# County names (lowercase, with and without suffix) of the defunct counties,
# for sources that identify counties by name.
kDefunctNames = {
	'Connecticut': {
		n + suffix
		for n in ['fairfield', 'hartford', 'litchfield', 'middlesex', 'new haven', 'new london', 'tolland', 'windham']
		for suffix in ['', ' county']
	},
	'Alaska': {'valdez-cordova', 'valdez-cordova census area'},
}

# Connecticut villages that have their own (PO box) zip codes but aren't
# in the Census Bureau's lists of places or towns, mapped to their town.
kCtVillageToTown = {
	'abington': 'Pomfret',
	'ballouville': 'Killingly',
	'east glastonbury': 'Glastonbury',
	'east windsor hill': 'South Windsor',
	'east woodstock': 'Woodstock',
	'grosvenor dale': 'Thompson',
	'mansfield depot': 'Mansfield',
	'pequabuck': 'Plymouth',
	'poquonock': 'Windsor',
	'redding ridge': 'Redding',
	'south britain': 'Southbury',
	'staffordville': 'Stafford',
	'stevenson': 'Monroe',
	'versailles': 'Sprague',
	'west mystic': 'Groton',
}

def get_zips():
	with open(pjoin('data', 'zip_county_fips_2018_03.csv'), 'r') as f:
		reader = csv.reader(f, delimiter=',')
		header = next(reader)
		rows = [row for row in reader]

	counties = {}
	unplaced = []

	for zipcode, fips, city, state, county, _ in rows:
		if state in ["PR", "GU", "VI"]:
			continue
		if fips in kDefunctFips:
			locator = Locator.get()
			town = kCtVillageToTown.get(city.lower(), city) if state == 'CT' else city
			# The town is more reliable than the zip code's center, which can
			# fall outside the town in large rural zip codes.
			fips = locator.county_of_city(state, town) or locator.county_of_zip(zipcode)
			if fips is None:
				unplaced.append((zipcode, city, state))
				continue
		if fips not in counties:
			counties[fips] = {
				'zip-codes': []
			}
		counties[fips]['zip-codes'].append(zipcode)

	if unplaced:
		print(f'zip codes: could not place {len(unplaced)} zip codes from defunct counties: {unplaced}')

  # kusilvak census area
	counties["02158"] = {
		"zip-codes": [
			"99554", "99563", "99581", "99585", "99604", "99620", "99632", "99650", "99657", "99658", "99662", "99666"
		]
	}
	# oglala lakota county
	counties["46113"] = {
		"zip-codes": [
			"57716", "57752", "57756", "57764", "57770", "57772", "57794",
		]
	}
	return counties

def get_demographics():
	age_code_to_group = {
	  0: "all",
		1: "0-4",
		2: "5-9",
		3: "10-14",
		4: "15-19",
		5: "20-24",
		6: "25-29",
		7: "30-34",
		8: "35-39",
		9: "40-44",
		10: "45-49",
		11: "50-54",
		12: "55-59",
		13: "60-64",
		14: "65-69",
		15: "70-74",
		16: "75-79",
		17: "80-84",
		18: "85+"
	}

	# Each file's YEAR column codes are listed in its file layout:
	# https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2010-2019/cc-est2019-alldata.pdf
	# https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2020-2025/CC-EST2025-ALLDATA.pdf
	# Codes 1 and 2 of the 2010-2019 file and code 1 of the 2020-2025 file are
	# April census-based estimates; they are overwritten by the July estimate
	# for the same year, which comes later in the file.
	files = [
		('cc-est2019-alldata.csv', {
			"1": "2010", "2": "2010", "3": "2010", "4": "2011", "5": "2012", "6": "2013",
			"7": "2014", "8": "2015", "9": "2016", "10": "2017", "11": "2018", "12": "2019",
		}),
		('cc-est2025-alldata.csv', {
			"1": "2020", "2": "2020", "3": "2021", "4": "2022", "5": "2023", "6": "2024", "7": "2025",
		}),
	]
	# Race, sex and age come from the latest year of the latest file.
	kLatestFile, kLatestYearCode = 'cc-est2025-alldata.csv', '7'

	counties = {}
	populations = {}

	for fn, year_code_to_year in files:
		# The Census Bureau publishes these files in Latin-1 (e.g. "Doña Ana").
		with open(pjoin('data', fn), 'r', encoding='latin-1') as f:
			reader = csv.reader(f, delimiter=',')
			header = next(reader)
			rows = [row for row in reader]
		assert header[:8] == ['SUMLEV', 'STATE', 'COUNTY', 'STNAME', 'CTYNAME', 'YEAR', 'AGEGRP', 'TOT_POP']
		for row in rows:
			fips = row[1] + row[2]
			year = year_code_to_year[row[5]]

			if fips not in populations:
				populations[fips] = {}

			age_group = int(row[6])
			total = int(row[7])

			if age_group == 0:
				populations[fips][year] = total

			if fn != kLatestFile or row[5] != kLatestYearCode:
				continue

			if age_group == 0:
				# age group "0" is everyone.  We grab racial data from
				# this row.  The racial break down done by the Census
				# Bureau is... intense, with 73 different columns.  To
				# keep the file size reasonable I don't track them all.
				# Fortunately the code and data is freely available so
				# it is trivial for you to add more columns if you like!

				# We assume this is the first row we see.
				assert fips not in counties
				counties[fips] = {}
				counties[fips]['race'] = {}
				counties[fips]['age'] = {}

				counties[fips]['male'] = int(row[8])
				counties[fips]['female'] = int(row[9])

				counties[fips]['population'] = total

				counties[fips]['race']['non_hispanic_white_alone_male'] = int(row[34]) / total
				counties[fips]['race']['non_hispanic_white_alone_female'] = int(row[35]) / total

				counties[fips]['race']['black_alone_male'] = int(row[12]) / total
				counties[fips]['race']['black_alone_female'] = int(row[13]) / total

				counties[fips]['race']['asian_alone_male'] = int(row[16]) / total
				counties[fips]['race']['asian_alone_female'] = int(row[17]) / total

				counties[fips]['race']['hispanic_male'] = int(row[56]) / total
				counties[fips]['race']['hispanic_female'] = int(row[57]) / total

			else:
				counties[fips]['age'][age_code_to_group[int(row[6])]] = int(row[7]) / counties[fips]['population']

	for fip in counties:
		counties[fip]['population'] = populations[fip]

	return counties

def get_cdc_deaths():
	counties = {}
	fns = [
		"Compressed Mortality, 1999-2019 (all suicides).txt",
		"Compressed Mortality, 1999-2019 (firearm suicides).txt",
		"Compressed Mortality (assaults), 1999-2019.txt",
		"Compressed Mortality (land vehicle deaths; ICD-10 codes V01-V89), 1999-2019.txt"
	]
	for varname, fn in zip(['suicides', 'firearm suicides', 'homicides', 'vehicle'], fns):
		with open(pjoin('data', 'CDC', fn), 'r') as f:
			reader = csv.reader(f, delimiter='\t', quotechar='"')
			rows = [row for row in reader]
		header = rows[0]
		rows = rows[1:]
		rows = rows[:rows.index(['---']) - 1]
		former_independent_cities = {}
		for row in rows:
			_, county, fips, deaths, _, _ = row
			county = county.lower()
			state = state_abbreviation_to_name[county.split(', ')[-1].upper()]
			county = ', '.join(county.split(', ')[:-1])

			# These counties changed their names recently, and rows with
			# both the old names and new names are found in the CDC
			# dataset, so we simply ignore these names.
			if county in ['prince of wales-outer ketchikan census area', 'skagway-hoonah-angoon census area', "wrangell-petersburg census area"]:
				continue

			if deaths == 'Suppressed':
				deaths = None
			elif deaths == 'Missing':
				deaths = -1
			else:
				deaths = int(deaths) / 21.0

			if fips in former_independent_city_fips_to_county_fips:
				former_independent_cities[former_independent_city_fips_to_county_fips[fips]] = deaths
				continue

			if fips not in counties:
				counties[fips] = {
					"deaths": {}
				}
			assert varname not in counties[fips]["deaths"]
			counties[fips]["deaths"][varname] = deaths

		# Add formly independent cities to their respective counties.
		for county_fips, city_deaths in former_independent_cities.items():
			county_deaths = counties[county_fips]["deaths"][varname]
			# If the county's value was suppressed (None) or missing (-1),
			# we leave it as is.  If only the city's value was suppressed
			# or missing, we keep the county's value alone.
			if county_deaths is None or county_deaths == -1:
				continue
			if city_deaths is None or city_deaths == -1:
				continue
			counties[county_fips]["deaths"][varname] = county_deaths + city_deaths

	return counties

# Labor force data from the BLS's Local Area Unemployment Statistics
# (https://www.bls.gov/lau/).  2000-2023 come from the USDA's copy of the BLS
# data, which is the only one a script can download.  For 2022 onward we
# prefer the BLS's own county files (data/bls/laucntyYY.xlsx, saved by hand;
# see download_data.py): they are more recent, and the USDA's copy still
# uses Connecticut's old counties, so without them Connecticut has no data
# for those years.  Note: the BLS's 2025 annual averages exclude October 2025, when
# data wasn't collected due to the federal government shutdown.
kBlsFirstYear = 2022

def get_labor_force():
	counties = {}

	for fips, attrs in read_ers('ers-unemployment.csv').items():
		for year in range(2000, 2024):
			if f'Civilian_labor_force_{year}' not in attrs:
				continue
			counties.setdefault(fips, {'bls': {}})['bls'][str(year)] = {
				'labor_force': float(attrs[f'Civilian_labor_force_{year}']),
				'employed': float(attrs[f'Employed_{year}']),
				'unemployed': float(attrs[f'Unemployed_{year}']),
			}

	missing = []
	for year in range(kBlsFirstYear, 2026):
		path = pjoin('data', 'bls', f'laucnty{year % 100:02d}.xlsx')
		if not os.path.exists(path):
			missing.append(path)
			continue
		df = pd.read_excel(path, header=None, dtype=str)
		for row in df.itertuples(index=False):
			laus_code, state_fips, county_fips, _, row_year, labor_force, employed, unemployed, _ = row
			if not (isinstance(laus_code, str) and laus_code.startswith('CN')):
				continue  # Title, header and footnote rows
			assert row_year == str(year), (path, row)
			if state_fips == '72':  # Puerto Rico
				continue
			counties.setdefault(state_fips + county_fips, {'bls': {}})['bls'][str(year)] = {
				'labor_force': float(labor_force),
				'employed': float(employed),
				'unemployed': float(unemployed),
			}
	if missing:
		print('labor force: missing BLS files (see download_data.py):', ', '.join(missing))

	return counties

kPoliceShootingYears = [str(y) for y in range(2015, 2025)]

# The Washington Post's database of fatal police shootings, 2015-2024
# (https://github.com/washingtonpost/data-police-shootings, "v2").  The Post
# stopped adding shootings after 2024.  Each shooting is placed in a county
# by its coordinates when it has them, otherwise by the county or city the
# Post lists.
def get_fatal_police_shootings(merger):
	locator = Locator.get()
	counts = {}
	unplaced = []
	with open(pjoin('data', 'fatal-police-shootings-data-v2.csv'), 'r', encoding='utf-8') as f:
		rows = list(csv.DictReader(f))
	for row in rows:
		state = state_abbreviation_to_name[row['state']]
		fips = None
		if row['latitude'] and row['longitude']:
			fips = locator.county_at(float(row['latitude']), float(row['longitude']))
		if fips is None and row['county']:
			fips = merger.fips_of(state, row['county'])
		if fips is None and row['city']:
			fips = merger.fips_of(state, row['city']) or locator.county_of_city(row['state'], row['city'])
		if fips is None:
			unplaced.append(row['id'])
			continue

		year = row['date'][:4]
		armed_with = row['armed_with'].split(';')
		c = counts.setdefault(fips, {})
		c[f'total-{year}'] = c.get(f'total-{year}', 0) + 1
		if armed_with == ['unarmed']:
			c[f'unarmed-{year}'] = c.get(f'unarmed-{year}', 0) + 1
		if 'gun' in armed_with:
			c[f'firearmed-{year}'] = c.get(f'firearmed-{year}', 0) + 1

	print(f'police shootings: placed {len(rows) - len(unplaced)} of {len(rows)}')

	# Counties with no shootings get zeros.
	r = {}
	for fips in all_fips():
		c = counts.get(fips, {})
		r[fips] = {
			'fatal_police_shootings': {
				f'{kind}-{year}': c.get(f'{kind}-{year}', 0)
				for year in kPoliceShootingYears
				for kind in ['total', 'unarmed', 'firearmed']
			}
		}
	return r

def get_police_deaths():
	states = {}

	with open(pjoin('data', 'police-deaths-2019.txt'), 'r') as f:
		lines = f.readlines()[8:]
	lines = [line.strip() for line in lines]
	F = {}
	for i in range(0, len(lines), 5):
		name = lines[i + 0]
		cause = lines[i + 2]
		F[cause] = F.get(cause, 0) + 1
		location = lines[i + 3]
		state = state_abbreviation_to_name[location[-2:]]
		county = location[:-4].lower()
		if state not in states:
			states[state] = {}
		if county not in states[state]:
			states[state][county] = {}
		states[state][county]['police_deaths'] = states[state][county].get('police_deaths', 0) + 1

	return states

def get_avg_income():
	states = {}
	for fn in os.listdir(pjoin('data', 'CAINC1')):
		with open(pjoin('data', 'CAINC1', fn), 'r', encoding='Latin-1') as f:
			reader = csv.reader(f, delimiter=',')
			header = next(reader)
			rows = [row for row in reader]
			for row in rows[3:-1]:
				if len(row) < 7:
					continue

				if row[6] != 'Per capita personal income (dollars) 2/':
					continue

				# This is an effective way to ensure the row is
				# sensible (and not a footer / footnote).
				try:
					avg_income = int(row[-1])
				except ValueError:
					continue

				loc = row[1]
				# ignore fotenotes...
				while loc[-1] == '*':
					loc = loc[:-1]
				assert loc[-4:-2] == ', '
				county = loc[:-4].lower()
				state = state_abbreviation_to_name[loc[-2:]]

				if state not in states:
					states[state] = {}

				# These counties are combined...
				if loc == 'Maui + Kalawao, HI':
					assert "maui county" not in states[state]
					assert "kalawao county" not in states[state]
					states[state]['maui county'] = {
						"avg_income": avg_income
					}
					states[state]['kalawao county'] = {
						"avg_income": avg_income
					}
					continue

				# Independent cities are merged with their surrounding counties.
				# We un-merge them here.
				if '+' in county:
					parts = [x.strip() for x in re.findall(r"[^,\+]+", county)]
					assert parts[0] + ' county' not in states[state]
					states[state][parts[0] + ' county'] = {
						"avg_income": avg_income
					}
					for part in parts[1:]:
						if part[-5:] != ' city':
							part += ' city'
						assert part not in states[state]
						states[state][part] = {}
						states[state][part]['avg_income'] = avg_income
					continue

				assert county not in states[state]
				states[state][county] = {
					"avg_income": avg_income
				}

	for state in states:
		for county in states[state]:
			assert 'avg_income' in states[state][county]

	return states

def read_ers(fn):
	"""
	Reads one of the USDA Economic Research Service's county-level data
	sets (https://www.ers.usda.gov/data-products/county-level-data-sets),
	which have one row per (county, attribute), into
	{ fips: { attribute: value } }.
	"""
	r = {}
	with open(pjoin('data', fn), 'r', encoding='latin-1') as f:
		reader = csv.reader(f)
		next(reader)
		for fips, _, _, attribute, value in reader:
			r.setdefault(fips.zfill(5), {})[attribute] = value
	return r

def get_poverty():
	fips2poverty = {}
	for fips, attrs in read_ers('ers-poverty.csv').items():
		if 'PCTPOVALL_2023' in attrs:
			fips2poverty[fips] = {
				'poverty-rate': float(attrs['PCTPOVALL_2023'])
			}
	return fips2poverty

def get_rural_urban_code():
	"""
	The USDA's Rural-Urban Continuum Codes (2023), from 1 (metro area of at
	least 1 million people) to 9 (rural and not adjacent to a metro area).
	"""
	return {
		fips: { 'rural-urban-code': int(attrs['RUCC_2023']) }
		for fips, attrs in read_ers('ers-rural-urban-codes.csv').items()
		if attrs.get('RUCC_2023', '').isdigit()
	}

def get_education():
	columns = {
		'less-than-high-school': 'Percent of adults who are not high school graduates, 2019-23',
		'high-school': 'Percent of adults who are high school graduates (or equivalent), 2019-23',
		'some-college': 'Percent of adults completing some college or associate degree, 2019-23',
		'bachelors+': "Percent of adults with a bachelor's degree or higher, 2019-23",
	}
	fips2edu = {}
	for fips, attrs in read_ers('ers-education.csv').items():
		if columns['bachelors+'] not in attrs:
			continue
		fips2edu[fips] = {
			'edu': {
				k: float(attrs[col]) if attrs.get(col, '') != '' else None
				for k, col in columns.items()
			}
		}
	return fips2edu

def get_covid():
	fips2covid = {}

	for varname, fn in zip(['deaths', 'confirmed'], ['covid_deaths_usafacts.csv', 'covid_confirmed_usafacts.csv']):
		with open(pjoin('data', fn), 'r') as f:
			reader = csv.reader(f, delimiter=',')
			header = next(reader)

			countyColumn = header.index('countyFIPS')
			stateColumn = header.index('State')

			rows = [row for row in reader]
			for row in rows:
				for date in [date for date in header if re.match(r"\d{4}-\d\d-01", date)]:
					column = header.index(date)
					fips = row[countyColumn]

					if fips == '0':
						 # Unallocated cases make up a vanishingly small proportion of data.
						continue

					if len(fips) == 4:
						fips = '0' + fips

					if fips not in fips2covid:
						fips2covid[fips] = {}
					if f"covid-{varname}" not in fips2covid[fips]:
						fips2covid[fips][f"covid-{varname}"] = {}

					assert date not in fips2covid[fips][f"covid-{varname}"], (date, fips)
					fips2covid[fips][f"covid-{varname}"][date] = int(row[column])

	# Percent of the population that completed a primary vaccine series,
	# on the first day of each month.  Fetched by download_data.py.
	with open(pjoin('data', 'covid-vaccinations-monthly.csv'), 'r') as f:
		rows = list(csv.DictReader(f))

	for row in rows:
		date = row['date'][:10]  # "2021-03-01T00:00:00.000" -> "2021-03-01"
		fips = row['fips']
		if not re.match(r"^\d{4}-\d\d-01$", date):
			continue
		if fips not in fips2covid:
			continue
		if 'covid-vaccination' not in fips2covid[fips]:
			fips2covid[fips]['covid-vaccination'] = {}
		pct = row['series_complete_pop_pct']
		fips2covid[fips]["covid-vaccination"][date] = float(pct) if pct != '' else None

	return fips2covid

def get_elections():
	states = {}
	fips_to_county = {
		'08014': ('broomfield county', 'Colorado')
	}
	with open(pjoin('data', 'fips_to_county.txt'), 'r') as f:
		for line in f.readlines():
			if len(line.strip()) == 0:
				continue
			code, county, state = line.strip().split('\t')
			# American Samoa, Northern Mariana Islands, Puerto Rico
			if state in ['AS', 'MP', 'PR']:
				continue
			fips_to_county[code] = (county.lower(), state_abbreviation_to_name[state])

	with open(pjoin('data', 'US_County_Level_Presidential_Results_08-16.csv'), 'r') as f:
		reader = csv.reader(f, delimiter=',')
		header = next(reader)
		assert header == ['fips_code', 'county', 'total_2008', 'dem_2008', 'gop_2008', 'oth_2008', 'total_2012', 'dem_2012', 'gop_2012', 'oth_2012', 'total_2016', 'dem_2016', 'gop_2016', 'oth_2016']
		rows = [row for row in reader]
		for row in rows:
			county, state = fips_to_county[row[0]]

			if state not in states:
				states[state] = {}

			all2008 = int(row[2])
			dem2008 = int(row[3])
			gop2008 = int(row[4])

			all2012 = int(row[6])
			dem2012 = int(row[7])
			gop2012 = int(row[8])

			all2016 = int(row[10])
			dem2016 = int(row[11])
			gop2016 = int(row[12])

			states[state][county] = {
				"elections": {
					"2008": {
						"total": all2008,
						"dem": dem2008,
						"gop": gop2008,
					},
					"2012": {
						"total": all2012,
						"dem": dem2012,
						"gop": gop2012,
					},
					"2016": {
						"total": all2016,
						"dem": dem2016,
						"gop": gop2016,
					}
				}
			}

	# Missing Alaska
	assert "Alaska" not in states
	states["Alaska"] = {}

	return states

# 2024 results from https://github.com/tonmcg/US_County_Level_Election_Results_08-24
# (scraped from Fox News).  Alaska is reported by house district rather
# than borough, so it is left out.  Washington, DC is reported by ward
# (11001-11008), which we add together.
def get_election_2024():
	r = {}
	with open(pjoin('data', '2024_US_County_Level_Presidential_Results.csv'), 'r', encoding='utf-8') as f:
		for row in csv.DictReader(f):
			fips = row['county_fips']
			if fips.startswith('02'):
				continue
			if fips.startswith('11'):
				fips = '11001'
			e = r.setdefault(fips, {'total': 0, 'dem': 0, 'gop': 0})
			e['total'] += int(row['total_votes'])
			e['dem'] += int(row['votes_dem'])
			e['gop'] += int(row['votes_gop'])
	return r

# NOAA's 1991-2020 climate normals, by weather station (see
# generate_weather_data.py).  A county's value is the average over the
# stations inside it.  Where no station inside it has a value, we use the
# station nearest the county's center that does.  Temperatures are in
# degrees Fahrenheit, precipitation and snowfall in inches, and altitude
# (the average elevation of the stations) in meters.
def get_weather(kStates):
	kVarnames = ['prcp', 'snow', 'temp', 'altitude', 'temp-jan', 'temp-apr', 'temp-jul', 'temp-oct']

	with open(pjoin('data', 'noaa-weather', 'normals-1991-2020.csv'), 'r') as f:
		stations = []
		for row in csv.DictReader(f):
			row['altitude'] = row['elevation']
			stations.append({
				'location': (float(row['latitude']), float(row['longitude'])),
				**{k: float(row[k]) if row[k] != '' else None for k in kVarnames},
			})

	locator = Locator.get()
	fips2stations = {}
	for station in stations:
		fips = locator.county_at(*station['location'])
		if fips is not None:
			fips2stations.setdefault(fips, []).append(station)

	station_locations = np.array([s['location'] for s in stations])

	fips2weather = {}
	for sn in kStates:
		for cn in kStates[sn]:
			c = kStates[sn][cn]
			fips = c['fips']
			nearest = None
			noaa = {}
			for k in kVarnames:
				values = [s[k] for s in fips2stations.get(fips, []) if s[k] is not None]
				if len(values) > 0:
					noaa[k] = sum(values) / len(values)
					continue
				if nearest is None:
					center = np.array((c['latitude (deg)'], c['longitude (deg)']))
					nearest = np.argsort(((station_locations - center) ** 2).sum(1))
				noaa[k] = next(stations[i][k] for i in nearest if stations[i][k] is not None)
			fips2weather[fips] = {
				'noaa': {k: round(v * 10) / 10 for k, v in noaa.items()}
			}

	return fips2weather

daysBeforeMonth = [
	0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31
]
daysBeforeMonth = np.cumsum(daysBeforeMonth)

kAllFips = set()
with open('base.json', 'r') as f:
	base = json.load(f)
for state_name in base:
	for country_name in base[state_name]:
		kAllFips.add(base[state_name][country_name]['fips'])

def get_expenses():
	def dollar2float(x):
		return float(x.replace('$', '').replace(',', ''))
	with open(pjoin('generated', 'living-wage.json'), 'r') as f:
		J = json.load(f)
	r = {}
	for fips in J:
		j = J[fips]
		r[fips] = {
			"cost-of-living": {
				"living_wage": dollar2float(j['livingWage-1-adult']),
				"food_costs": dollar2float(j['expenses']['food-1-adult']),
				"medical_costs": dollar2float(j['expenses']['medical-1-adult']),
				"housing_costs": dollar2float(j['expenses']['housing-1-adult']),
				"tax_costs": dollar2float(j['expenses']['taxes-1-adult']),
			}
		}
	return r

kNaicsSectors = {
	"11": "Agriculture, forestry, fishing and hunting",
	"21": "Mining, quarrying, and oil and gas extraction",
	"22": "Utilities",
	"23": "Construction",
	"31": "Manufacturing",
	"42": "Wholesale trade",
	"44": "Retail trade",
	"48": "Transportation and warehousing",
	"51": "Information",
	"52": "Finance and insurance",
	"53": "Real estate and rental and leasing",
	"54": "Professional, scientific, and technical services",
	"55": "Management of companies and enterprises",
	"56": "Administrative and support and waste management and remediation services",
	"61": "Educational services",
	"62": "Health care and social assistance",
	"71": "Arts, entertainment, and recreation",
	"72": "Accommodation and food services",
	"81": "Other services (except public administration)",
	"99": "Industries not classified",
}

# County Business Patterns, 2023:
# https://www2.census.gov/programs-surveys/cbp/datasets/2023/cbp23co.zip
def get_industry():
	r = {}
	with open(pjoin('data', 'cbp23co.txt'), 'r') as f:
		for row in csv.DictReader(f):
			# Two-digit sector rows look like "44----".  The all-sector total
			# ("------") and finer industries are skipped.
			naics = row['naics']
			if not re.match(r"^\d\d----$", naics):
				continue
			fips = row['fipstate'] + row['fipscty']
			if fips not in r:
				r[fips] = {'industry': {}}
			r[fips]['industry'][kNaicsSectors[naics[:2]]] = {
				'payroll': int(row['ap']) * 1000,  # Annual payroll, in $1,000s
				'employees': int(row['emp']),
			}
	return r


# County Health Rankings & Roadmaps, 2025 release:
# https://www.countyhealthrankings.org/health-data/methodology-and-sources/data-documentation
# The file's second header row holds measure codes, e.g. "v002_rawvalue".
# Proportions are converted to percentages to match earlier releases.
# Measures published with a 95% confidence interval also get "<name> (Low)"
# and "<name> (High)".
kHealthMeasures = [
	# (name, column, multiplier)
	('% Fair or Poor Health', 'v002_rawvalue', 100),
	('Average Number of Physically Unhealthy Days', 'v036_rawvalue', 1),
	('Average Number of Mentally Unhealthy Days', 'v042_rawvalue', 1),
	('% Low birthweight', 'v037_rawvalue', 100),
	('% Smokers', 'v009_rawvalue', 100),
	('% Adults with Obesity', 'v011_rawvalue', 100),
	('Food Environment Index', 'v133_rawvalue', 1),
	('% Physically Inactive', 'v070_rawvalue', 100),
	('% Excessive Drinking', 'v049_rawvalue', 100),
	('# Alcohol-Impaired Driving Deaths', 'v134_numerator', 1),
	('Teen Birth Rate', 'v014_rawvalue', 1),
	('% Uninsured', 'v085_rawvalue', 100),
	('% With Annual Mammogram', 'v050_rawvalue', 100),
	('% Vaccinated', 'v155_rawvalue', 100),
	('% Children in Poverty', 'v024_rawvalue', 100),
	('80th Percentile Income', 'v044_numerator', 1),
	('20th Percentile Income', 'v044_denominator', 1),
	('% Children in Single-Parent Households', 'v082_rawvalue', 100),
	# No longer published (the 2021 release was the last to include it).
	('Violent Crime Rate', None, 1),
	('Average Daily PM2.5', 'v125_rawvalue', 1),
	('% Severe Housing Problems', 'v136_rawvalue', 100),
	('% Drive Alone to Work', 'v067_rawvalue', 100),
	('% Long Commute - Drives Alone', 'v137_rawvalue', 100),
	# Average 3rd-grade test scores, in grade levels (3 = at grade level).
	('3rd Grade Reading Score', 'v159_rawvalue', 1),
	('3rd Grade Math Score', 'v160_rawvalue', 1),
	('Median Household Income', 'v063_rawvalue', 1),
	('Life Expectancy', 'v147_rawvalue', 1),
	('% Homeowners', 'v153_rawvalue', 100),
	('% Severe Housing Cost Burden', 'v154_rawvalue', 100),
	('% With Broadband Access', 'v166_rawvalue', 100),
	('% Rural', 'v058_rawvalue', 100),
	# The denominator of voter turnout.  We don't use the turnout itself, since
	# some of its vote counts are incomplete (e.g. Jackson County, MO); see
	# 'elections' for votes.
	('# Voting-Age Citizens', 'v177_denominator', 1),
	# Membership associations per 10,000 people.
	('Social Association Rate', 'v140_rawvalue', 1),
	('% Feeling Lonely', 'v183_rawvalue', 100),
	# Deaths per 100,000 people.
	('Drug Overdose Death Rate', 'v138_rawvalue', 1),
]

def get_health():
	with open(pjoin('data', 'chr-analytic-data-2025.csv'), 'r', encoding='latin-1') as f:
		reader = csv.reader(f)
		next(reader)  # Human-readable names
		header = next(reader)
		rows = list(reader)
	rows = [dict(zip(header, row)) for row in rows]

	measures = []
	for name, column, multiplier in kHealthMeasures:
		measures.append((name, column, multiplier))
		# Other columns (e.g. "v044_numerator") are only part of the measure
		# that the interval is for.
		if column is None or not column.endswith('_rawvalue'):
			continue
		low, high = [column.replace('_rawvalue', suffix) for suffix in ('_cilow', '_cihigh')]
		if any(row.get(low, '') != '' for row in rows):
			measures.append((f'{name} (Low)', low, multiplier))
			measures.append((f'{name} (High)', high, multiplier))

	r = {}
	for row in rows:
		if row['countycode'] == '000':  # State and national totals
			continue
		h = {}
		for name, column, multiplier in measures:
			value = row[column] if column is not None else ''
			# round() drops floating-point noise like 56.00000000000001.
			h[name] = round(float(value) * multiplier, 10) if value != '' else None
		if row['fipscode'] == '15005':
			# Kalawao County, HI has about 80 people, but the file gives it
			# 435 voting-age citizens.
			h['# Voting-Age Citizens'] = None
		r[row['fipscode']] = {
			'health': h
		}
	return r

def get_zillow(fn, key):
	"""
	Reads one of Zillow's monthly county indexes
	(https://www.zillow.com/research/data/) into
	{ fips: { key: { "2025-12": dollars } } }, keeping December of every year
	and the most recent month.
	"""
	r = {}
	with open(pjoin('data', fn), 'r', encoding='utf-8') as f:
		reader = csv.DictReader(f)
		months = [c for c in reader.fieldnames if re.match(r"^\d{4}-\d\d-\d\d$", c)]
		months = [m for m in months if m[5:7] == '12' or m == months[-1]]
		for row in reader:
			values = { m[:7]: round(float(row[m])) for m in months if row[m] != '' }
			if values:
				r[row['StateCodeFIPS'].zfill(2) + row['MunicipalCodeFIPS'].zfill(3)] = { key: values }
	return r

kMigrationYears = '2023-2024'

def get_migration_flows():
	"""
	Reads the IRS's county-to-county migration data
	(https://www.irs.gov/statistics/soi-tax-stats-migration-data), which
	compares the addresses on people's tax returns in two consecutive years.
	Returns (totals, flows):
	  totals: { fips: { "in": flow, "out": flow, "stayed": flow } }
	  flows: { (from_fips, to_fips): flow }
	where a flow is { "households", "people", "income" } or None if the IRS
	doesn't publish it.
	The IRS doesn't publish flows of under 20 households.  It lumps a county's
	small flows into groups (same state, each region, abroad), and leaves a
	group out of the "in" and "out" totals too if it's still under 20.  So
	those totals can be too low, and None means that no group reached 20.
	"""
	totals = { fips: { 'in': None, 'out': None, 'stayed': None } for fips in all_fips() }
	flows = {}
	for direction, here, there in [('in', 'y2', 'y1'), ('out', 'y1', 'y2')]:
		fn = f'irs-county-{direction}flow-{kMigrationYears}.csv'
		with open(pjoin('data', fn), 'r', encoding='utf-8-sig', errors='replace') as f:
			for row in csv.DictReader(f):
				if row['n1'] == '-1':
					continue
				a = row[f'{here}_statefips'] + row[f'{here}_countyfips']
				b = row[f'{there}_statefips'] + row[f'{there}_countyfips']
				flow = {
					'households': int(row['n1']),  # Tax returns
					'people': int(row['n2']),  # Filers and dependents
					# Adjusted gross income, in $1,000s, on the second year's
					# return (so what people earned in the first year).
					'income': int(row['agi']) * 1000,
				}
				if b == '96000':  # Published moves from or to anywhere else, including abroad
					totals[a][direction] = flow
				elif b == a:
					totals[a]['stayed'] = flow
				elif b in totals:
					pair = (b, a) if direction == 'in' else (a, b)
					assert flows.setdefault(pair, flow) == flow, pair
	return totals, flows

def get_migration():
	totals, flows = get_migration_flows()
	origins = { fips: [] for fips in totals }
	destinations = { fips: [] for fips in totals }
	for (a, b), flow in flows.items():
		origins[b].append((-flow['people'], a))
		destinations[a].append((-flow['people'], b))
	return {
		fips: {
			'migration': {
				**totals[fips],
				'top-origins': [f for _, f in sorted(origins[fips])[:5]],
				'top-destinations': [f for _, f in sorted(destinations[fips])[:5]],
			}
		} for fips in totals
	}

def write_migration_csv():
	_, flows = get_migration_flows()
	with open('migration.csv', 'w', newline='') as f:
		writer = csv.writer(f, lineterminator='\n')
		writer.writerow(['from', 'to', 'households', 'people', 'income'])
		for (a, b), flow in sorted(flows.items()):
			writer.writerow([a, b, flow['households'], flow['people'], flow['income']])

def tidy_columns(df):
	"""
	Tidies the columns of counties.csv, which are otherwise in the order that
	they first appear in some county.
	"""
	# A null where other counties have a dictionary makes an extra, empty column.
	parents = { c.rsplit('/', i)[0] for c in df.columns for i in range(1, c.count('/') + 1) }
	columns = [c for c in df.columns if not (c in parents and df[c].isna().all())]
	# Put each of Zillow's series together, in date order.
	for key in ['home-value', 'rent']:
		series = [c for c in columns if c.startswith(key + '/')]
		i = columns.index(series[0])
		columns = [c for c in columns if c not in series]
		columns[i:i] = sorted(series)
	return df[columns]

def get_life_expectancy():
	with open(pjoin('data', 'Life Expectancy And Mortality Risk By County 1980-2014.csv'), 'r') as f:
		reader = csv.reader(f, delimiter='\t')
		header = next(reader)
		header = next(reader)
		rows = [row for row in reader]
	states = list(state_abbreviation_to_name.values())
	x = header.index('Life expectancy, 2014*')

	r = {}
	for row in rows[1:]:
		name = row[0]
		fips = row[1]
		if name in states or fips == '':
			continue
		if len(fips) < 5:
			fips = '0' + fips
		r[fips] = {
			'life-expectancy': float(re.findall(r"[\d\.]+", row[x])[0])
		}

	return r

if __name__ == '__main__':
	merger = CountyNameMerger()

	merger.merge_with_fips(get_geometry())

	merger.merge_with_fips(get_weather(merger.states))

	# A = []
	# states = {}
	# sf = shapefile.Reader(pjoin('data', 'SpatialJoin_CDs_to_Counties_Final.shp'))
	# for i, s in enumerate(sf):
	# 	if s.record.STATE_NAME not in states:
	# 		states[s.record.STATE_NAME] = {}
	# 	r = s.record
	# 	states[r.STATE_NAME][r.NAME] = {
	# 		"noaa": {
	# 			"males": r.MALES,
	# 			"females": r.FEMALES,
	# 			"families": r.FAMILIES,
	# 			"asian": r.ASIAN,
	# 			"black": r.BLACK,
	# 			"hispanic": r.HISPANIC,
	# 			"white": r.WHITE,
	# 			"mult_race": r.MULT_RACE,
	# 			"households": r.HOUSEHOLDS,
	# 			"median_age": r.MED_AGE,
	# 			"median_age_male": r.MED_AGE_M,
	# 			"median_age_female": r.MED_AGE_F,
	# 			"average_family_size": r.AVE_FAM_SZ,
	# 		}
	# 	}
	# 	A.append(r.AVE_FAM_SZ)

	merger.merge_with_fips(get_zips())
	merger.merge_with_fips(get_demographics())
	merger.merge_with_fips(get_cdc_deaths(), missing=kNewFips)
	# Connecticut's planning regions are only in the BLS's own files, which
	# have to be saved by hand (get_labor_force warns if any are missing).
	labor_force = get_labor_force()
	merger.merge_with_fips(labor_force, missing={'15005'} | {
		fips for fips in all_fips('Connecticut') if fips not in labor_force
	})
	merger.merge_with_fips(get_life_expectancy(), missing=kNewFips)

	merger.merge_with_fips(get_fatal_police_shootings(merger))

	# We do the same thing for police deaths.
	merger.merge(get_police_deaths(), allow_missing=True, stale=kDefunctNames)
	for state in merger.states:
		for county in merger.states[state]:
			if 'police_deaths' not in merger.states[state][county]:
				merger.states[state][county]['police_deaths'] = 0

	merger.merge(get_avg_income())
	merger.merge_with_fips(get_covid(), missing=kNewFips)

	# We're missing election data for Alaska and Kalawao County, HI
	merger.merge(get_elections(), missing=set(all_fips('Alaska')) | {'15005'} | kNewFips, stale=kDefunctNames)

	merger.merge_with_fips(get_education())
	merger.merge_with_fips(get_poverty(), missing={'15005'})

	# Terrible hack for 2020
	with open(pjoin('data', 'election2020.json'), 'r') as f:
		e2020 = json.load(f)
	merger.merge(e2020, missing=set(all_fips('Alaska')) | {'15005'} | kNewFips, stale=kDefunctNames)

	for sn in merger.states:
		if sn == 'Alaska':
			continue
		for cn in merger.states[sn]:
			if sn == 'Hawaii' and cn == 'kalawao county':
				continue
			c = merger.states[sn][cn]
			if '2020e' not in c:
				continue
			e20 = c['2020e']
			del c['2020e']
			c['elections']['2020'] = e20

	e2024 = get_election_2024()
	for sn in merger.states:
		for cn in merger.states[sn]:
			c = merger.states[sn][cn]
			if c['fips'] in e2024:
				c.setdefault('elections', {})['2024'] = e2024[c['fips']]
			else:
				# Alaska isn't reported by borough; Kalawao County, HI has no polling place.
				assert sn == 'Alaska' or c['fips'] == '15005', f'no 2024 election results for {cn}, {sn}'

	merger.merge_with_fips(get_expenses(), missing=kNewFips)
	# Very small counties with no published business data.
	merger.merge_with_fips(get_industry(), missing={
		'31007', '31005', '48443', '48263', '48269', '48033', '16033', '30037', '15005'
	})

	merger.merge_with_fips(get_health())
	merger.merge_with_fips(get_rural_urban_code())
	merger.merge_with_fips(get_neighbors())

	# Zillow doesn't cover every county, and still uses Connecticut's old ones.
	for fn, key in [('zillow-home-values.csv', 'home-value'), ('zillow-rents.csv', 'rent')]:
		values = get_zillow(fn, key)
		merger.merge_with_fips(values, missing=set(all_fips()) - set(values))

	merger.merge_with_fips(get_migration())
	write_migration_csv()

	# Convert from { "Alabama": { "clay county": { "fips": "01027" } } } to [ { "fips": "01027", name": "clay county", "state": "AL" } ]
	counties = []
	for stateName in merger.states:
		state = merger.states[stateName]
		for countyName in state:
			county = state[countyName]
			fips = county['fips']
			assert 'name' not in county
			county['name'] = countyName
			assert 'state' not in county
			county['state'] = state_name_to_abbreviation[stateName]
			counties.append(county)

	# Create new dictionary for each county so that important keys (name, fips, etc.) are at the front.
	for i, county in enumerate(counties):
		c = {}
		for k in ['name', 'fips', 'state']:
			c[k] = county[k]
		for k in county:
			c[k] = county[k]
		counties[i] = c

	with open('counties.json', 'w+') as f:
		json.dump(counties, f, indent=1)

	with open('counties.json', 'r') as f:
		counties = json.load(f)

	df = pd.json_normalize([flatten_json(county) for county in counties])
	tidy_columns(df).to_csv('counties.csv', index=False)
