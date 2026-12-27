# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# READER GUIDE: Comments explain the scientific purpose and the Python workflow.
# Lines beginning with # are explanatory notes and are not executed.
# This module is part of HydroForecast; see README.md for setup and module relationships.

# STUDY L5: MODULE PURPOSE: retrieve physical hydrological observations and provide compatibility
# wrappers for monthly callers. The main app uses the daily functions and delegates detailed
# calendar screening to data_quality.py.
"""Retrieve daily hydrological data and aggregate it into monthly observations."""
# Work with dated observations and tables.
import pandas as pd
# Retrieve information from remote web services.
# STUDY L9: requests returns HTTP responses and raises request errors for failed connections or HTTP
# codes when requested.
import requests
# STUDY L10: HTTPAdapter configures pooled HTTPS connections and attaches the retry policy.
from requests.adapters import HTTPAdapter
# STUDY L11: Retry is the underlying urllib3 policy object.
from urllib3.util.retry import Retry


# STUDY L14: Reusable GET helper for remote read-only requests; **kwargs forwards parameters such as
# params and timeout.
def retry_get(url, **kwargs):
    """Retry transient failures for read-only HTTP requests, not invalid input."""
    # STUDY L16: Retry only selected transient HTTP statuses, with bounded retries and backoff.
    # Respect the server's Retry-After header if provided.
    policy = Retry(total=2, connect=2, read=2, status=2, backoff_factor=1,
                   status_forcelist=(429, 500, 502, 503, 504),
                   allowed_methods=frozenset({'GET'}), respect_retry_after_header=True)
    # STUDY L19: A context manager ensures that the temporary session closes, even if a request
    # raises an exception.
    with requests.Session() as session:
        # STUDY L20: Attach the retry policy to HTTPS requests.
        session.mount('https://', HTTPAdapter(max_retries=policy))
        # STUDY L21: Send the request and return its response; the caller checks the status and
        # decodes data.
        return session.get(url, **kwargs)


# STUDY L24: A lightweight monthly-mean helper retained for the compatibility functions, not the
# full v1.5 daily quality screening.
def monthly(daily):
    # Missing months remain missing rather than silently becoming zero.
    # Make an independent copy so cleaning does not alter the caller's data.
    daily = daily.copy()
    # Convert timestamps to a common UTC time basis, then remove timezone metadata.
    daily.index = pd.to_datetime(daily.index, utc=True).tz_convert(None)
    # Group daily records by calendar month and compute their mean, not their total.
    # STUDY L31: MS labels each month by its start. mean skips missing values and empty months
    # remain missing; this helper does not test coverage.
    return daily.sort_index().resample('MS').mean().rename('observed')


# STUDY L34: Re-export the modern USGS adapter's daily retrieval, metadata and nearby station
# discovery for app.py.
from usgs_api import usgs_daily, station_metadata, nearby_stations


# STUDY L37: Compatibility function for callers expecting a monthly USGS Series. The optional key is
# passed to the modern adapter.
def usgs(site, start, end, api_key=None):
    """Compatibility wrapper for monthly USGS daily mean discharge."""
    # STUDY L39: The daily adapter returns two objects; the underscore receives unused metadata.
    daily, _ = usgs_daily(site, start, end, api_key)
    return monthly(daily)


