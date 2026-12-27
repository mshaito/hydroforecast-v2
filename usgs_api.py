# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# STUDY L1: MODULE PURPOSE: adapt the USGS Water Data API v1 GeoJSON responses to the local app.
# This is a data-access module: it does not fit a forecast or draw charts.
"""Modern USGS Water Data API v1 adapter (daily data, metadata, chart-ready station IDs)."""
# STUDY L2: A future import postpones annotation evaluation. It must stay near the start of the
# module.
from __future__ import annotations
# STUDY L3: math supplies radians and trigonometric functions for geographic distances.
import math
# STUDY L4: os reads environment variables, including an optional API key.
import os
# STUDY L5: URL utilities join relative pagination links, split their components and inspect query
# parameters.
from urllib.parse import urljoin, urlsplit, parse_qs
# STUDY L6: NumPy (np) provides numeric constants, including NaN for missing or invalid values.
import numpy as np
# STUDY L7: pandas (pd) creates timestamped tables and one-dimensional observation series.
import pandas as pd
# STUDY L8: requests performs HTTP GET calls; an HTTP response has a status code, headers and a
# body.
import requests
# STUDY L9: HTTPAdapter attaches a retry policy to a requests session.
from requests.adapters import HTTPAdapter
# STUDY L10: Retry defines which connection, read and HTTP failures can be retried.
from urllib3.util.retry import Retry

# STUDY L12: ROOT is the common base of the collection endpoints; strings are stored once and
# reused.
ROOT = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
# STUDY L13: Keep the official documentation URL with the data provenance.
SOURCE_URL = "https://api.waterdata.usgs.gov/docs/ogcapi/"
# STUDY L14: USGS parameter 00060 is discharge; statistic 00003 is mean. Restrict the query to daily
# mean discharge, not instantaneous stage.
DAILY_FILTER = {"parameter_code": "00060", "statistic_id": "00003"}
# STUDY L15: The ** operator copies dictionary entries and adds the catalog's Daily
# computation-period filter.
CATALOG_FILTER = {**DAILY_FILTER, "computation_period_identifier": "Daily"}


# STUDY L18: Normalize a station identifier without converting it to an integer (leading zeros
# matter).
def station_identifier(site):
    # STUDY L19: Convert the input to text, strip whitespace and remove an existing USGS- prefix.
    site = str(site).strip().removeprefix("USGS-")
    # STUDY L20: Reject letters, punctuation and IDs outside the expected length range. raise
    # interrupts the function with an explanatory exception.
    if not site.isdigit() or not 8 <= len(site) <= 15:
        raise ValueError("Enter a valid numeric USGS station ID, preserving leading zeros.")
    # STUDY L22: The modern API expects identifiers in the USGS-<number> format.
    return "USGS-"+site


# STUDY L25: Construct a reusable HTTP session with bounded retries for read-only requests.
def _session():
    # STUDY L26: A session pools network connections rather than starting a new client for every
    # page.
    session = requests.Session()
    # STUDY L27: Retry transient failures up to the configured limits; backoff introduces a delay.
    # Retrying does not make unavailable data appear.
    policy = Retry(total=2, connect=2, read=2, status=2, backoff_factor=1,
                   status_forcelist=(429,500,502,503,504),
                   allowed_methods=frozenset({"GET"}), respect_retry_after_header=False)
    # STUDY L30: Apply the retry policy to HTTPS requests made through this session.
    session.mount("https://", HTTPAdapter(max_retries=policy))
    # STUDY L31: Return the configured object to the calling function.
    return session


