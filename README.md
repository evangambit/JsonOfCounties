# County-level Data

This is a repository of various data, broken down by US county.

While most of this repository is dedicated to providing the data and code that I used to produce the final dataset, the dataset itself is simply "counties.json" (also available as "counties.csv").  "migration.csv" has the number of people who moved between pairs of counties, where the IRS publishes it (see source 20).

The same data is also available as a SQLite database, which adds descriptions of every measure and more detail (see [Database and command line](#database-and-command-line)).

An example entry:

```JavaScript
[
  // ...
  {
    "name": "waukesha county",
    "fips": "55133",
    "state": "WI",
    "land_area (km^2)": 1423.787374,
    "area (km^2)": 1503.587314,
    "longitude (deg)": -88.30414114748967,
    "latitude (deg)": 43.01843887392968,
    "noaa": {
      "prcp": 36.4,
      "snow": 38.2,
      "temp": 46.8,
      "altitude": 259.1,
      "temp-jan": 19.7,
      "temp-apr": 45.2,
      "temp-jul": 71.3,
      "temp-oct": 50.0
    },
    "zip-codes": [
      "53186",
      "53018",
      // ...
      "53187"
    ],
    "race": {
      "non_hispanic_white_alone_male": 0.4148462405023849,
      "non_hispanic_white_alone_female": 0.4301670621509552,
      "black_alone_male": 0.011351597516838043,
      "black_alone_female": 0.01102562258814506,
      "asian_alone_male": 0.02102538290069749,
      "asian_alone_female": 0.02283502312983869,
      "hispanic_male": 0.03163394933007358,
      "hispanic_female": 0.030936458857649625
    },
    "age": {
      "0-4": 0.04676302102058915,
      "5-9": 0.056091656479950146,
      // ...
      "85+": 0.026890534742695524
    },
    "male": 205208,
    "female": 212002,
    "population": {
      "2010": 390028,
      "2011": 390837,
      // ...
      "2025": 417210
    },
    "deaths": {
      "suicides": 42.285714285714285,
      "firearm suicides": 20.142857142857142,
      "homicides": 3.9523809523809526,
      "vehicle": 31.904761904761905
    },
    "bls": {
      "2000": { "labor_force": 210606.0, "employed": 204958.0, "unemployed": 5648.0 },
      "2001": { "labor_force": 211507.0, "employed": 203911.0, "unemployed": 7596.0 },
      // ...
      "2025": { "labor_force": 222788.0, "employed": 216353.0, "unemployed": 6435.0 }
    },
    "life-expectancy": 81.55,
    "fatal_police_shootings": {
      "total-2015": 0,
      "unarmed-2015": 0,
      // ...
      "firearmed-2024": 1
    },
    "police_deaths": 0,
    "avg_income": 100259,
    "covid-deaths": {
      "2020-02-01": 0,
      "2020-03-01": 0,
      // ...
      "2023-07-01": 1276
    },
    "covid-confirmed": {
      "2020-02-01": 0,
      "2020-03-01": 0,
      // ...
      "2023-07-01": 141565
    },
    "covid-vaccination": {
      "2021-01-01": 0.0,
      "2021-02-01": 2.2,
      // ...
      "2023-03-01": 72.6
    },
    "elections": {
      "2008": { "total": 232897, "dem": 85339, "gop": 145152 },
      "2012": { "total": 241084, "dem": 77617, "gop": 161567 },
      // ...
      "2024": { "total": 274845, "dem": 108478, "gop": 162768 }
    },
    "edu": {
      "less-than-high-school": 2.859529998,
      "high-school": 20.55772991,
      "some-college": 28.64597779,
      "bachelors+": 47.9367623
    },
    "poverty-rate": 5.5,
    "cost-of-living": {
      "living_wage": 14.32,
      "food_costs": 3246.0,
      "medical_costs": 2754.0,
      "housing_costs": 7536.0,
      "tax_costs": 6319.0
    },
    "industry": {
      "Agriculture, forestry, fishing and hunting": { "payroll": 1105000, "employees": 37 },
      "Mining, quarrying, and oil and gas extraction": { "payroll": 11901000, "employees": 132 },
      // ...
      "Industries not classified": { "payroll": 471000, "employees": 4 }
    },
    "health": {
      "% Fair or Poor Health": 12.2,
      "% Fair or Poor Health (Low)": 11.0,
      "% Fair or Poor Health (High)": 13.6,
      // ...
      "Drug Overdose Death Rate (High)": 25.613295258
    },
    "rural-urban-code": 1,
    "neighbors": [
      "55027",
      "55055",
      // ...
      "55131"
    ],
    "home-value": {
      "2000-12": 187365,
      "2001-12": 198130,
      // ...
      "2026-11": 496030
    },
    "rent": {
      "2016-12": 1185,
      "2017-12": 1201,
      // ...
      "2026-11": 1821
    },
    "migration": {
      "in": {"households": 10870, "people": 17608, "income": 1037507000},
      "out": {"households": 10747, "people": 16443, "income": 988838000},
      "stayed": {"households": 179932, "people": 369259, "income": 24941323000},
      "top-origins": ["55079", "55131", "55101", "55025", "55055"],
      "top-destinations": ["55079", "55131", "55055", "55025", "55101"]
    }
  },
  // ...
]
```

## Database and command line

"counties.db" has everything in counties.json, a description of each measure, population by age, sex and race for every year since 2010, and home building, natural disaster risk, terrain, and more about people, ancestry and commuting (sources 21 to 25).  `counties.py` looks things up in it, and only needs Python 3.8 or later:

```Bash
# What data is there?  Without a word, this lists everything.
$ python counties.py search income

# What does a measure mean, where is it from, and what should I watch out for?
$ python counties.py info home-value

# The latest data for one county.
$ python counties.py show "Dane, WI" --topic housing

# A table with one row per county, as CSV or JSON.
$ python counties.py export rent poverty-rate --state WI
$ python counties.py export population --all-dates -o population.csv

# Anything else.
$ python counties.py sql "SELECT county, state, value FROM county_data WHERE metric = 'home-value' AND date = '2025-12' ORDER BY value DESC LIMIT 10"

# When was my copy of the database built?  Is there a newer one?
$ python counties.py info
$ python counties.py update
```

The database is too big for the repository (about 150 MB), so `counties.py` downloads it from the [latest release](https://github.com/evangambit/JsonOfCounties/releases/latest) the first time you use it.  After that it keeps using the same copy until you run `update`.  You can also build it (see [below](#how-to-regenerate)), or open it with anything that reads SQLite.  Its tables are:

- `county_data`: the easiest place to start.  One row per county, measure and date, with the value and its 95% confidence interval if it has one.  `year` is the last year that the value covers.
- `metrics` and `sources`: what each measure means, its unit, dates, coverage and source.  These come from "metrics.json".
- `counties`: name, state, location and area.
- `neighbors`, `zip_codes` and `migration_flows` (the same as migration.csv).
- `population_detail`: population by age, sex and race.
- `metric_values`: the compact table behind `county_data`.
- `about`: when the database was built.  `PRAGMA user_version` is the version of its format, which goes up when a change to the tables would break `counties.py`.

A null value means that the source lists the county but gives no number, usually because the county is too small.  If a source doesn't cover a county at all, there's no row.

## Sources

Counties are those of the Census Bureau's 2025 county list (3,144 counties and county equivalents).  In 2022 Connecticut replaced its eight counties with nine planning regions, which the Census Bureau and other federal agencies now treat as county equivalents, so Connecticut appears here as its planning regions.  Sources that predate the change (CDC deaths, life expectancy, 2008-2020 elections, COVID counts, cost of living), and Zillow's home values and rents, have no data for Connecticut.  Likewise for Chugach and Copper River Census Areas, Alaska, which replaced Valdez-Cordova Census Area in 2019.

Files marked "downloaded" are too large for the repository; `download_data.py` fetches them.

1. County geometry (location, area, etc.) comes from the Census Bureau's [2025 TIGER/Line county shapefile](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html) (downloaded).  Areas are in square kilometers; the center is the centroid of the county's convex hull.

2. Population and demographics come from the Census Bureau's county population estimates by age, sex, race and Hispanic origin for [2010-2019](https://www.census.gov/data/tables/time-series/demo/popest/2010s-counties-detail.html) and [2020-2025](https://www.census.gov/data/tables/time-series/demo/popest/2020s-counties-detail.html) (downloaded).  `population` has July 1 estimates for each year; race, sex and age are as of July 1, 2025.  Counties created after 2019 only have populations from 2020 on.

3. Deaths, suicides, and homicides come from the [CDC's website](https://wonder.cdc.gov/mcd.html), where you can request the totals for each county.  We manually requested totals for all deaths, suicides, firearm suicides, and homicides.  This is the source of the vast majority of missing data (marked as null in the JSON), since the CDC suppresses data from counties when there are fewer than 10 cases.  To help mitigate this, THESE METRICS ARE AVERAGED FROM 1999 TO 2019.  (County-level data can only be requested through the CDC's web form, so it hasn't been updated.)

4. Labor force statistics (`bls`) come from the BLS's [Local Area Unemployment Statistics](https://www.bls.gov/lau/), for 2000 through the latest year.  Through 2023 they come from the [USDA's copy](https://www.ers.usda.gov/data-products/county-level-data-sets) of the BLS data (downloaded).  From 2022 on they come from the BLS's own [county files](https://www.bls.gov/lau/tables.htm), which bls.gov doesn't let scripts download: save "Labor force data by county, YYYY annual averages" (XLSX) by hand as `data/bls/laucntyYY.xlsx`.  The USDA's copy still uses Connecticut's old counties, so Connecticut only has data for years whose BLS file is present.  The BLS's 2025 annual averages exclude October 2025, when data wasn't collected because of the federal government shutdown.

5. Police shootings come from the [Washington Post's database](https://github.com/washingtonpost/data-police-shootings) of fatal police shootings, 2015-2024 (downloaded); the Post stopped adding shootings after 2024.  Each shooting is placed in the county containing its coordinates, or, where it has none, the county or city the Post lists (cities are located with the Census Bureau's [Gazetteer files](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html)).  About 0.5% of shootings can't be placed and are left out.  "unarmed" counts shootings where the person was unarmed; "firearmed" counts those where they had a gun.  (Before December 2026 this covered 2017-2020, and shootings in cities spanning several counties were split fractionally between them.)

6. Average income (per capita personal income, 2025) comes from the BEA [here](https://apps.bea.gov/regional/downloadzip.cfm).  Median household income is in `health` (source 15), with its confidence interval.  The BEA combines some Virginia independent cities with their surrounding county; those share a value.

7. Covid cases and deaths come from [USAFacts](https://usafacts.org/visualizations/coronavirus-covid-19-spread-map/), who say their data comes from the CDC, on the first of each month through July 2023, when they stopped updating.  Vaccination rates [come from the CDC directly](https://data.cdc.gov/Vaccinations/COVID-19-Vaccinations-in-the-United-States-County/8xkx-amqh) and give the percent of the population that has completed a primary vaccine series on the first of each month, from 2021 until the CDC stopped in May 2023 (downloaded; only those rows are fetched from the CDC's API).  (Before December 2026 this field mistakenly held the CDC's "completeness_pct" column, the share of vaccination records that reported a county, instead.)

8. Presidential election results come from [Tony McGovern's repository](https://github.com/tonmcg/US_County_Level_Election_Results_08-24), which aggregates from a variety of sources, with credit to Tony McGovern, Bill Morris, The Guardian, townhall.com, Fox News, and others.  2024 results are downloaded; Washington, DC's wards are added together.  Alaskan boroughs and census areas are missing (Alaska reports by house district), as is Kalawao County, Hawaii.

9. The mapping from counties to zip codes is from data.world [here](https://data.world/niccolley/us-zipcode-to-county-state), specifically Nic Colley, and is in the Public Domain.  It dates from 2018, so zip codes in Connecticut and the former Valdez-Cordova Census Area are re-assigned by their town, or else by the center of their zip code area from the Census Bureau's Gazetteer files.

10. Driving mobility data comes from Apple [here](https://www.apple.com/covid19/mobility), which they released to help analyze covid-19.  (This is no longer included in counties.json.)

11. Weather data comes from NOAA's [1991-2020 U.S. Climate Normals](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals) (see `generate_weather_data.py`).  A county's value is the average over the weather stations inside it; where no station inside it has a value, we use the station nearest the county's center.  Temperature is given in Fahrenheit and length is given in inches.  It's not clear why some regions have more snowfall than precipitation.  This would seem to suggest that either snowfall doesn't count as "precipitation" in these measurements, or they're doing something like switching between melted and unmelted measurements.  Altitude is the average elevation of the weather stations, in meters.  This is clearly not the same as the average altitude of the county (which I don't think is available – the USGS doesn't provide it at least) but should hopefully serve as a crude proxy.

12. [Educational attainment (2019-2023) and poverty rates (2023)](https://www.ers.usda.gov/data-products/county-level-data-sets) are from the Census Bureau but prepared by the USDA (downloaded).

13. Cost of living is provided by Amy Glasmeier at https://livingwage.mit.edu/ for households with 1 adult and 0 children.  She gets her data from the Bureau of Labor Statistics.  (Collected in 2021; not updated.)

14. County industry data is the Census Bureau's 2023 [County Business Patterns](https://www.census.gov/programs-surveys/cbp.html) (downloaded), broken down by two-digit NAICS sector.  Payroll is annual, in dollars.

15. County health data is from the 2025 [County Health Rankings](https://www.countyhealthrankings.org) ([credits](https://www.countyhealthrankings.org/credits)) (downloaded).  "Violent Crime Rate" is no longer published, so it is null.  "3rd Grade Reading Score" and "3rd Grade Math Score" are average public school test scores in grade levels (3 means at grade level), which CHR takes from the [Stanford Education Data Archive](https://edopportunity.org/); they are missing where states or counties have too few results, including all of Texas for reading and Connecticut's planning regions for both.  Measures that CHR publishes with a 95% confidence interval also have its ends, as "(Low)" and "(High)", e.g. "% Smokers (Low)"; the others have no published interval.  "Median Household Income" is in dollars.  "# Voting-Age Citizens" is an estimate, and can be divided into the `elections` 2020 total to estimate turnout (in very small counties the result can be over 100%). "Social Association Rate" is membership associations per 10,000 people, and "Drug Overdose Death Rate" is deaths per 100,000 people.  "Life Expectancy" is more recent than the top-level `life-expectancy` (source 16), but "Life Expectancy" and "# Voting-Age Citizens" are missing for Connecticut's planning regions, and "# Voting-Age Citizens" is also missing for Alaska.  Other values are null where CHR has too little data: "% Feeling Lonely" for 727 counties (including every county in AR, CO, HI, IL, LA, ND, NY, OR, PA, SD and VA), "Drug Overdose Death Rate" for 1,134, and "Life Expectancy" for 84 (including Connecticut's).  CHR's [documentation](https://www.countyhealthrankings.org/health-data/methodology-and-sources/data-documentation) gives the years each measure covers.

16. Life expectancy (2014) from the [Institute for Health Metrics and Evaluation](http://ghdx.healthdata.org/us-data) which I've copied to [this google sheet](https://docs.google.com/spreadsheets/d/14Z6waBMXiKBTRjYkCHo_HsIaXpwjVgfU/edit?usp=sharing&ouid=112327010154857432489&rtpof=true&sd=true)

17. `rural-urban-code` is the USDA's 2023 [Rural-Urban Continuum Code](https://www.ers.usda.gov/data-products/rural-urban-continuum-codes) (downloaded): 1-3 are counties in metro areas (of at least 1 million people, 250,000 to 1 million, and fewer than 250,000), and 4-9 are other counties, by the size of their urban population (4-5: at least 20,000; 6-7: 5,000 to 20,000; 8-9: fewer than 5,000).  Of the nonmetro codes, even ones are adjacent to a metro area and odd ones aren't.

18. `neighbors` lists the FIPS codes of the counties that share a border with each county, including along rivers.  Counties that only face each other across open water (the ocean, the Great Lakes, and large bays, sounds and estuaries) aren't neighbors unless a bridge or tunnel connects them, such as the Verrazzano-Narrows Bridge, the Mackinac Bridge or the Chesapeake Bay Bridge-Tunnel.  Island counties without one are linked by hand: Kauai, Honolulu, Maui and Hawaii counties in a chain, Nantucket to Dukes County (Martha's Vineyard) to Barnstable County, San Juan to Skagit County, WA, and Aleutians East to Aleutians West.  Both lists are in `create_json.py` (`kBridges` and `kIslandNeighbors`).  Counties that only touch at a corner aren't neighbors.  Borders come from the shapefile in source 1 and the Census Bureau's [cartographic boundary file](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html), which is clipped to the shoreline (downloaded).  In counties.csv, lists like this one and `zip-codes` are written the way Python prints them, e.g. `['55027', '55055']`.

19. `home-value` and `rent` come from [Zillow](https://www.zillow.com/research/data/) (downloaded).  Data Provided by Zillow Group.  These two fields are Zillow's data, not public domain, and are subject to Zillow's terms of use; check those before using them commercially.  `home-value` is the Zillow Home Value Index, the typical value of a home (houses and condos, 35th to 65th percentile, smoothed and seasonally adjusted).  `rent` is the Zillow Observed Rent Index, the typical monthly asking rent (smoothed).  Both are in dollars, not adjusted for inflation, for December of each year plus the latest month.  Home values start in 2000 and cover 3,099 counties, though only about a third of them that far back.  Rents start in 2015 and cover 1,303, mostly larger, counties; only 416 of them go back to 2015, and 256 have just the latest month.  A few counties are missing a year in the middle, and some small counties have jumps that probably aren't real.  Counties without data don't have the key.  Zillow updates its files every month and revises past values.

20. `migration` comes from the IRS's [migration data](https://www.irs.gov/statistics/soi-tax-stats-migration-data) for 2023-2024 (downloaded), which compares the addresses on tax returns filed in 2023 and 2024.  `in` and `out` are the IRS's published totals of moves from and to everywhere else, including abroad, and `stayed` is those who didn't leave the county.  "households" is the number of tax returns, "people" is the filers and their dependents, and "income" is their total adjusted gross income in dollars, from the return filed in 2024 (so it is what they earned in 2023, for `out` as well as `in`).  `top-origins` and `top-destinations` are the FIPS codes of up to five counties that the most people came from and went to.  People who don't file taxes in both years aren't counted, so these are lower than the true number of moves.  
    The IRS doesn't publish flows of fewer than 20 households, which matters most for small counties:

    - It lumps a county's small flows into groups (same state, each region of the country, abroad), and a group that is still under 20 households is left out of `in` and `out` too.  So `in` and `out` are too low for many small counties, and null means that no group reached 20, not that nobody moved.  Be careful with `in` minus `out` for small counties.
    - "migration.csv" has every published flow between two counties.  These cover about 72% of the people in the totals, and only about half in the typical county.  A pair that isn't in the file is unpublished, not zero.  Moves abroad aren't in the file.
    - `top-origins` and `top-destinations` only include published flows, so they are empty for 371 and 324 counties.

These are only in the database, not in counties.json:

21. Building permits for new homes, 2000 to 2025, come from the Census Bureau's [Building Permits Survey](https://www.census.gov/construction/bps/) (downloaded).  They include the Census Bureau's estimates for permit offices that didn't report.  Counties without a permit office aren't listed, which doesn't mean that nothing was built.  Under 2% of permits in 2000, and under 1% each year since, are for places that aren't in any county's total, or for Alaska and Connecticut counties that have since been split up, and are left out.  New Mexico loses far more: about a third of its homes since 2022, and 6% to 20% in earlier years, are in permits that the Census Bureau doesn't assign to a county, so its counties' numbers are too low.  Some counties start later than 2000; Connecticut starts in 2023.

22. Housing units come from the Census Bureau's estimates for [2010-2019](https://www2.census.gov/programs-surveys/popest/datasets/2010-2020/housing/) and [2020-2025](https://www2.census.gov/programs-surveys/popest/tables/2020-2025/housing/totals/) (downloaded).  The two sets are based on different censuses, so don't compare years across them.

23. Natural disaster risk comes from version 1.20 (December 2025) of FEMA's [National Risk Index](https://www.fema.gov/flood-maps/products-tools/national-risk-index) (downloaded).  For each of 18 hazards it has a risk score, the average loss expected in a year, and how often the hazard happens; there are also totals, and scores for social vulnerability and community resilience.  FEMA's [documentation](https://www.fema.gov/sites/default/files/documents/fema_national-risk-index_technical-documentation.pdf) explains how they're calculated, and says that they're for broad comparisons, not exact measures of risk.

24. Birthplace, language, ancestry, marriage, households, disability, veterans and commuting come from the Census Bureau's [American Community Survey](https://www.census.gov/programs-surveys/acs/) for 2020-2024 (downloaded).  These are averages over the five years, from a survey, so they come with 95% confidence intervals.  We work those out from the survey's published margins of error with approximate formulas, mostly the Census Bureau's own.  In the four states we checked, 98% of the ranges were within 25% of the width of the published ones, but a few are off by more than double.  Where a county's value is 0, the top of the range is usually less than half of what it should be.

25. Terrain ruggedness comes from the USDA's 2020 [Area and Road Ruggedness Scales](https://www.ers.usda.gov/data-products/area-and-road-ruggedness-scales) (downloaded).  The USDA divides the country into a grid of squares about 200 meters across, scores each by how much its elevation differs from its neighbors', and publishes the averages by census tract.  We combine the tracts into counties, weighted by the number of squares in each, as its authors [suggest](https://doi.org/10.1017/age.2025.12).  The USDA's categories, such as "highly rugged", are meant for tracts, so we leave them out.  The USDA leaves out the ocean and most of the Great Lakes, but counts many other lakes and some bays as flat ground.  For the two terrain measures, in 37 counties with at least 20% more squares than fit in their land area, we assume that the extra squares are flat water and leave them out.  This nearly doubles Davis County, UT, next to the Great Salt Lake.  We checked 19 of them using elevation data and the Census Bureau's water shapes: average ruggedness was typically about 6% from its true land-only value, down from 17%, but New York County is about 20% too high.  In the counties we don't adjust, water can lower the value by up to about 10%.  Don't compare these with the USDA's 2010 edition, which counted the ocean and the Great Lakes too.  The grid follows latitude and longitude, so its squares get narrower toward the north, and the same terrain scores lower there: very roughly 10% to 15% lower in southern Alaska than in Colorado, and 5% to 10% lower at the Canadian border than in southern Texas.

Note that this "counties.json" does NOT contain a superset of each data source.  For instance the racial/age demographic breakdown provided by "cc-est2025-alldata.csv" is extremely specific (giving race/sex break downs for every age bucket for every year!) but we don't include all of that in counties.json.

Fortunately, it shouldn't be too hard for somebody with some Python experience to modify "create_json.py" to add whatever additional data they might need.

## How to (Re)Generate

```Bash
# Downloads the inputs that aren't in the repo (about 515 MB).  Needed once.
# It also lists the BLS files you need to save by hand (see source 4).
$ python download_data.py

# Builds counties.json, counties.csv and migration.csv.  Takes about a minute.
$ python create_json.py

# Builds counties.db from those files and metrics.json.  Takes about a minute.
# With --gzip it also writes counties.db.gz, to attach to a release.
$ python build_database.py
```

If you add a field to `create_json.py`, describe it in "metrics.json" too; `build_database.py` stops if a field is missing there.  To add one to the database only, read it in `database_sources.py` and describe it in "metrics.json" without a `json` path.

`build_database.py` needs the Python package `openpyxl`.  `create_json.py` needs the Python packages `numpy`, `pandas`, `openpyxl`, `matplotlib`, `pyshp` and `shapely` (2.0 or later).

These are only needed to refresh their sources; their output is in the repo:

```Bash
# Generates data/noaa-weather/normals-1991-2020.csv.  Downloads about 84 MB.
$ python generate_weather_data.py

# Generates living-wage.json. Takes 1.7 hours from scratch using 0.5 qps.
$ python generate_living_wage_data.py
```

## APA Citations

Apple. (2020, July 24). COVID‑19 - Mobility Trends Reports. COVID‑19 - Mobility Trends Reports. https://www.apple.com/covid19/mobility

Bureau of Economic Analysis. (2026). CAINC1: County personal income summary. BEA : Regional Economic Accounts. https://apps.bea.gov/regional/downloadzip.cfm

Bureau of Labor Statistics. (2026). Local Area Unemployment Statistics: Labor force data by county, annual averages. https://www.bls.gov/lau/tables.htm

Centers for Disease Control and Prevention. (2023). COVID-19 Vaccinations in the United States, County. https://data.cdc.gov/Vaccinations/COVID-19-Vaccinations-in-the-United-States-County/8xkx-amqh

Centers for Disease Control and Prevention. (2016). Compressed Mortality, 1999-2016 Request. Centers for Disease Control and Prevention (CDC). https://wonder.cdc.gov/mcd.html

Colley, N. (2020). US Zipcode to County State to FIPS Look Up. Data.World. https://data.world/niccolley/us-zipcode-to-county-state

County Health Rankings & Roadmaps. (2025).  University of Wisconsin Population Health Institute  https://www.countyhealthrankings.org/about-us

Glasmeier, Amy K. Living Wage Calculator. 2020. Massachusetts Institute of Technology. livingwage.mit.edu. Please describe any changes or transformations that were made to the data.

Federal Emergency Management Agency. (2025). FEMA National Risk Index Data v 1.20.0 [Dataset]. Department of Homeland Security. https://www.fema.gov/flood-maps/products-tools/national-risk-index

Institute for Health Metrics and Evaluation.  (2014).  United States Life Expectancy and Age-specific Mortality Risk by County. http://ghdx.healthdata.org/us-data

McGovern, Anthony and Morris, Bill (2024). US County Level Presidential Results, 2008-2024. Retrieved from: https://github.com/tonmcg/US_County_Level_Election_Results_08-24

Internal Revenue Service, Statistics of Income. (2026). U.S. Population Migration Data, 2023-2024. https://www.irs.gov/statistics/soi-tax-stats-migration-data

NOAA National Centers for Environmental Information. (2021). U.S. Climate Normals, 1991-2020. https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals

US Census Bureau. (2025). TIGER/Line Shapefiles, 2025, Counties. https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html

US Census Bureau. (2025). Gazetteer Files, 2025. https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html

US Census Bureau. (2020). County Population by Characteristics: 2010-2019. The United States Census Bureau. https://www.census.gov/data/tables/time-series/demo/popest/2010s-counties-detail.html

US Census Bureau. (2026). County Population by Characteristics: 2020-2025. The United States Census Bureau. https://www.census.gov/data/tables/time-series/demo/popest/2020s-counties-detail.html

US Census Bureau. (2025). County Business Patterns: 2023. The United States Census Bureau. https://www.census.gov/programs-surveys/cbp.html

U.S. Department of Agriculture, Economic Research Service. (2025). County-level Data Sets: education, poverty, and unemployment. https://www.ers.usda.gov/data-products/county-level-data-sets

U.S. Department of Agriculture, Economic Research Service. (2024). Rural-Urban Continuum Codes, 2023. https://www.ers.usda.gov/data-products/rural-urban-continuum-codes

USAFacts. (2023, July 31). US Coronavirus Cases and Deaths. USAFacts.Org. https://usafacts.org/visualizations/coronavirus-covid-19-spread-map/

Washington Post. (2025). Fatal Force Database 2015-2024. GitHub. https://github.com/washingtonpost/data-police-shootings

Zillow Group. (2026). Zillow Home Value Index (ZHVI) and Zillow Observed Rent Index (ZORI), by county. https://www.zillow.com/research/data/