# STUDY L43: Main NASA path: latitude/longitude select a land location and start/end bound the daily
# image collection. original controls the unit conversion.
def gldas_daily(lat, lon, start, end, credentials, project, original=False):
    """Read GLDAS daily runoff flux at a point using Earth Engine.

    Qs_tavg is a flux in kg/m²/s. Multiplication by 86400 converts
    it to daily water-equivalent depth in mm/day. Original mode retains
    the raw flux used by the notebook, with its correct physical label.
    """
    # Load the Earth Engine client only when NASA data are requested.
    import ee
    # JSON converts the credential dictionary to the format accepted by Earth Engine.
    import json
    # Authenticate using the private service account supplied by the application; never publish its
    # key.
    # STUDY L56: ServiceAccountCredentials takes the service account email and JSON-encoded private
    # credential dictionary. Credentials come from the app's secret configuration, not from this
    # file.
    creds = ee.ServiceAccountCredentials(credentials['client_email'], key_data=json.dumps(dict(credentials)))
    # Connect to Earth Engine using the registered Cloud project.
    # STUDY L58: Initialize the authenticated Earth Engine client for the configured project.
    ee.Initialize(creds, project=project)
    # Earth Engine expects longitude first, then latitude, unlike many map widgets.
    point = ee.Geometry.Point([lon, lat])
    # Select daily GLDAS runoff images and the Qs_tavg band; the end date is exclusive, so add one
    # day.
    # STUDY L63: filterDate uses an exclusive end date, hence adding one day to include the
    # requested final date. select keeps only the modeled surface-runoff band.
    collection = ee.ImageCollection('NASA/GLDAS/V022/CLSM/G025/DA1D').filterDate(str(start), str(pd.Timestamp(end).date()+pd.Timedelta(days=1))).select('Qs_tavg')
    # Define a server-side operation that extracts one daily runoff value at the selected point.
    # STUDY L65: Define an image-processing function that Earth Engine applies on its servers rather
    # than downloading every raster.
    def extract(image):
        # Sample the runoff band at approximately 27.83 km scale, consistent with the coarse GLDAS grid.
        # STUDY L67: reduceRegion obtains a mean for the point selection at the specified scale; get
        # retrieves the selected property's value.
        value = image.reduceRegion(ee.Reducer.mean(), point, 27830).get('Qs_tavg')
        # Attach the date and extracted value as properties for later retrieval.
        # STUDY L69: Return an image with extra date and runoff properties, allowing the later
        # collection reducer to transfer a small table.
        return image.set('day', image.date().format('YYYY-MM-dd')).set('runoff', value)
    # Retrieve one year at a time to keep server responses manageable.
    # Prepare an empty list to collect the annual batches of daily observations.
    # STUDY L72: An empty list will accumulate retrieved pairs from all annual subsets.
    rows = []
    # Process one calendar year per request to limit response size.
    for year in range(start.year, end.year+1):
        # Restrict the image collection to the current year and apply the extraction to each image.
        # STUDY L76: The second filter intersects the original date range with a single year;
        # map(extract) adds daily properties.
        subset = collection.filterDate(f'{year}-01-01', f'{year+1}-01-01').map(extract)
        # Transfer the date/value pairs from Earth Engine to Python and append them to the list.
        # STUDY L78: reduceColumns builds a list of property pairs. getInfo synchronously
        # materializes that server-side result in Python; extend appends the year's pairs.
        rows.extend(subset.reduceColumns(ee.Reducer.toList(2), ['day','runoff']).get('list').getInfo())
    # Stop rather than attempting to forecast an empty dataset.
    if not rows:
        raise ValueError('No GLDAS land runoff data are available for this location and period. Select a valid land location or another historical period.')
    # Build a two-column table from the downloaded records.
    # STUDY L83: Assign names to the two columns of the downloaded values.
    frame = pd.DataFrame(rows, columns=['date','value'])
    # Convert flux to mm/day by multiplying by 86400 seconds/day unless original mode is selected;
    # then average by month.
    # STUDY L86: This function still returns daily values. For normal modes, one kg/m² of water is
    # approximately one mm of water depth, so 86400 converts the per-second flux to mm/day. Original
    # mode keeps the source flux; monthly averaging is done by the caller or wrapper.
    return pd.Series(pd.to_numeric(frame.value, errors='coerce').to_numpy()*(1 if original else 86400), index=pd.to_datetime(frame.date), name='observed')



# STUDY L90: Compatibility wrapper: request daily values using the same parameter order, then use
# the simple monthly mean helper.
def gldas(lat, lon, start, end, credentials, project, original=False):
    """Compatibility wrapper for monthly GLDAS runoff."""
    # STUDY L92: Return a monthly Series, not the quality report. The main v1.5.0 app uses
    # gldas_daily and monthly_quality instead.
    return monthly(gldas_daily(lat, lon, start, end, credentials, project, original))