# STUDY L34: Retrieve a complete collection result, potentially spread over many pages. page_limit
# is a safety limit, not a requested observation count.
def features(collection, params, api_key=None, page_limit=150):
    """Read all pages; do not silently truncate when a continuation is returned."""
    # STUDY L36: Use an explicitly supplied API key or the environment variable USGS_API_KEY;
    # otherwise use an empty string for anonymous access.
    key = (api_key or os.getenv("USGS_API_KEY", "")).strip()
    # STUDY L37: An f-string substitutes the collection name into the items endpoint.
    url = f"{ROOT}/{collection}/items"
    # STUDY L38: Copy the caller's filters rather than mutating them. Ask for JSON and up to 1,000
    # items per page.
    params = {**params, "f":"json", "limit":1000}
    # STUDY L39: rows collects returned feature records; seen stores pagination URLs to detect
    # loops.
    rows, seen = [], set()
    # STUDY L40: The with block closes the HTTP session when execution leaves the block, including
    # on an exception.
    with _session() as session:
        # STUDY L41: Attempt at most page_limit pages. The underscore is a conventional unused loop
        # counter.
        for _ in range(page_limit):
            # STUDY L42: Make a fresh query dictionary so adding a key does not alter the original
            # filters.
            query = dict(params)
            # STUDY L43: Only append the key if present and not already included in the current URL.
            if key and "api_key" not in parse_qs(urlsplit(url).query):
                query["api_key"] = key
            # STUDY L45: Catch a network failure and translate it into an understandable app error.
            try:
                # STUDY L46: GET sends the query and accepts either GeoJSON or JSON. The timeout
                # tuple gives connection and read timeouts in seconds.
                response = session.get(url, params=query, timeout=(12,45),
                                       headers={"Accept":"application/geo+json, application/json",
                                                "User-Agent":"HydroForecast/1.5.0"})
            # STUDY L49: RequestException covers network and request-related errors. from None hides
            # the underlying exception chain from the displayed error.
            except requests.RequestException:
                raise ValueError("USGS Water Data service is temporarily unavailable. Retry later.") from None
            # STUDY L51: HTTP 429 indicates a rate limit. An explicit message gives the user a
            # recovery option.
            if response.status_code == 429:
                raise ValueError("USGS rate limit reached. Configure USGS_API_KEY or retry later.")
            # STUDY L53: Other unsuccessful HTTP status codes should not be treated as observations.
            if not response.ok:
                raise ValueError(f"USGS Water Data API returned HTTP {response.status_code}. Check the station or date range.")
            # STUDY L55: Validate the response structure before processing it.
            try:
                # STUDY L56: Decode the response body into Python objects (usually dictionaries and
                # lists).
                doc = response.json()
                # STUDY L57: GeoJSON stores collection records in the features list.
                points = doc["features"]
            # STUDY L58: Unexpected response formats are rejected, not silently converted to an
            # empty dataset.
            except (ValueError, KeyError, TypeError):
                raise ValueError("USGS returned an unexpected response instead of data.") from None
            # STUDY L60: Extend appends every returned record to the accumulated list.
            rows.extend(points)
            # STUDY L61: A generator searches the link list for a relation named next. next(...,
            # None) returns None if no matching link exists.
            nxt = next((l.get("href") for l in doc.get("links",[]) if l.get("rel")=="next"), None)
            # STUDY L62: Stop when there is no continuation link or the returned page contains no
            # records.
            if not nxt or not points:
                return rows
            # STUDY L64: Resolve relative links using the current page URL.
            url=urljoin(url,nxt)
            # STUDY L65: Parse the new URL before sending any request.
            parsed=urlsplit(url)
            # STUDY L66: Restrict pagination to the expected HTTPS host and reject repeated URLs, so
            # a continuation cannot send the API key to an unexpected host or loop indefinitely.
            if parsed.scheme!="https" or parsed.hostname!="api.waterdata.usgs.gov" or url in seen:
                raise ValueError("Unexpected USGS pagination response.")
            # STUDY L68: Remember this continuation URL.
            seen.add(url)
            # STUDY L69: The continuation already contains its pagination parameters; avoid sending
            # the initial filters again.
            params={}
    # STUDY L70: Reaching the page cap with remaining results is an explicit failure, not a
    # truncated dataset.
    raise ValueError("USGS results exceed the safe pagination limit. Use a smaller area or date range.")


# STUDY L73: Convert raw GeoJSON features to exactly one daily time series and provenance
# dictionary.
def parse_daily(records):
    """Select a single series by valid date count; never mix distinct measurement series."""
    # STUDY L75: Start with an empty list, then create one dictionary per API feature.
    rows=[]
    # STUDY L76: Loop through all returned observation features.
    for f in records:
        # STUDY L77: Properties contains the actual observation fields; use an empty dictionary if
        # absent.
        p=f.get("properties",{})
        # STUDY L78: Collect date, value, series identifier, units, approval and modification date.
        # The alternative keys support response naming differences.
        rows.append({"date":p.get("time"), "value":p.get("value"),
                     "series":p.get("time_series_id") or p.get("timeseries_id") or "unspecified",
                     "unit":p.get("unit_of_measure"), "approval":p.get("approval_status",p.get("approvals_status")),
                     "modified":p.get("last_modified") or ""})
    # STUDY L82: Stop if there were no observation features at all.
    if not rows:
        raise ValueError("No USGS daily mean discharge returned for this station and period.")
    # STUDY L84: DataFrame converts the dictionaries into a table with columns.
    d=pd.DataFrame(rows)
    # STUDY L85: Parse dates in UTC, remove timezone information and normalize to midnight. Invalid
    # dates become NaT.
    d["date"]=pd.to_datetime(d.date,errors="coerce",utc=True).dt.tz_convert(None).dt.normalize()
    # STUDY L86: Convert values to numbers; malformed numbers become NaN, and infinite values are
    # also replaced with NaN.
    d["value"]=pd.to_numeric(d.value,errors="coerce").replace([np.inf,-np.inf],np.nan)
    # STUDY L87: Drop rows without a parseable date because they cannot be assigned to a calendar
    # day.
    d=d.dropna(subset=["date"])
    # STUDY L88: If this removed every row, there is no usable time index.
    if d.empty:
        raise ValueError("No valid USGS observation dates.")
    # STUDY L90: Create a Boolean flag for nonmissing, nonnegative discharge; invalid measurements
    # remain in the table for the later quality checks.
    d["valid"]=d.value.notna() & d.value.ge(0)
    # STUDY L91: Count distinct valid dates per series. Counting dates, not rows, avoids rewarding
    # duplicate observations.
    counts=d.loc[d.valid].groupby("series").date.nunique()
    # STUDY L92: No series with valid dates means there is no usable discharge history.
    if counts.empty:
        raise ValueError("No usable nonnegative USGS discharge records.")
    # STUDY L94: Sort counts in descending order; a stable sort preserves prior ordering for ties.
    # Select the first series with the largest count.
    selected=counts.sort_values(ascending=False,kind="stable").index[0]
    # STUDY L95: Retain only that series. copy prevents subsequent changes from affecting the
    # earlier table.
    d=d.loc[d.series==selected].copy()
    # STUDY L96: Extract nonmissing units and remove surrounding whitespace.
    unit=d.unit.dropna().astype(str).str.strip()
    # The app's charts use the physical parameter 00060 unit, ft³/s.
    # STUDY L98: Reject explicitly reported incompatible units. A missing unit is not rejected by
    # this condition.
    if not unit.empty and not set(unit).issubset({"ft^3/s","ft³/s","ft3/s","cfs"}):
        raise ValueError("The USGS time series does not have the expected discharge unit ft³/s.")
    # STUDY L100: Flag rows whose approval-status text contains Approved, case-insensitively, using
    # the original implementation.
    d["approved"]=d.approval.astype(str).str.contains("Approved",case=False)
    # STUDY L101: Record the row count before deduplication for the provenance report.
    before=len(d)
    # STUDY L102: For each date, sorting and keep=last favor valid records, then marked-approved
    # records, then larger modification values.
    d=d.sort_values(["date","valid","approved","modified"]).drop_duplicates("date",keep="last")
    # STUDY L103: Sort the retained single daily observations in calendar order.
    d=d.sort_values("date")
    # STUDY L104: Use dates as the index, values as the Series contents, and observed as its name.
    daily=d.set_index("date").value.rename("observed")
    # STUDY L105: Return provenance about the selection: API version, parameter/statistic, chosen
    # series, candidate count, duplicate removal and records not marked approved.
    info={"usgs_api_version":"v1", "usgs_parameter_code":"00060","usgs_statistic_id":"00003",
          "usgs_time_series_id":str(selected),"usgs_returned_series":int(len(counts)),
          "usgs_duplicate_records_removed":int(before-len(d)),
          "usgs_not_marked_approved":int((~d.approved).sum()),"usgs_source_url":SOURCE_URL}
    # STUDY L109: The return value is a two-element tuple: daily series and metadata dictionary.
    return daily, info


# STUDY L112: Public function: construct the official daily-mean request and delegate response
# cleaning to parse_daily.
def usgs_daily(site,start,end,api_key=None):
    # STUDY L113: The request uses the normalized station identifier, mean-discharge filters, and
    # inclusive date interval in API syntax.
    return parse_daily(features("daily",{"monitoring_location_id":station_identifier(site),
        **DAILY_FILTER, "time":f"{pd.Timestamp(start).date()}/{pd.Timestamp(end).date()}"},api_key))


# STUDY L117: Transform one GeoJSON station feature into the simple dictionary expected by the map
# and metadata panel.
def _location(feature):
    # STUDY L118: Read descriptive attributes separately from geographic geometry.
    p=feature.get("properties",{})
    # STUDY L119: GeoJSON geometry stores coordinates in longitude, latitude order; geometry itself
    # can be missing.
    c=(feature.get("geometry") or {}).get("coordinates")
    # STUDY L120: Prefer the official monitoring location number, then derive it from the available
    # identifier.
    ident=p.get("monitoring_location_number") or str(p.get("id",feature.get("id",""))).removeprefix("USGS-")
    # STUDY L121: Ignore incomplete locations or identifiers that cannot be represented as numeric
    # station IDs.
    if not c or len(c)<2 or not ident.isdigit():
        return None
    # STUDY L123: Return standardized station fields. Map latitude is coordinate 1 and longitude is
    # coordinate 0; optional fields may be None.
    return {"id":ident,"name":p.get("monitoring_location_name") or ident,
            "lat":float(c[1]),"lon":float(c[0]),
            "drain_area_va":p.get("drainage_area"),"alt_va":p.get("altitude"),
            "alt_datum_cd":p.get("vertical_datum"),"huc_cd":p.get("hydrologic_unit_code"),
            "site_tp_cd":p.get("site_type_code")}


# STUDY L130: Retrieve station metadata and optionally add the catalog's historical record dates.
def station_metadata(site,api_key=None):
    # STUDY L131: Validate and normalize the input identifier.
    ident=station_identifier(site)
    # STUDY L132: Query the monitoring-locations collection for this exact station.
    locations=features("monitoring-locations",{"id":ident},api_key)
    # STUDY L133: Convert candidate features and retain only the matching station number. The walrus
    # operator := assigns a value within an expression.
    records=[x for f in locations if (x:=_location(f)) is not None and x["id"]==ident.removeprefix("USGS-")]
    # STUDY L134: A missing station is an error rather than a guessed identifier.
    if not records:
        raise ValueError("USGS monitoring station not found.")
    # STUDY L136: Use the first matching metadata record.
    result=records[0]
    # The catalog is optional, as in the existing app. Failure does not
    # invalidate the station metadata itself.
    # STUDY L139: Try catalog enrichment independently so unavailable catalog data does not erase
    # valid station information.
    try:
        # STUDY L140: Ask the time-series catalog for daily mean discharge records at this station.
        cat=features("time-series-metadata",{"monitoring_location_id":ident,**CATALOG_FILTER},api_key)
        # STUDY L141: Extract the properties dictionaries from all returned catalog entries.
        props=[f.get("properties",{}) for f in cat]
        # STUDY L142: Collect known start dates (first ten characters of ISO-style dates). The list
        # comprehension skips rows without a start.
        begins=[str(p.get("begin") or p.get("start"))[:10] for p in props if p.get("begin") or p.get("start")]
        # STUDY L143: Collect known end dates.
        ends=[str(p.get("end"))[:10] for p in props if p.get("end")]
        # STUDY L144: The earliest known beginning and latest known end are catalog bounds, not
        # proof of a continuous observation record.
        if begins: result["record_start"]=min(begins)
        if ends: result["record_end"]=max(ends)
        # STUDY L146: Count catalog records matched by the filters.
        result["daily_discharge_series"]=len(props)
    # STUDY L147: Treat a catalog-specific ValueError as optional metadata unavailability.
    except ValueError:
        pass
    # STUDY L149: Return the station dictionary, potentially enriched with catalog dates.
    return result


# STUDY L152: Great-circle distance in km using the haversine expression and a mean Earth radius.
def _distance(lat,lon,y,x):
    # STUDY L153: Convert latitudes from degrees to radians because math trigonometry expects
    # radians.
    a,b=map(math.radians,(lat,y))
    # STUDY L154: Form latitude and longitude differences in radians.
    dlat=b-a; dlon=math.radians(x-lon)
    # STUDY L155: Compute the central angle and multiply by Earth's mean radius (6371.0088 km).
    # min(1, ...) protects asin from slight floating-point overflow.
    return 6371.0088*2*math.asin(math.sqrt(min(1,math.sin(dlat/2)**2+
                         math.cos(a)*math.cos(b)*math.sin(dlon/2)**2)))


# STUDY L159: Discover real stream stations within a coordinate box using the time-series catalog,
# then sort by geographic distance.
def nearby_stations(lat,lon,api_key=None):
    """Discover actual daily mean discharge catalog entries in the original ±0.5° box."""
    # STUDY L161: Validate legal geographic latitude and longitude ranges.
    if not -90<=lat<=90 or not -180<=lon<=180:
        raise ValueError("Invalid search coordinates.")
    # STUDY L163: Build a half-degree search extent north and south, clamped to the poles.
    lo,hi=max(-90,lat-.5),min(90,lat+.5)
    # STUDY L164: Build a half-degree extent west and east of the selected longitude.
    west,east=lon-.5,lon+.5
    # STUDY L165: Usually one longitude interval is sufficient.
    spans=[(west,east)]
    # STUDY L166: Split the longitude interval into two spans if it crosses the international date
    # line.
    if west<-180: spans=[(west+360,180),(-180,east)]
    elif east>180: spans=[(west,180),(-180,east-360)]
    # STUDY L168: A dictionary maps each candidate official ID to its distance in km.
    candidates={}
    # STUDY L169: Query every longitude span separately.
    for w,e in spans:
        # STUDY L170: The bounding-box string is west,south,east,north in decimal degrees.
        bbox=",".join(f"{n:.5f}" for n in (w,lo,e,hi))
        # STUDY L171: Look up catalog entries with the discharge filters; use a smaller pagination
        # cap for discovery.
        cat=features("time-series-metadata",{"bbox":bbox,**CATALOG_FILTER},api_key,page_limit=30)
        # STUDY L172: Examine each catalog feature.
        for f in cat:
            # STUDY L173: Extract the properties containing the associated monitoring-location ID.
            p=f.get("properties",{})
            # STUDY L174: Normalize the monitoring-location reference to text.
            ident=str(p.get("monitoring_location_id",""))
            # STUDY L175: Get the catalog geometry's longitude and latitude.
            c=(f.get("geometry") or {}).get("coordinates")
            # STUDY L176: Accept only recognized USGS IDs with numeric station numbers and usable
            # coordinates.
            if ident.startswith("USGS-") and ident[5:].isdigit() and c and len(c)>=2:
                # STUDY L177: Store the distance; repeated catalog series at the same station share
                # one ID in this dictionary.
                candidates[ident]=_distance(lat,lon,float(c[1]),float(c[0]))
    # Query official location metadata for the catalog-backed nearest gauges.
    # Batches avoid oversized URLs; exclude non-stream types as the old search did.
    # STUDY L180: Sort IDs from nearest to farthest using the stored distances.
    ids=sorted(candidates,key=candidates.get)
    # STUDY L181: This list will contain station dictionaries, rather than individual catalog
    # series.
    stations=[]
    # STUDY L182: Process up to 25 IDs at a time to keep URL lengths manageable.
    for offset in range(0,len(ids),25):
        # STUDY L183: Take the current slice of the ordered ID list.
        batch=ids[offset:offset+25]
        # STUDY L184: Retrieve official location metadata for that comma-separated batch.
        loc=features("monitoring-locations",{"id":",".join(batch)},api_key,page_limit=5)
        # STUDY L185: Normalize each returned location.
        for f in loc:
            item=_location(f)
            # STUDY L187: Retain stream-site type ST only, and check that the station belongs to the
            # catalog-backed candidates.
            if item and item["site_tp_cd"]=="ST" and "USGS-"+item["id"] in candidates:
                # STUDY L188: Append the normalized gauge to the list.
                stations.append(item)
        # STUDY L189: Stop requesting additional batches when at least 50 stream stations have been
        # collected.
        if len(stations)>=50:
            break
    # STUDY L191: Recompute distances using official location coordinates, sort, and return at most
    # 50 nearest stations. This is geographic distance, not distance along the river or membership
    # in the same watershed.
    return sorted(stations,key=lambda s:_distance(lat,lon,s["lat"],s["lon"]))[:50]
