# HydroForecast v2.0.0 — annotated Streamlit application.
# STUDY L<number> references retain the v1.5.0 study-edition line numbers.
# v2.0 changes the presentation, documentation, and input/configuration feedback.
# Scientific stages and algorithms are preserved; see VALIDATION.md for scope.

# READER GUIDE: Comments explain the scientific purpose and the Python workflow.
# Lines beginning with # are explanatory notes and are not executed.
# This module is part of HydroForecast; see README.md for setup and module relationships.

# STUDY L5: MODULE PURPOSE: the Streamlit entry point. This file connects browser widgets to the
# eight-file analysis pipeline, produces charts and downloads, and stores the last successful run.
"""HydroForecast: user interface and coordination of the analysis modules."""
# Build the web interface and manage browser-session state.
# STUDY L7: Streamlit automatically reruns this script from top to bottom when most widgets change.
# Results saved to st.session_state can persist across reruns.
import streamlit as st
# Work with dated observations and tables.
# STUDY L9: A pandas Series is a date-indexed one-dimensional dataset; a DataFrame is a table. Both
# are used throughout the application.
import pandas as pd
# Work with calendar dates.
# STUDY L11: date is Python's calendar-date class; date.today() supplies the current local server
# date.
from datetime import date
# Create in-memory files for downloads.
# STUDY L13: io creates bytes buffers; zipfile compresses results; json reads/writes structured data
# and credentials in text form.
import io, zipfile, json
# STUDY L14: Path provides portable file paths rather than manually concatenating directory names.
from pathlib import Path
# STUDY L15: perf_counter measures elapsed time using a monotonic clock.
from time import perf_counter
# STUDY L16: escape safely encodes characters in station names for the map's HTML labels.
from html import escape
# Retrieve information from remote web services.
import requests
# Build interactive geographic maps.
# STUDY L20: Folium creates Leaflet-based interactive maps in Python.
import folium
# Connect Folium maps to Streamlit and receive user interactions.
# STUDY L22: st_folium displays a Folium map as a Streamlit component and returns interaction data
# as dictionaries.
from streamlit_folium import st_folium
# Import data retrieval functions from the neighboring hydrology.py module.
# STUDY L24: These local functions interface with USGS station observations/metadata, NASA runoff
# and safe HTTP requests.
from hydrology import usgs_daily, gldas_daily, station_metadata, nearby_stations, retry_get
# STUDY L25: The new v1.5 data-quality functions screen daily and CSV records, produce a complete
# monthly calendar, and reject internal gaps.
from data_quality import monthly_quality, csv_monthly, contiguous_usable
# Import model fitting and prediction from forecasting.py.
# STUDY L27: fit_model searches SARIMA candidates on a training series; predict generates point
# forecasts and interval bounds from an already fitted model.
from forecasting import fit_model, predict
# Import accuracy calculations from evaluation.py.
# STUDY L29: metrics calculates error scores; compare_models adds benchmark forecasts;
# rolling_validation repeats historical tests.
from evaluation import metrics, compare_models, rolling_validation
# Import chart-building functions from visualization.py.
# STUDY L31: The visualization helpers turn analysis tables into interactive figures and readable
# display tables.
from visualization import chart, historical_chart, rolling_metric_chart, rolling_prediction_chart, residual_chart, metric_table, testing_period
# STUDY L32: literal_eval parses the stored string representation of Python tuples without
# evaluating arbitrary expressions.
from ast import literal_eval

# STEP 1 (notebook import/setup): configure the Streamlit display.
# Shared TopoTool v2.1 / ClimateWise v2.0 design; keep native toolbar spacing
# to avoid overlap with the banner. No numerical settings are modified.
APP_VERSION = "2.0.0"
SOURCE_NOTEBOOK = "https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1"
st.set_page_config(
    page_title="HydroForecast v2.0 | Hydrological Forecasting",
    page_icon="💧", layout="wide", initial_sidebar_state="expanded",
)
st.markdown("""
<style>
[data-testid="stAppViewContainer"] .main .block-container, [data-testid="stMainBlockContainer"] {max-width:1400px}
[data-testid="stSidebar"] {border-right:1px solid rgba(128,128,128,.18)}
.hero {padding:1.25rem 1.45rem;background:linear-gradient(120deg,#132d44,#245a68);border-radius:13px;color:white;margin-bottom:1rem}
.hero h1 {font-size:2.1rem;line-height:1.15;color:white;margin:0 0 .35rem;padding:0}
.hero p {color:#dcf4f4;margin:0;font-size:1rem}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.23);padding:12px;border-radius:8px}
.mobile-help {display:none}
@media(max-width:768px){.mobile-help{display:block;padding:.75rem 1rem;border:1px solid #b9cbd1;border-radius:.5rem;margin-bottom:.8rem}}
</style>
<div class="hero"><h1>HydroForecast v2.0</h1><p>Monthly river discharge and surface runoff forecasting</p></div>
<div class="mobile-help" role="note">On a small screen, open the sidebar using the arrow at the top left for analysis settings.</div>
""", unsafe_allow_html=True)

# Credit the Streamlit adaptation and the original research separately.
st.markdown(
    "**Streamlit application**  \n"
    f"Developed by [Mohammad Shaito, Ph.D.](https://sites.google.com/view/mohammad-shaito) · Version {APP_VERSION}\n\n"
    "**Original research tool**  \n"
    "Qianjin Zheng & Adnan Rajib · Hydrology and Hydroinformatics Innovation (H2I) Lab · The University of Texas at Arlington  \n"
    f"[Original notebook]({SOURCE_NOTEBOOK}) · [H2I Lab](https://www.adnanrajib.com/)"
)

# Consolidate the introduction and workflow in one collapsible help panel,
# matching the companion scientific applications while reducing scrolling.
with st.expander("ℹ️ About and how to use HydroForecast", expanded=False):
    st.markdown("""
### About HydroForecast

HydroForecast v2.0 is a web-based research and educational application for analyzing
historical monthly river discharge and modeled surface runoff, forecasting future
monthly values, and evaluating seasonal autoregressive integrated moving average
(SARIMA) predictions. It brings data access, quality screening, statistical modeling,
validation, interactive visualization and reproducible exports into one browser-based
workflow without requiring users to write Python code.

**Original research methodology:** Qianjin Zheng and Adnan Rajib, Hydrology and
Hydroinformatics Innovation (H2I) Lab, The University of Texas at Arlington, developed
the [original Google Colab notebook](https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1)
using USGS streamflow, NASA GLDAS surface runoff and seasonal ARIMA forecasting.

**Scientific and software development:** [Mohammad Shaito, Ph.D.](https://sites.google.com/view/mohammad-shaito/)
developed the enhanced HydroForecast Streamlit application, extending the notebook
with independent forecast evaluation, data-quality control, flexible model selection
and accessible research workflows. These capabilities were introduced through earlier
HydroForecast releases, including v1.5. Version 2.0 preserves their scientific
calculations and provides a consistent presentation with TopoTool and ClimateWise.

### Improvements over the original notebook

**Scientific methodology and statistical validation**

| Original notebook | HydroForecast enhancements |
|---|---|
| Model selection using the complete historical series | Chronological training and independent holdout testing (3–24 months); select model orders without using reserved observations, evaluate the forecasts, then refit the selected specification on all usable history for future predictions. |
| One 256-candidate SARIMA search and fixed four-month seasonal cycle | Fast (16 candidates), Advanced (81), and Original notebook (256) modes; configurable 4-, 6- or 12-month cycles in Fast/Advanced; AIC-ranked candidate tables and optimizer convergence information. |
| Descriptive statistics for observed and predicted values | Independent held-out MAE, RMSE and Nash–Sutcliffe efficiency (NSE), actual-versus-predicted charts, and training residual diagnostics. |
| Point forecasts | Nominal 95% model-based prediction intervals for future and held-out forecasts; empirical interval coverage on observed testing months. |
| No comparison with simple forecasting alternatives | Persistence (last observed training value) and annual seasonal naïve (repeating the last 12 training months) benchmarks on identical testing dates. |
| One full-series fitting workflow | Optional rolling-origin validation at up to three historical origins, each predicting six months, to examine consistency across historical periods. |

Fast and Advanced modes require converged candidates with defined AIC. Original
notebook mode retains the original candidate space, four-month cycle, fixed final
seasonal order (0,1,1,4) and raw GLDAS flux, but still uses the application's
holdout workflow. It is **not an exact full-notebook reproduction**.

**Data access, quality and physical interpretation**

- Modern USGS Water Data API v1 retrieval with station discovery by ID, city or map,
  station metadata, single-series selection and handling of paginated daily records.
- NASA GLDAS-2.2 location selection by city, interactive map or manual coordinates,
  with explicit point confirmation and coverage guidance.
- Correct runoff units: GLDAS raw flux in kg/m²/s is converted to mm/day in
  Fast/Advanced modes; Original notebook mode keeps the raw flux with its correct
  label. Monthly means are not monthly accumulated runoff.
- Calendar-month quality screening for daily sources, adjustable valid-day coverage
  (50–100%, default 90%), missing/invalid observations and incomplete months. Unusable
  interior months prevent fitting rather than being silently dropped or imputed.
- Daily or monthly user-uploaded CSV data and a real archived USGS example with
  source metadata for reproducible offline demonstrations.

**Research usability and reproducibility**

- Guided sidebar settings, interactive location selection, input validation,
  progress and elapsed-time indicators, and actionable data-retrieval feedback.
- Historical descriptive statistics, interactive full-record and detailed forecast
  charts, numeric forecast tables, transparent candidate-model selection and evaluation charts.
- Optional validation reuses loaded observations; settings changes or a failed
  run do not replace the last successful analysis.
- Downloadable historical observations, quality reports, forecasts, validation
  predictions, interval bounds, statistics, baseline scores, residuals, rolling
  results (when run), metadata and a standalone interactive HTML forecast chart.

### Choose the correct data source

| Source | Hydrological quantity | Geographic coverage |
|---|---|---|
| USGS streamflow | Measured monthly mean daily discharge (ft³/s) | US and supported territories; gauge-dependent availability |
| NASA GLDAS-2 runoff | Modeled monthly mean daily surface runoff (mm/day; Original mode kg/m²/s) | Near-global land, 0.25° grid; server-side Earth Engine credentials required |
| Upload CSV | Daily or monthly values in your specified unit | Any location with suitable observations |

### How to use

1. **Select a source** under Hydrological analysis settings. For a first run,
   use **Fast**, a **12-month** seasonal cycle, **6 forecast months**, and **12
   historical testing months**. Daily records default to 90% valid-day coverage.
2. **Choose the location or upload data.** For USGS, enter a valid station ID
   (leading zeros matter) or use city/map search, find nearby streamflow stations
   and select the intended gauge. For NASA, search a city, choose a land point
   on the map or enter coordinates; confirm the selected location. For CSV,
   choose the input frequency and upload columns named **date** and **observed**
   (YYYY-MM-DD, nonnegative numerical values, one observation per selected
   calendar period); enter the physical unit. The bundled USGS example requires
   no hydrology data-service account.
3. **Set the historical period and forecasting options.** Online sources need
   historical start/end dates; use whole months where possible. Forecast 1–12 months
   and reserve 3–24 months for testing. After quality screening and the holdout,
   at least 36 training months (or three seasonal cycles, if longer) must remain.
4. **Click Run hydrological analysis** once and wait. Larger searches may take
   several minutes. Check the last successful analysis summary to confirm which
   settings, location and dates the displayed results represent.
5. **Review the results.** Historical analysis shows observations, statistics and
   monthly quality. Monthly forecast shows the future predictions and intervals.
   Model evaluation shows withheld accuracy, candidate models, convergence,
   benchmarks and training residuals. MAE/RMSE are lower-is-better (in the
   data unit); NSE is dimensionless and higher-is-better, with 1 indicating
   perfect agreement. Compare with the practical benchmarks, not NSE alone.
6. **Run advanced validation** in Model evaluation when additional historical
   testing is needed. The up-to-three six-month experiments use only observations
   available before each test and do not change the future forecast.
7. **Download results** in Data & downloads. The analysis ZIP includes data,
   scores, predictions, quality, metadata and the HTML forecast chart. The
   Methodology & help tab provides detailed scientific definitions and references.

**Try a reproducible example:** select **Upload CSV → Use real USGS sample (2015 to 2024)**.
The archived Trinity River at Dallas, Texas (USGS station 08057000) dataset has
3,653 daily observations and 120 complete calendar months. With the above Fast
settings, the model trains on January 2015–December 2023, tests January–December
2024, and forecasts January–June 2025. The v2.0 offline regression reproduced
the v1.5 results exactly on this archived input; this does not guarantee skill
at other locations or in future periods.

**Scientific limitations:** Daily values are averaged, not summed. Measured
discharge and modeled runoff are distinct quantities. Pre-aggregated monthly CSV
data cannot verify daily coverage. Point predictions and nominal intervals are
clipped at zero; actual coverage is not guaranteed. Inspect convergence warnings.
SARIMA does not explicitly model future weather or watershed processes.
HydroForecast is not an operational flood-warning or an independent basis for engineering design.

**Data and methods:** [Original research notebook](https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1) ·
[H2I Lab](https://www.adnanrajib.com/) · [USGS Water Data](https://waterdata.usgs.gov/) ·
[NASA GLDAS-2.2](https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D) ·
[SARIMAX](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html) ·
[Forecast accuracy](https://otexts.com/fpp3/accuracy.html) ·
[Time-series cross-validation](https://otexts.com/fpp3/tscv.html)
""")

# STUDY L92: __file__ identifies this script; resolve().parent finds its actual directory. This
# makes sample lookup independent of the working directory.
SAMPLE_DIR = Path(__file__).resolve().parent
# STUDY L93: The / operator on Path joins the directory to the original archived daily CSV filename.
USGS_SAMPLE = SAMPLE_DIR / 'HydroForecast_sample_USGS_daily_2015_2024.csv'
# STUDY L94: The companion JSON contains metadata about that archived sample; keep it with the
# original release.
USGS_SAMPLE_META = SAMPLE_DIR / 'HydroForecast_sample_USGS_metadata.json'

# STUDY L96: Reusable display helper. q is the quality-report DataFrame; frequency and threshold
# describe the input, and key gives the download widget a unique identifier.
def show_quality(q, frequency, threshold, key):
    """Show every calendar month, including excluded months."""
    # STUDY L98: Determine whether daily coverage is meaningful. Pre-aggregated monthly CSV cannot
    # reveal the individual days.
    daily = frequency == 'Daily observations'
    # STUDY L99: The conditional expression selects the appropriate explanation. :.0% formats a
    # fraction such as 0.90 as 90%.
    st.caption(f'Minimum daily coverage: {threshold:.0%}. Coverage = valid days divided by all calendar days. Monthly values are means of valid daily values.' if daily else 'Monthly CSV: validity and continuity are checked; daily coverage cannot be verified from supplied monthly values.')
    # STUDY L100: Create three side-by-side metric containers for the quality report.
    cols = st.columns(3)
    # STUDY L101: len(q) counts all calendar rows, including excluded months.
    cols[0].metric('Months assessed', len(q))
    # STUDY L102: Summing a Boolean column counts True values; int returns a plain integer.
    cols[1].metric('Usable months', int(q['usable'].sum()))
    # STUDY L103: The tilde ~ negates the Boolean usable mask; summing counts the excluded rows.
    cols[2].metric('Excluded months', int((~q['usable']).sum()))
    # STUDY L104: Show daily-specific guidance only for a daily source.
    if daily:
        st.caption('Partial requested boundaries and unfinished or future months are excluded for daily sources. Missing, negative and nonnumeric daily values are not counted as valid.')
    # STUDY L106: Display the complete quality report, not just rows used for fitting.
    st.dataframe(q, use_container_width=True)
    # STUDY L107: Serialize the report to CSV with its date index and serve it via a distinct
    # download widget.
    st.download_button('Download monthly quality report (CSV)', q.to_csv(index_label='date'),
                       'monthly_quality.csv', 'text/csv', key=key)

# Store the confirmed location independently of widget reruns.
# Initialize the default location only once per browser session, not on every interaction.
# STUDY L112: st.session_state is a dictionary-like store scoped to the active browser session.
if 'runoff_location' not in st.session_state:
    # Store Dallas as latitude, longitude and human-readable label.
    # STUDY L114: A tuple stores latitude, longitude and a descriptive label together. This is a
    # starting point, not an assertion of user location.
    st.session_state.runoff_location = (32.78, -96.80, 'Dallas, Texas, USA (default)')

# STUDY L116: Create a small inline SVG marker rather than relying on externally hosted icon fonts.
def map_pin(color):
    """Draw a self-contained map pin without external icon images or fonts."""
    # STUDY L118: DivIcon uses HTML for the pin; icon_size and icon_anchor align its bottom tip with
    # the selected map coordinate.
    return folium.DivIcon(icon_size=(22, 30), icon_anchor=(11, 29),
        class_name='hydro-map-pin', html=f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="30" viewBox="0 0 22 30"><path d="M11 29 C8 23 1 16 1 11 A10 10 0 0 1 21 11 C21 16 14 23 11 29Z" fill="{color}" stroke="white" stroke-width="1.5"/><circle cx="11" cy="11" r="3.5" fill="white"/></svg>')

# STUDY L121: The decorator caches the output for a given query for 3,600 seconds. This avoids
# repeatedly contacting the geocoder on reruns.
@st.cache_data(ttl=3600, show_spinner=False)
# Translate a place name into geographic coordinates using Open-Meteo geocoding.
# STUDY L123: Define a reusable geocoding function; input query is a place name, output is a list of
# matching location dictionaries.
def search_places(query):
    """Search only when requested; no autocomplete requests to the provider."""
    # Send a city search request; limit results to ten and wait at most 15 seconds.
    # STUDY L126: Send the provider a name, maximum result count, language and output format as HTTP
    # query parameters.
    response = retry_get('https://geocoding-api.open-meteo.com/v1/search',
                            params={'name': query, 'count': 10, 'language': 'en', 'format': 'json'}, timeout=15)
    # Report unsuccessful HTTP requests as exceptions.
    # STUDY L129: If an HTTP error occurs, raise it rather than interpreting an error response as a
    # city.
    response.raise_for_status()
    # Extract the matching places, or return an empty list if none exist.
    # STUDY L131: response.json() decodes the response; .get provides a safe empty-list default if
    # results do not exist.
    return response.json().get('results', [])

# Centralize location changes so coordinates, map and analysis refer to the same point.
# STUDY L134: This helper is called by all NASA selection mechanisms so the displayed point and the
# point used by the analysis stay synchronized.
def choose_location(lat, lon, label, preserve_view=False):
    """Update the single source of truth for the map and analysis."""
    # Reject coordinates outside geographic bounds; this does not guarantee a land cell.
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Coordinates are outside valid geographic ranges.')
    # Save numeric coordinates and a display label for subsequent analysis.
    # STUDY L140: float converts coordinates into consistent numeric values. The label stays as
    # human-readable text.
    st.session_state.runoff_location = (float(lat), float(lon), label)
    # Recenter the map for city or manual selection, but preserve the view for map clicks.
    # STUDY L142: preserve_view distinguishes a clicked map point from a deliberate recentering
    # after city/coordinate selection.
    if not preserve_view:
        # Store the map's visible center independently of the chosen point.
        st.session_state.runoff_map_center = (float(lat), float(lon))
        # Store the map zoom level for the next render.
        st.session_state.runoff_map_zoom = 10
    # Remove obsolete state so old results or confirmations are not reused.
    # Remove obsolete state so old results or confirmations are not reused.
    # STUDY L149: pop(key, None) removes an old confirmation if present without raising a KeyError.
    st.session_state.pop('confirmed_location', None)
    # Remove obsolete state so old results or confirmations are not reused.
    st.session_state.pop('runoff_confirmed', None)
    # Synchronize the latitude widget with the chosen point.
    # STUDY L153: The session-state keys are also used by the numeric input widgets below.
    st.session_state['coordinate_lat'] = float(lat)
    # Synchronize the longitude widget with the chosen point.
    st.session_state['coordinate_lon'] = float(lon)

# Build the controls in the collapsible analysis settings panel.
# STUDY L158: The sidebar context places configuration widgets in the left panel rather than the
# main page.
with st.sidebar:
    st.header('Hydrological analysis settings')
    # Choose measured USGS discharge, modeled NASA runoff or user-provided monthly data.
    # STUDY L162: st.radio returns the selected source string; later branches use that exact value
    # to decide which data path to use.
    source = st.radio('Hydrological data source', ['USGS streamflow','NASA GLDAS-2 runoff','Upload CSV'], help='USGS: measured river discharge in the United States. GLDAS: modeled land-surface runoff worldwide where data are available. CSV: your own daily or monthly observations.')
    # Explain geographic coverage directly below the selected data source.
    # STUDY L164: if/elif/else executes only the matching source-specific guidance branch.
    if source == 'USGS streamflow':
        st.caption('United States and supported territories: measured river discharge at available USGS monitoring stations.')
    elif source == 'NASA GLDAS-2 runoff':
        st.caption('Near-global land coverage: modeled surface runoff. No monitoring station is required.')
    else:
        st.caption('Any geographic location: upload your own daily or monthly hydrological data.')
    # Choose the size of the candidate SARIMA search; larger searches require more computation.
    # STUDY L171: The selected mode string controls candidate model search size. Fast is the first
    # default option.
    mode = st.selectbox('Forecasting model selection', ['Fast','Advanced','Original notebook'], help='Fast tests 16 candidate models; Advanced tests 81; Original notebook tests 256 and uses the original fixed seasonal specification. Larger searches require more CPU time.')
    # Set the repeating seasonal cycle in months; original notebook mode fixes it at four.
    # STUDY L173: The conditional expression fixes s=4 for Original notebook mode; otherwise the
    # selectbox returns an integer period from 12, 4 or 6 months.
    season = 4 if mode=='Original notebook' else st.selectbox('Seasonal cycle (months)', [12,4,6], help='Number of months in a repeating cycle: 12 for annual, 6 for semiannual, 4 for a four-month cycle. Original notebook mode fixes this at 4.')
    # Choose how many future monthly values to predict.
    # STUDY L175: Slider arguments are minimum 1, maximum 12, default 6; the return value is an
    # integer forecast horizon.
    horizon = st.slider('Months to forecast',1,12,6, help='Number of future monthly values to predict after the last available complete month.')
    # Reserve recent months for an independent chronological validation.
    # STUDY L177: Reserve the most recent observations by their chronological order, rather than
    # randomly shuffling time data.
    holdout = st.slider('Historical months reserved for testing',3,24,12, help='Number of most recent months withheld from training to evaluate predictions against known observations.')
    # STUDY L178: The percentages range from 50 to 100 in steps of 5, with 90 as the default. Divide
    # by 100 to pass a fraction to daily quality screening.
    coverage = st.slider('Minimum daily coverage per month (%)', 50, 100, 90, 5,
                         help='Applies to daily sources only. Months with fewer valid days are excluded; internal gaps prevent forecasting.') / 100
    # Only online datasets need a user-selected date range.
    # STUDY L181: Only the remote source branches define start and end; later code guards reads of
    # these variables for CSV mode.
    if source != 'Upload CSV':
        # Set the first requested historical date.
        # STUDY L183: date(2003,1,1) creates the initial start-date default; selecting the widget
        # returns a date object.
        start = st.date_input('Historical record start date',date(2003,1,1), help='First requested historical date. Prefer the first day of a month.')
        # Set the last requested historical date, with a source-specific default.
        # STUDY L185: NASA starts with the original notebook's end date; USGS starts with the
        # current date. Availability is verified during retrieval.
        end = st.date_input('Historical record end date',date(2024,10,31) if source.startswith('NASA') else date.today(), help='Last requested historical date. Partial boundary months are excluded; data availability depends on the source.')
    # Show or process settings for measured river discharge.
    # STUDY L187: startswith performs a prefix check against the source label, making the
    # USGS-specific guidance explicit.
    if source.startswith('USGS'):
        # Keep the gauge identifier as text to preserve leading zeros.
        st.caption('Choose a monitoring station in the main panel.')
        st.markdown('[Find a USGS monitoring station](https://waterdata.usgs.gov/)')
    # Show or process settings for modeled surface runoff.
    elif source.startswith('NASA'):
        st.caption('Choose and confirm the runoff location in the main panel.')
    else:
        # STUDY L195: A Boolean checkbox lets the user substitute the archived sample instead of
        # uploading a file.
        use_sample = st.checkbox('Use real USGS sample (2015 to 2024)', value=False,
                                 help='Archived daily mean discharge at the Trinity River at Dallas, Texas, station 08057000.')
        if use_sample:
            # STUDY L198: Specify the sample's known sampling frequency and physical unit rather
            # than asking the user to enter them.
            frequency = 'Daily observations'
            unit_csv = 'ft³/s'
            # STUDY L200: Set upload to None because the sample is already available from disk.
            upload = None
            st.caption('Trinity River at Dallas, 3,653 daily records, 2015 to 2024.')
        else:
            # STUDY L203: For personal CSV files, radio selects whether each record represents a
            # month or a day. The analysis dispatch uses this exact choice.
            frequency = st.radio('CSV input frequency', ['Monthly observations', 'Daily observations'])
            # STUDY L204: The file uploader returns a file-like object or None if nothing has been
            # chosen. The extension filter is not a guarantee of valid numeric data.
            upload = st.file_uploader('CSV with date and observed columns', type='csv',
                                      help='Use one nonnegative numeric observation per calendar day or month, matching the selected frequency. Dates: YYYY-MM-DD.')
            # STUDY L206: Store the user's chosen unit string verbatim; the program does not infer
            # or convert user CSV units.
            unit_csv = st.text_input('Measurement unit', 'User-defined units', help='For example, m³/s.')
        # STUDY L207: read_bytes loads the archived CSV as bytes for downloading; the project must
        # keep the sample file.
        st.download_button('Download real daily CSV example', USGS_SAMPLE.read_bytes(), USGS_SAMPLE.name, 'text/csv')
    # A button click triggers the retrieval, validation and forecasting workflow.
    # STUDY L209: A Streamlit button returns True for its triggering rerun; the same analysis
    # routine handles both sidebar and main buttons.
    sidebar_run = st.button('Run hydrological analysis', key='sidebar_run', type='primary', help='Retrieve data, select a model, evaluate withheld months and generate future forecasts.')

# Explain the fixed four-month seasonal period used by this mode.
# STUDY L212: Show a short note only for the Original notebook's fixed four-month period.
if mode=='Original notebook':
    st.sidebar.caption('Original seasonal period: 4 months. Selection uses training data only, unlike the full-history notebook search.')
# Station selection uses real gauge identifiers, not arbitrary map coordinates.
# STUDY L215: USGS selection must identify a monitoring station, unlike modeled NASA grid data
# selected by geographic coordinates.
if source.startswith('USGS'):
    st.subheader('Study location · USGS monitoring station')
    # STUDY L217: The method string controls whether to show a numeric station field, city search,
    # or map area selection.
    method = st.radio('Station selection method', ['Enter station ID', 'Search by city', 'Select station on map'], horizontal=True)
    # Invalidate station searches whenever the selection method changes.
    # STUDY L219: Clear stale station-search and widget state when the user changes the search
    # context.
    def clear_station_search():
        # STUDY L220: Iterate through known search-specific keys; pop with a default avoids errors
        # when a key does not exist.
        for key in ('gauges', 'usgs_search_center', 'selected_site', 'checked_station', 'last_gauge_click', 'usgs_station_notice', 'usgs_station_view'):
            st.session_state.pop(key, None)
        # STUDY L222: Increment the revision integer; the map/list widget keys below incorporate it
        # so a new search receives fresh UI state.
        st.session_state.usgs_search_revision = st.session_state.get('usgs_search_revision', 0) + 1
    # STUDY L223: Compare the current method with the method used on the previous run.
    if st.session_state.get('usgs_method') != method:
        # STUDY L224: Discard old search choices instead of accidentally reusing stations from the
        # previous method.
        clear_station_search()
        # STUDY L225: Clear old city matches too.
        st.session_state.pop('usgs_places', None)
        # STUDY L226: Remember the current method for the next rerun.
        st.session_state.usgs_method = method
    # STUDY L227: Use the stored station selection when available. The direct-ID mode starts with
    # 08062500 as an example, not as a numeric integer.
    site = st.session_state.get('selected_site', '08062500' if method == 'Enter station ID' else '')
    if method == 'Enter station ID':
        # STUDY L229: text_input returns a string; strip removes outer spaces while preserving
        # leading zeros.
        site = st.text_input('USGS station ID', site).strip()
    else:
        # Search around a city or a user-selected map center; limit the geographic query.
        # STUDY L232: Start with a default assumption of supported geographic coverage; a successful
        # city search may change this flag.
        unsupported_country = False
        if method == 'Search by city':
            # STUDY L234: Read the current city query from the widget.
            city = st.text_input('City or place', 'Dallas')
            # Never retain stations or city matches from a different query.
            # STUDY L236: If the query changed, prior matches and stations belong to a different
            # location.
            if st.session_state.get('usgs_city_query') != city.strip():
                clear_station_search()
                # STUDY L238: Reset the prior match list to an empty list.
                st.session_state.usgs_places = []
                # STUDY L239: Store the standardized text to detect later changes.
                st.session_state.usgs_city_query = city.strip()
                # STUDY L240: False means the new text has not been searched yet.
                st.session_state.usgs_city_searched = False
            # STUDY L241: The request is made only when this search button is pressed, not on every
            # keystroke.
            if st.button('Find matching cities'):
                clear_station_search()
                # STUDY L243: Clear previous matches before making a new request.
                st.session_state.usgs_places = []
                # STUDY L244: Track that a search was attempted, so an empty result can be
                # distinguished from an unsearched query.
                st.session_state.usgs_city_searched = True
                # STUDY L245: Handle provider failures without terminating the page.
                try:
                    with st.spinner('Searching for city...', show_time=True):
                        # STUDY L247: Only queries with at least two characters are submitted. The
                        # spinner communicates wait time.
                        st.session_state.usgs_places = search_places(city.strip()) if len(city.strip()) >= 2 else []
                # STUDY L248: Display the caught exception to the user; otherwise retain the
                # matches.
                except Exception as exc: st.error(str(exc))
            # STUDY L249: Warn only after a completed search has produced no city matches.
            if st.session_state.get('usgs_city_searched') and not st.session_state.get('usgs_places'):
                st.warning('No matching city found. Please enter a valid city or place name, or try again.')
            # STUDY L251: Read the current city result list from the session, defaulting to empty.
            places = st.session_state.get('usgs_places', [])
            if places:
                # STUDY L253: selectbox stores the selected dictionary; format_func changes the
                # visible label, not the underlying place object. It combines name, region and
                # country.
                place = st.selectbox('Matching city', places, format_func=lambda x: ', '.join(str(x.get(k,'')) for k in ['name','admin1','country']))
                # STUDY L254: Extract the selected city's latitude/longitude as the search center,
                # not a stream gauge itself.
                center = (place['latitude'], place['longitude'])
                # Do not query the USGS network for cities outside its usual coverage.
                # STUDY L256: Normalize the country-code string to uppercase.
                country_code = str(place.get('country_code', '')).upper()
                # STUDY L257: The allowlist is a USGS search restriction by the app. It includes the
                # United States and supported territories; empty country codes are not automatically
                # rejected.
                unsupported_country = bool(country_code and country_code not in {'US','PR','VI','GU','AS','MP','UM'})
            # STUDY L258: Without matches, there is no valid center to query.
            else: center = None
        # STUDY L259: In the alternative map-selection branch, the user supplies a geographic search
        # center.
        else:
            # Click the overview map to define a search area, then retrieve real gauges.
            # STUDY L261: Resume the previously clicked center, defaulting to the Dallas
            # coordinates.
            center = st.session_state.get('usgs_center', (32.78,-96.80))
            st.caption('Click an area on this map to set the search center. Nearby monitoring stations will appear on the station map below.')
            # STUDY L263: Create the overview map at zoom 7; its gray marker is a search center
            # rather than a selected observation station.
            overview = folium.Map(location=center, zoom_start=7, tiles='OpenStreetMap')
            folium.Marker(center, icon=map_pin('#666666'), tooltip='Search center (not a monitoring station)').add_to(overview)
            # STUDY L265: Ask the map component to return only the last clicked point. The key
            # incorporates the current center.
            event = st_folium(overview, key='usgs_area_' + str(center), height=300, returned_objects=['last_clicked'])
            # STUDY L266: Read last_clicked from the returned dictionary.
            click = event.get('last_clicked')
            # STUDY L267: Only a click with coordinates can change the center.
            if click:
                # STUDY L268: Folium returns longitude under lng; a Python tuple stores latitude
                # first.
                new_center = (click['lat'], click['lng'])
                # STUDY L269: Ignore identical clicks to avoid unnecessary reruns.
                if new_center != center:
                    # STUDY L270: Persist the new center.
                    st.session_state.usgs_center = new_center
                    # STUDY L271: st.rerun immediately restarts the script to rebuild the map and
                    # search controls.
                    st.rerun()
            # STUDY L272: Display the center coordinates rounded to four decimal places; this does
            # not change the underlying stored values.
            st.caption(f'Search center: {center[0]:.4f}, {center[1]:.4f}')
        # STUDY L273: A changed center invalidates earlier station search results.
        if st.session_state.get('usgs_search_center') != center:
            clear_station_search()
            # STUDY L275: Save its current value as the identity of this search.
            st.session_state.usgs_search_center = center
        # STUDY L276: A reusable explanation suggests alternate sources if the selected area has no
        # accessible USGS streamflow stations.
        alternative = 'Select NASA GLDAS-2 runoff for modeled land runoff, or upload a daily or monthly CSV of local streamflow observations.'
        # STUDY L277: Warn about unsupported countries identified through geocoding.
        if unsupported_country:
            st.warning('USGS streamflow station search is not supported for this country. ' + alternative)
        # STUDY L279: Disable the station-search button until a valid supported center exists.
        search_requested = st.button('Find nearby streamflow stations', disabled=center is None or unsupported_country)
        # Automatically discover stations on first opening map mode and after changing its search center.
        # STUDY L281: Map mode performs an initial discovery automatically when the session has no
        # gauges result for the current search.
        auto_search = method == 'Select station on map' and 'gauges' not in st.session_state
        # STUDY L282: Run the lookup either by explicit request or by initial map-mode discovery.
        if search_requested or auto_search:
            clear_station_search()
            # STUDY L284: Restore the center for this freshly cleared search.
            st.session_state.usgs_search_center = center
            # STUDY L285: Separate network or service exceptions from successful empty responses.
            try:
                with st.spinner('Finding nearby monitoring stations...', show_time=True):
                    # STUDY L287: The * operator unpacks (latitude, longitude) into the
                    # nearby_stations function arguments.
                    st.session_state.gauges = nearby_stations(*center)
                # STUDY L288: An empty station list means no matching stations were found in the
                # search area.
                if not st.session_state.gauges:
                    st.session_state.usgs_station_notice = 'No USGS streamflow stations found in this search area. Try another location. ' + alternative
            # STUDY L290: Handle an HTTPError separately if one reaches this caller; 404 differs
            # from a transient service failure.
            except requests.exceptions.HTTPError as exc:
                # STUDY L291: Do not keep earlier stations after a failed lookup.
                st.session_state.gauges = []
                # STUDY L292: Check that an HTTP response exists before reading its status code.
                if exc.response is not None and exc.response.status_code == 404:
                    st.session_state.usgs_station_notice = 'No USGS streamflow stations were returned for this area. ' + alternative
                else:
                    st.session_state.usgs_station_notice = 'USGS station search is temporarily unavailable. Please try again later.'
            # STUDY L296: Catch other lookup failures, clear results and show a generic retry
            # message.
            except Exception:
                st.session_state.gauges = []
                st.session_state.usgs_station_notice = 'Unable to retrieve USGS stations. Please try again later.'
        # STUDY L299: Show the stored search notice unless a separate country warning is active.
        if st.session_state.get('usgs_station_notice') and not unsupported_country:
            st.warning(st.session_state.usgs_station_notice)
        # STUDY L301: Only retrieve stored gauges when a valid supported center still exists.
        gauges = st.session_state.get('gauges', []) if center is not None and not unsupported_country else []
        # STUDY L302: Read the previously selected gauge identifier.
        site = st.session_state.get('selected_site', '')
        # STUDY L303: Do not accept a selected ID belonging to an old or different result list.
        if site not in [g['id'] for g in gauges]:
            site = ''
        # STUDY L305: Only draw pins and selector when there are actual station records.
        if gauges:
            # Match marker clicks by coordinates or the complete station tooltip.
            # STUDY L307: A list comprehension extracts all station IDs.
            ids = [g['id'] for g in gauges]
            # STUDY L308: A dictionary comprehension maps station IDs to complete gauge records for
            # quick access.
            lookup = {g['id']: g for g in gauges}
            # STUDY L309: Build escaped display labels from actual names and IDs. The marker tooltip
            # is used to identify clicks.
            labels = {g['id']: escape(str(g['name'])) + ' (' + g['id'] + ')' for g in gauges}
            # STUDY L310: Use a search revision to keep each result map distinct from earlier
            # searches.
            base_key = 'usgs_gauges_' + str(st.session_state.get('usgs_search_revision', 0))
            # STUDY L311: Generate a matching key for the station dropdown.
            choice_key = 'gauge_choice_' + base_key
            # Rebuild the map when selection changes so the red icon is actually rendered.
            # STUDY L313: Include the current selected station in the map key so selecting it causes
            # a marker-color refresh.
            map_key = base_key + '_' + (site or 'none')
            # STUDY L314: Fetch stored viewport information (center and zoom), if available.
            view = st.session_state.get('usgs_station_view', {})
            # STUDY L315: Rebuild the map using stored center/zoom or fall back to sensible
            # defaults.
            gm = folium.Map(location=view.get('center', center), zoom_start=view.get('zoom', 9), tiles='OpenStreetMap')
            # STUDY L316: Loop through the returned monitoring stations.
            for g in gauges:
                # STUDY L317: The conditional chooses red for the selected ID and blue for all
                # others.
                color = '#d62728' if g['id'] == site else '#1769aa'
                # STUDY L318: Add a marker at the actual station coordinates, with a clickable popup
                # and tooltip; a higher z-index gives the selected pin visual priority.
                folium.Marker([g['lat'], g['lon']], icon=map_pin(color),
                              tooltip=labels[g['id']], popup=folium.Popup(labels[g['id']]),
                              z_index_offset=1000 if g['id'] == site else 0).add_to(gm)
            st.caption('Blue pins: available stations. Red pin: selected station. Click a pin or choose a station from the list below.')
            # STUDY L322: The map component returns the clicked object tooltip, coordinates, map
            # center and zoom; use an empty dictionary if no event exists.
            event = st_folium(gm, key=map_key, height=420, use_container_width=True,
                              returned_objects=['last_object_clicked_tooltip', 'last_object_clicked', 'center', 'zoom']) or {}
            # STUDY L324: First try matching the clicked marker's full tooltip.
            clicked_label = event.get('last_object_clicked_tooltip')
            # STUDY L325: next returns the first matching station ID or None when no tooltip match
            # exists.
            clicked = next((i for i in ids if labels[i] == clicked_label or i == clicked_label), None)
            # STUDY L326: The coordinate fallback handles cases when the map component does not
            # return a usable tooltip.
            point = event.get('last_object_clicked')
            if clicked is None and point:
                # STUDY L328: min chooses the closest gauge by squared coordinate difference; this
                # is for marker matching, not hydrological distance analysis.
                nearest = min(gauges, key=lambda g: (g['lat']-point['lat'])**2 + (g['lon']-point['lng'])**2)
                # STUDY L329: The small tolerance requires the click to be practically at the marker
                # location, rather than merely near a gauge.
                if abs(nearest['lat']-point['lat']) < 0.00001 and abs(nearest['lon']-point['lng']) < 0.00001:
                    clicked = nearest['id']
            # STUDY L331: Apply the click only if it is a known ID and differs from the current
            # selected station.
            if clicked in ids and clicked != site:
                # Preserve the current map view and synchronize the list before rerendering.
                # STUDY L333: Retrieve the event's viewport center.
                c = event.get('center')
                # STUDY L334: Check that the center is a complete coordinate dictionary before
                # persisting it.
                if isinstance(c, dict) and 'lat' in c and 'lng' in c:
                    # STUDY L335: Save both visible center and zoom, falling back to zoom 9 if
                    # omitted.
                    st.session_state.usgs_station_view = {'center': [c['lat'], c['lng']], 'zoom': event.get('zoom') or 9}
                # STUDY L336: Synchronize the dropdown widget with the clicked ID.
                st.session_state[choice_key] = clicked
                # STUDY L337: Persist the chosen station identifier for the next render.
                st.session_state.selected_site = clicked
                # STUDY L338: Store the complete station record in the session to show available
                # metadata.
                st.session_state.checked_station = lookup[clicked]
                # STUDY L339: Restart the script so the selected marker and dropdown update
                # together.
                st.rerun()
            # STUDY L340: Let the user choose a station from its ID list too. The current station's
            # index is used if present; otherwise the initial selection is empty.
            selected = st.selectbox('Available stations', ids, index=ids.index(site) if site in ids else None,
                                    placeholder='Choose a monitoring station', key=choice_key,
                                    # STUDY L342: format_func presents readable station names even
                                    # though the selectbox returns only the ID.
                                    format_func=lambda x: lookup[x]['name'] + ' (' + x + ')')
            # STUDY L343: A separate button explicitly applies the list selection; do not enable it
            # without a chosen ID.
            if st.button('Use selected station', disabled=selected is None):
                # STUDY L344: Save both ID and metadata and rerun to synchronize the map.
                st.session_state.selected_site = selected
                st.session_state.checked_station = lookup[selected]
                st.rerun()
        # STUDY L347: With no available gauges, show a concise instruction instead of an empty map.
        else: st.caption('No station pins to display. Choose another search area or retry the station search.')
    # STUDY L348: Save the resulting station ID, regardless of the method used above.
    st.session_state.selected_site = site
    # Retrieve full station metadata automatically, once per selected station per session.
    # STUDY L350: Without an ID, the detail panel cannot issue a valid station query.
    if not site:
        st.caption('No station selected. Choose a valid station before running analysis.')
    else:
        # STUDY L353: Cache the metadata retrieval for one hour; subsequent app reruns for the same
        # ID can reuse the response.
        @st.cache_data(ttl=3600, show_spinner=False)
        # STUDY L354: Wrapper returning official metadata from hydrology.py/usgs_api.py.
        def cached_station_details(station_id):
            return station_metadata(station_id)

        # STUDY L357: Start with previously checked station data, if present, as a fallback.
        checked = st.session_state.get('checked_station', {})
        # STUDY L358: Try to retrieve the full record and handle exceptions gracefully.
        try:
            with st.spinner('Retrieving USGS station details...', show_time=True):
                # STUDY L360: Call the cached function so repeat renders do not necessarily send new
                # requests.
                checked = cached_station_details(site)
            # STUDY L361: Save the retrieved record in the session for later use.
            st.session_state.checked_station = checked
        # STUDY L362: Report unavailable details without guessing them or crashing the location
        # interface.
        except Exception:
            st.warning('Full station details could not be retrieved. Check the station ID or try again later.')
        # STUDY L364: Only display metadata if its ID matches the actual current selection.
        if checked.get('id') == site:
            # STUDY L365: Show station name, ID and geographic coordinates drawn from the selected
            # record.
            st.write(f"**Selected station:** {checked['name']} ({site})")
            st.write(f"Latitude: {checked['lat']:.5f}° | Longitude: {checked['lon']:.5f}°")
            # Show optional fields without inventing values or implying continuous records.
            # STUDY L368: Place additional drainage area, altitude, datum, HUC and catalog period
            # information in a compact panel.
            with st.expander('Station details', expanded=False):
                # STUDY L369: Helper: convert optional metadata into readable text with an optional
                # unit.
                def available(key, unit=''):
                    # STUDY L370: Get the metadata by key (None when absent).
                    value = checked.get(key)
                    # STUDY L371: Check both missingness and nonempty text. Return Not available
                    # instead of inventing missing station characteristics.
                    return f'{value}{unit}' if pd.notna(value) and str(value).strip() else 'Not available'
                # STUDY L372: The following write calls describe the data provider, variable, units
                # and optional metadata.
                st.write('**Data provider:** USGS')
                st.write('**Variable requested:** Daily mean river discharge (00060), aggregated monthly')
                st.write('**Measurement unit:** ft³/s')
                st.write('**Drainage area:** ' + available('drain_area_va', ' mi²'))
                st.write('**Station elevation:** ' + available('alt_va', ' ft'))
                st.write('**Elevation datum:** ' + available('alt_datum_cd'))
                st.write('**Hydrologic unit code:** ' + available('huc_cd'))
                # STUDY L379: The first/last catalog dates are availability bounds, not a guarantee
                # of continuous daily data.
                st.write('**First cataloged daily mean discharge date:** ' + available('record_start'))
                st.write('**Last cataloged daily mean discharge date:** ' + available('record_end'))
                st.caption('Catalog dates do not guarantee continuous observations or current monitoring status.')
        # STUDY L382: Build the official station information link only when the ID consists of
        # digits.
        st.markdown(f'[Official USGS station information](https://waterdata.usgs.gov/monitoring-location/{site}/)' if site.isdigit() else 'Enter a numeric USGS station ID.')

# Show the geographic selection panel only for NASA runoff.
# STUDY L385: NASA source selection enables a geographic point (not a river monitoring station).
if source.startswith('NASA'):
    # Apply a queued map selection before constructing the coordinate widgets.
    # STUDY L387: Check whether a map coordinate update has been queued before creating keyed input
    # widgets.
    if 'pending_map_location' in st.session_state:
        # Unpack the saved location into the shared location-update function.
        # STUDY L389: pop returns the saved tuple while removing it; * unpacks its coordinates and
        # label into choose_location.
        choose_location(*st.session_state.pop('pending_map_location'))
    st.subheader('Study location · NASA GLDAS-2')
    # Explain the international coverage and limitations before location selection.
    # STUDY L392: The explanatory text emphasizes the land coverage restriction and the meaning of
    # the selected point.
    st.info('NASA GLDAS-2 provides modeled surface runoff across near-global land areas. Select a location in any country within the dataset coverage. No monitoring station is required. Oceans and masked or unavailable grid cells cannot be analyzed.')
    st.markdown('[NASA GLDAS-2.2 dataset information](https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D)')
    st.write('Search for a city, click the map, or enter coordinates. The red marker identifies the selected GLDAS grid-cell location, not a flood or monitoring station.')
    # Offer city search, map selection or manual coordinates.
    # STUDY L396: Return one of three location methods; manual fields and map interaction are
    # enabled only when appropriate.
    method = st.radio('Location selection method', ['Search by city','Select on map','Enter coordinates manually'], horizontal=True, help='Search by city name and choose the matching country/region, click a point on the map, or enter decimal degrees.')
    # Display the city-search controls only in city mode.
    if method == 'Search by city':
        # Group the query and submit button so typing does not trigger network requests.
        # STUDY L400: A form batches text changes until submit is pressed, unlike a standalone text
        # widget.
        with st.form('place_search'):
            # Collect a city or place name from the user.
            # STUDY L402: Capture the submitted city or place name; placeholder is a hint, not a
            # default value.
            query = st.text_input('City or place name', placeholder='Dallas', help='Enter a city name, then select the matching region and country from the results.')
            # Submit the city search explicitly.
            search = st.form_submit_button('Search')
        # Perform the network request only after the Search button is pressed.
        # STUDY L406: The submit button is True for the triggering rerun.
        if search:
            # Handle errors from this operation without crashing the interface.
            try:
                # Save matching locations; ignore queries shorter than two characters.
                with st.spinner('Searching for city...', show_time=True):
                    # STUDY L411: Cache/store the resulting city matches; short query strings
                    # produce an empty list rather than a network call.
                    st.session_state.place_results = search_places(query.strip()) if len(query.strip()) >= 2 else []
                if not st.session_state.place_results: st.warning('No matches. Try another city name or use the map.')
            # STUDY L413: If a geocoding request fails, reset search results and provide the
            # map/manual alternative.
            except requests.RequestException:
                st.session_state.place_results = []
                st.error('Location search unavailable. Use the map or manual coordinates.')
        # Retrieve saved search results across page reruns.
        # STUDY L417: Retrieve saved matches from the session even after a widget rerun.
        places = st.session_state.get('place_results', [])
        # Only display the selection list when matches exist.
        if places:
            # Build a readable label with city, region, country and coordinates.
            # STUDY L421: Helper: turn the selected result index into a readable city, region,
            # country and coordinate label.
            def place_label(i):
                # Retrieve the selected result from the list by its index.
                p = places[i]
                # Combine available administrative names and rounded coordinates.
                # STUDY L425: The generator includes only populated administrative fields, then
                # appends coordinates with four decimal places.
                return ', '.join(str(p[k]) for k in ('name','admin1','country') if p.get(k)) + f" ({p['latitude']:.4f}, {p['longitude']:.4f})"
            # Let the user disambiguate cities with the same name.
            # STUDY L427: range(len(places)) supplies result indices. format_func translates each
            # index for display.
            selected = st.selectbox('Matching locations', range(len(places)), format_func=place_label, help='Check the region and country before selecting.')
            # Apply the chosen city only after explicit confirmation of the search result.
            if st.button('Use selected location'):
                # Read the chosen city's coordinates and update shared location state.
                # STUDY L431: The selected result dictionary supplies the authoritative latitude and
                # longitude, then choose_location updates all related state.
                p = places[selected]; choose_location(p['latitude'], p['longitude'], place_label(selected))
    # Keep coordinates visible for every selection method. Search and map
    # selections synchronize these widgets before they are rendered.
    # Initialize the coordinate widgets from the current selected location.
    # STUDY L435: Initialize coordinate field values only if the keys are not already stored.
    if 'coordinate_lat' not in st.session_state:
        # STUDY L436: Index 0 of the tuple is latitude and index 1 is longitude.
        st.session_state.coordinate_lat = st.session_state.runoff_location[0]
        st.session_state.coordinate_lon = st.session_state.runoff_location[1]

    # Run this callback when a manual coordinate field changes.
    # STUDY L440: This callback runs before the next full page render when a manual field changes,
    # rather than during map display.
    def coordinates_changed():
        """Apply a valid manual edit before the next page render."""
        # Use both current widget values to update the selected point.
        # STUDY L443: Read both saved coordinates and pass them with a label to the shared update
        # helper.
        choose_location(st.session_state.coordinate_lat,
                        st.session_state.coordinate_lon,
                        'Manually selected location')

    st.markdown('**Geographic coordinates**')
    # Place latitude and longitude side by side.
    # STUDY L449: Create two independent containers so the widgets are displayed side by side.
    left, right = st.columns(2)
    # Accept latitude between -90 and 90; editing is enabled only in manual mode.
    # STUDY L451: Create a bounded decimal latitude input. The key binds it to session state;
    # on_change invokes the callback.
    left.number_input('Latitude (°)', min_value=-90.0, max_value=90.0,
                      step=0.00001, format='%.5f', key='coordinate_lat',
                      on_change=coordinates_changed, disabled=method != 'Enter coordinates manually',
                      help='Position north or south of the equator. Negative means south.')
    # Accept longitude between -180 and 180; editing is enabled only in manual mode.
    # STUDY L456: Create the matching longitude input, enabled only when manual coordinate mode is
    # selected.
    right.number_input('Longitude (°)', min_value=-180.0, max_value=180.0,
                       step=0.00001, format='%.5f', key='coordinate_lon',
                       on_change=coordinates_changed, disabled=method != 'Enter coordinates manually',
                       help='Position east or west of the prime meridian. Negative means west.')
    st.caption('Enter latitude from −90 to 90 and longitude from −180 to 180. Use negative values for south and west.')
    # Read the current authoritative location for map display and data retrieval.
    # STUDY L462: Tuple unpacking reads the chosen latitude, longitude and label from the one
    # authoritative stored location.
    lat, lon, label = st.session_state.runoff_location
    # Keep the viewport independent of the selected point.
    # Restore the visible map center, defaulting to the selected location.
    # STUDY L465: Use the selected point as the default visible center, but preserve a saved view
    # when available.
    view_center = st.session_state.get('runoff_map_center', (lat, lon))
    # Restore the current zoom level or use the default.
    # STUDY L467: Use a stored zoom value or ten as the default.
    view_zoom = st.session_state.get('runoff_map_zoom', 10)
    # Create an OpenStreetMap basemap without the previous CARTO tile dependency.
    # STUDY L469: Construct the base map. It will be rendered with the stored viewport in
    # interactive mode.
    m = folium.Map(location=[lat, lon], zoom_start=10, tiles='OpenStreetMap')
    # Keep the selected pin in a separate map layer for dynamic updates.
    # STUDY L471: A FeatureGroup separates the pin from the basemap, so the selected point can
    # update without rebuilding every layer.
    marker_layer = folium.FeatureGroup(name='Selected location')
    # Draw a red pin and show its coordinates on hover.
    folium.Marker([lat, lon], icon=map_pin('#d62728'), tooltip=f'Selected location: {lat:.5f}, {lon:.5f}').add_to(marker_layer)
    # Enable click events only in interactive map-selection mode.
    # STUDY L475: Only permit selecting geographic coordinates by map events when Select on map is
    # active.
    if method == 'Select on map':
        st.info('Click or tap anywhere on the map to select a location. The red pin and coordinates update automatically while the map keeps its current view.')
        # Handle the map component's event before the next Streamlit render.
        # STUDY L478: The callback receives its event indirectly via the map component's
        # session-state key.
        def map_clicked():
            # Read the map component's saved event data.
            # STUDY L480: Read the most recent event dictionary; or {} replaces None or another
            # false-like value.
            event = st.session_state.get('runoff_interactive_map', {}) or {}
            # Retrieve the current visible map center, if supplied.
            center = event.get('center')
            # Check that the event includes both coordinates before saving the viewport.
            # STUDY L484: Check that the map event really includes latitude and longitude in its
            # visible center.
            if isinstance(center, dict) and 'lat' in center and 'lng' in center:
                # Store the map's visible center independently of the chosen point.
                # STUDY L486: Preserve the viewport independently of the location chosen for Earth
                # Engine retrieval.
                st.session_state.runoff_map_center = (float(center['lat']), float(center['lng']))
            # Save zoom only when the component supplies a value.
            # STUDY L488: Only update the zoom value if one arrived from the browser.
            if event.get('zoom') is not None:
                # Store the map zoom level for the next render.
                st.session_state.runoff_map_zoom = int(event['zoom'])
            # Retrieve the most recent point clicked on the map.
            # STUDY L492: last_clicked represents the most recent clicked point, which may differ
            # from the visible map center.
            clicked = event.get('last_clicked')
            # Ignore events that contain no clicked point.
            if clicked:
                # Convert the clicked coordinates to numeric latitude and longitude.
                # STUDY L496: Normalize the click to a numeric (latitude, longitude) tuple.
                point = (float(clicked['lat']), float(clicked['lng']))
                # Avoid reprocessing an identical stored click event.
                # STUDY L498: Compare with the previous saved point so the same component event is
                # not processed more than once.
                if point != st.session_state.get('last_map_click'):
                    # Remember the click so later reruns do not repeat it.
                    st.session_state.last_map_click = point
                    # Update the selected point without deliberately recentering the viewport.
                    # STUDY L502: preserve_view=True updates the selected point and invalidates
                    # confirmation without explicitly resetting the pan/zoom position.
                    choose_location(*point, 'Map-selected location', preserve_view=True)
        # Render the interactive map and request click, center and zoom events.
        # STUDY L504: Bind the map to a stable session key and request click/center/zoom events. The
        # marker layer, viewport and callback keep the selected location synchronized.
        st_folium(m, key='runoff_interactive_map', use_container_width=True,
                  height=420, returned_objects=['last_clicked', 'center', 'zoom'],
                  feature_group_to_add=marker_layer, center=view_center, zoom=view_zoom,
                  on_change=map_clicked)
    # STUDY L508: When city or manual mode is selected, the map is only a preview.
    else:
        # Attach the pin to the preview map when click selection is disabled.
        marker_layer.add_to(m)
        # Render a preview map without returning click events to Python.
        # STUDY L512: Render the preview with no returned interaction fields. Incorporate
        # coordinates into the key so updated locations render correctly.
        st_folium(m, key=f'preview_{lat}_{lon}', use_container_width=True, height=420, returned_objects=[])
    # STUDY L513: Display the selected location label saved by choose_location.
    st.markdown(f'**Selected location:** {label}')
    st.write(f'Latitude: {lat:.5f}° | Longitude: {lon:.5f}°')
    # STUDY L515: Five decimal places in the widget are input precision, not GLDAS grid resolution.
    st.caption('GLDAS represents modeled runoff on a 0.25-degree grid. Check the marker carefully; ocean or unavailable cells cannot be analyzed.')
    # Require the user to verify the chosen NASA location before retrieving data.
    # STUDY L517: The user must confirm the active point before the NASA branch reads private
    # credentials or sends its data request.
    confirmed = st.checkbox('I confirm this is the intended analysis location', key='runoff_confirmed', help='Verify the map and coordinates before running analysis.')
# Both buttons feed the same analysis block; no duplicate model execution.
# STUDY L519: CSV needs no geographic station or NASA point, so show input guidance instead.
if source == 'Upload CSV':
    st.subheader('CSV data input')
    st.caption('Select the observation frequency, upload a CSV with date and observed columns, and specify the measurement unit. Daily values are averaged by calendar month.')
    # STUDY L522: The built-in sample is marked separately from a user-uploaded file.
    if use_sample:
        st.info('Real archived USGS sample: Trinity River at Dallas, TX (08057000), January 2015 to December 2024.')
    # STUDY L524: If there is an uploaded file object, display its real filename.
    if upload is not None:
        st.write(f'Selected file: {upload.name}')
# STUDY L526: Short-circuit and avoids reading end for CSV. For online data, warn when the last
# requested date is partial or current/future.
if source != 'Upload CSV' and (end.day != pd.Timestamp(end).days_in_month or end >= date.today()):
    st.caption('The requested end date includes a partial or unfinished month; the final month is excluded by the existing analysis workflow.')
st.caption('Review the sidebar settings and selected input before running. Fast mode is recommended for an initial analysis.')
# STUDY L529: Use a separate key for the main analysis button to avoid duplicate Streamlit widget
# IDs.
main_run = st.button('Run hydrological analysis', key='main_run', type='primary')
# STUDY L530: Logical or combines the two buttons into a single run flag; having two controls does
# not mean two model fits.
run = sidebar_run or main_run
# Execute the scientific workflow only when either analysis button is pressed.
# STUDY L532: The expensive scientific pipeline executes only on a rerun caused by clicking one of
# the Run buttons.
if run:
    # STUDY L533: Start a monotonic elapsed-time stopwatch for the entire analysis.
    started = perf_counter()
    # STUDY L534: Clear the previous quality attempt, but not the previous successful analysis
    # result.
    st.session_state.pop('latest_quality_attempt', None)
    # STUDY L535: A status container communicates a long-running operation and can later be marked
    # complete or error.
    status = st.status('Hydrological analysis in progress', expanded=True)
    # STUDY L536: Create its progress bar initially at fraction 0.
    bar = status.progress(0.0, text='Preparing observations')
    # STUDY L537: Define a progress callback that updates both the bar fraction and a human-readable
    # elapsed time.
    def stage(fraction, message):
        # STUDY L538: The inner function captures started and bar from the outer scope; each call
        # displays the elapsed seconds since run started.
        bar.progress(fraction, text=f'{message} | Elapsed: {perf_counter()-started:.1f} s')
    # Remove obsolete state so old results or confirmations are not reused.
    # Handle errors from this operation without crashing the interface.
    # STUDY L541: A try block wraps the complete workflow; an error is displayed in the except
    # branch rather than leaving an unhandled page exception.
    try:
        # Display a busy indicator while retrieving and checking observations.
        with st.spinner('Retrieving and checking observations...', show_time=True):
            # Only online datasets need a user-selected date range.
            # STUDY L545: The historical request needs a valid interval. This conditional applies
            # online only, where start/end exist.
            if source != 'Upload CSV' and start>=end: raise ValueError('Historical record end date must follow start date.')
            # Retrieve daily records first, retaining information about missing days.
            # STUDY L547: USGS route: obtain measured daily mean discharge and station metadata
            # before transforming values.
            if source.startswith('USGS'):
                # STUDY L548: A station identifier is mandatory.
                if not site or not site.isdigit(): raise ValueError('Enter or choose a numeric USGS station ID before running analysis.')
                # STUDY L549: Make a fresh dictionary copy of cached metadata to avoid modifying the
                # cached object itself.
                meta = dict(cached_station_details(site))
                # STUDY L550: Unpack the daily Series and observation-series provenance returned by
                # the API adapter.
                daily, series_meta = usgs_daily(site, start, end)
                # STUDY L551: Combine station and series metadata into one export dictionary.
                meta.update(series_meta)
                # STUDY L552: Set the discharge unit; the API adapter checks reported units, so this
                # is not an arbitrary CSV label.
                unit = 'ft³/s'
                # STUDY L553: Give this run a human-readable station identity.
                location = f"{meta['name']} ({site})"
                # STUDY L554: The source data are daily prior to calendar aggregation.
                input_frequency = 'Daily observations'
                # STUDY L555: monthly_quality uses the requested interval and coverage fraction,
                # returning a monthly Series including missing values and a separate report.
                y_all, qc = monthly_quality(daily, start, end, coverage)
            # STUDY L556: NASA route: use the confirmed point and server-side Earth Engine
            # authentication to retrieve modeled runoff.
            elif source.startswith('NASA'):
                # STUDY L557: Reject unconfirmed locations, so a forecast cannot accidentally use a
                # different location than intended.
                if not confirmed: raise ValueError('Confirm the selected location in the main panel, then click Run hydrological analysis again.')
                # STUDY L558: Read the named secret section as a dictionary. Never commit the secret
                # values or display them in a public repository.
                try:
                    credentials = dict(st.secrets['earth_engine'])
                except (KeyError, FileNotFoundError):
                    raise ValueError('NASA GLDAS requires an Earth Engine service account configured in the server secrets. Choose USGS or CSV if credentials are unavailable.') from None
                if not all(credentials.get(field) for field in ('client_email','private_key','project_id')):
                    raise ValueError('Earth Engine configuration is incomplete. Contact the app administrator or choose USGS or CSV.')
                # STUDY L559: Prefer a separate ee_project value if supplied; otherwise use
                # project_id. pop removes ee_project from the credential dictionary passed onwards.
                project = credentials.pop('ee_project', credentials.get('project_id'))
                # STUDY L560: Retrieve daily runoff at the selected coordinates. The final Boolean
                # controls whether to retain original flux units.
                try:
                    daily = gldas_daily(lat, lon, start, end, credentials, project, mode=='Original notebook')
                except Exception:
                    raise ValueError('NASA GLDAS retrieval failed. Verify Earth Engine access, land location and historical dates; then retry. No credentials are displayed.') from None
                # STUDY L561: Match the physical unit to the actual conversion applied by
                # gldas_daily.
                unit = 'kg/m²/s' if mode=='Original notebook' else 'mm/day'
                # STUDY L562: Store the chosen label and coordinates for reproducibility.
                location = f'{label} ({lat:.5f}, {lon:.5f})'
                # STUDY L563: Document the GLDAS product, cell spacing, band and selected
                # coordinates.
                meta = {'lat':lat, 'lon':lon, 'grid':'0.25 degree', 'product':'NASA/GLDAS/V022/CLSM/G025/DA1D', 'band':'Qs_tavg'}
                # STUDY L564: GLDAS observations are daily before aggregation, just like the USGS
                # route.
                input_frequency = 'Daily observations'
                # STUDY L565: Apply the same daily-quality screening rather than fitting directly to
                # unverified values.
                y_all, qc = monthly_quality(daily, start, end, coverage)
            # STUDY L566: CSV route: load either the bundled archived sample or a user-selected
            # file.
            else:
                if use_sample:
                    # STUDY L568: Read the original daily sample into a pandas DataFrame.
                    frame = pd.read_csv(USGS_SAMPLE)
                    # STUDY L569: Read its separate JSON provenance metadata and record the official
                    # station ID.
                    meta = {'archived_sample': json.loads(USGS_SAMPLE_META.read_text()), 'id':'08057000'}
                    # STUDY L570: Label the archived sample clearly, rather than pretending to issue
                    # a new live USGS request.
                    location = 'Trinity River at Dallas, TX (08057000), archived USGS sample'
                else:
                    # STUDY L572: Without a sample or upload, terminate with a useful input error.
                    if upload is None: raise ValueError('Upload a CSV first.')
                    # STUDY L573: getvalue returns uploaded bytes; BytesIO presents those bytes as a
                    # file-like object for pandas.read_csv.
                    frame = pd.read_csv(io.BytesIO(upload.getvalue()))
                    # STUDY L574: The uploaded filename provides the run identity; it is not a
                    # verified geographic location.
                    location = upload.name
                    # STUDY L575: For personal CSV input, no USGS or NASA metadata is assumed.
                    meta = {}
                # STUDY L576: Keep the unit chosen by the user and do not perform automatic unit
                # conversion.
                unit = unit_csv
                # STUDY L577: Track whether the input frequency was daily or already monthly for the
                # report.
                input_frequency = frequency
                # STUDY L578: csv_monthly validates the required date/observed columns and invokes
                # the appropriate daily or monthly path.
                y_all, qc = csv_monthly(frame, frequency, coverage)
            # Expose quality even if an interior gap or short history prevents modeling.
            # STUDY L580: Initially mark all monthly report rows as not used, until the model
            # workflow has genuinely succeeded.
            qc['used_in_model'] = False
            # STUDY L581: Save the diagnostic report immediately. A subsequent continuity or
            # training-length error should not hide the reason for exclusions.
            st.session_state.latest_quality_attempt = dict(quality=qc, frequency=input_frequency,
                threshold=coverage, source=source, location=location, success=False)
            # STUDY L583: Trim unusable edge months and reject any internal month gaps. SARIMA
            # requires a regular monthly index.
            y = contiguous_usable(y_all)
            # STUDY L584: Count calendar rows absent from the retained continuous series, including
            # excluded edge months.
            meta['excluded_months'] = int((~qc.index.isin(y.index)).sum())
            # STUDY L585: The minimum coverage setting is meaningful only for daily input. Set it to
            # None for supplied monthly values.
            meta['minimum_daily_coverage'] = coverage if input_frequency == 'Daily observations' else None
            # Require at least 36 training months or three seasonal cycles, whichever is larger.
            # STUDY L587: The holdout subtracts from the available training length. Require 36
            # months or at least three cycles, whichever is larger, before fitting.
            if len(y)-holdout < max(36,3*season): raise ValueError('Choose a longer history or shorter validation period.')
        # Select models using training data only, then evaluate unseen months.
        # Split the series chronologically: earlier months train the model, recent months test it.
        # STUDY L590: iloc is position-based. The first slice excludes the last holdout months; the
        # second selects those months for independent testing.
        train=y.iloc[:-holdout]; test=y.iloc[-holdout:]
        # Show the progress of the candidate model search.
        # STUDY L592: Use 20% as the progress-bar position for the completed retrieval/screening
        # stage.
        stage(0.2, 'Selecting model on training data')
        # Call forecasting.py using only the training data and update the progress bar.
        with st.spinner('Selecting SARIMA model...', show_time=True):
            # STUDY L595: Pass only train to the SARIMA search, not test. The lambda maps
            # candidate-search progress into the 20% to 70% portion of the full progress bar.
            model,scores=fit_model(train,season,mode,lambda x:stage(0.2+0.5*x, f'Model candidates attempted: {x:.0%}'))
        # Predict withheld months and call evaluation.py to compare them with observations.
        with st.spinner('Evaluating withheld observations...', show_time=True):
            # STUDY L598: Generate predictions for the withheld months, then compare with actual
            # observations using the metrics function. No withheld values are used to select the
            # model.
            stage(0.75, 'Evaluating withheld observations'); validation=predict(model,holdout); results=metrics(test,validation.forecast)
        # Refit the selected specification on all available observations.
        # Import the statistical model class for the final full-history refit.
        # STUDY L601: Import the statistical model class here for the final fit after the
        # chronological evaluation has been completed.
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        # Refit the chosen model orders on all available observations after validation.
        # STUDY L603: Progress updates do not alter the analysis values; they only describe current
        # work.
        stage(0.85, 'Refitting selected model on full history')
        with st.spinner('Refitting selected model...', show_time=True):
            # STUDY L605: Refit exactly the selected order and seasonal_order on all retained
            # historical observations, including the former holdout. This final model is used for
            # genuinely future months, not the earlier test scores.
            full=SARIMAX(y,order=model.model.order,seasonal_order=model.model.seasonal_order).fit(disp=False)
        # Generate future predictions and remove the progress indicator.
        with st.spinner('Preparing forecast results...', show_time=True):
            # STUDY L608: Use the full-history model to generate the chosen horizon of future
            # predictions. Move the progress bar to 95%.
            future=predict(full,horizon); stage(0.95, 'Preparing results')
        # Store results and metadata so switching tabs does not require a new model fit.
        # STUDY L610: A dictionary keeps all analysis objects: historical data, test/train splits,
        # validation and future predictions, metrics, candidates, units, model orders, provenance,
        # baseline comparison, initial-burn-in-trimmed training residuals and final convergence
        # status.
        st.session_state.result=dict(y=y,train=train,test=test,validation=validation,future=future,results=results,scores=scores,unit=unit,location=location,source=source,mode=mode,order=str(full.model.order),seasonal=str(full.model.seasonal_order),metadata=meta, season=season, comparison=compare_models(train,test,validation), residuals=model.resid.iloc[max(season+1,model.loglikelihood_burn):], converged=bool(full.mle_retvals.get('converged',False)))
        # STUDY L611: Record the requested online start separately from the retained usable dates.
        # CSV has no requested online date range.
        st.session_state.result['requested_start'] = str(start) if source != 'Upload CSV' else None
        # STUDY L612: Record the requested online end separately from the final usable month.
        st.session_state.result['requested_end'] = str(end) if source != 'Upload CSV' else None
        # STUDY L613: Mark precisely which quality-report months entered the model, based on the
        # retained date index.
        qc['used_in_model'] = qc.index.isin(y.index)
        # STUDY L614: Attach the report, source observation frequency and quality threshold to the
        # successful result.
        st.session_state.result.update(quality=qc, quality_frequency=input_frequency,
                                       quality_threshold=coverage)
        # STUDY L616: The earlier attempt is now marked successful, so a separate failed-attempt
        # quality panel is unnecessary.
        st.session_state.latest_quality_attempt['success'] = True
        # STUDY L617: Store total elapsed time in seconds with the run.
        st.session_state.result['analysis_seconds'] = perf_counter()-started
        # STUDY L618: Move the progress bar to 100%.
        stage(1.0, 'Analysis completed')
        # STUDY L619: Collapse the completed status panel while retaining the completed run for
        # viewing.
        status.update(label='Hydrological analysis completed', state='complete', expanded=False)
    # STUDY L620: The exception handler catches data, model and interface errors from the analysis
    # block.
    except Exception as exc:
        # STUDY L621: Update the status indicator to error.
        status.update(label='Hydrological analysis failed', state='error')
        # STUDY L622: Provide a connection-specific explanation for a requests exception.
        if isinstance(exc, requests.RequestException):
            st.error('Data service connection failed after retrying eligible requests. Please try again. Previous successful results are retained.')
        else:
            # STUDY L625: Display the original exception message for other errors. The previous
            # successful result is not deliberately erased on failure.
            st.error(f'Analysis failed: {exc}')

# STUDY L627: Retrieve the latest saved data-quality attempt; it may be absent before a first run or
# if retrieval failed before the report.
attempt = st.session_state.get('latest_quality_attempt')
# STUDY L628: Show the diagnostic table separately if a report exists but modeling did not complete.
if attempt and not attempt['success']:
    with st.expander('Data quality report for the latest attempted analysis', expanded=True):
        # STUDY L630: Identify the source and location for this failed attempt, not the previous
        # successful run.
        st.caption(f"{attempt['source']} | {attempt['location']}")
        # STUDY L631: Reuse show_quality with a unique key for its diagnostic CSV download.
        show_quality(attempt['quality'], attempt['frequency'], attempt['threshold'], 'failed_quality_csv')

# Show the completed analysis before the tabs, independently of pending settings.
# STUDY L634: Render the stored result summary only after a successful run is present in session
# state.
if 'result' in st.session_state:
    # STUDY L635: r is a short reference to the result dictionary, not a new model.
    r = st.session_state.result
    # STUDY L636: Keep the identifying run information in a bordered container.
    with st.container(border=True):
        st.subheader('Last successful analysis')
        # STUDY L638: Display the source and location associated with the stored result, rather than
        # the current sidebar values.
        st.write(f"**{r['source']} | {r['location']}**")
        # STUDY L639: If coordinate metadata exists, display the recorded latitude and longitude.
        if 'lat' in r['metadata']:
            st.write(f"Latitude: {r['metadata']['lat']} | Longitude: {r['metadata']['lon']}")
        # STUDY L641: If official station ID metadata exists, display its USGS link.
        if 'id' in r['metadata']:
            st.markdown(f"[USGS station {r['metadata']['id']}](https://waterdata.usgs.gov/monitoring-location/{r['metadata']['id']}/)")
        # STUDY L643: Use first/last monthly indexes and len to identify the retained period, record
        # size and unit.
        st.write(f"Historical period: {r['y'].index[0]:%b %Y} to {r['y'].index[-1]:%b %Y} | {len(r['y'])} months | {r['unit']}")
        # STUDY L644: Show the actual prediction period, holdout count and actual final fitted model
        # orders.
        st.write(f"Forecast: {r['future'].index[0]:%b %Y} to {r['future'].index[-1]:%b %Y} | Validation: {len(r['test'])} months | SARIMA {r['order']} × {r['seasonal']}")
        # STUDY L645: Offer a collapsible explanation for the current fitted model.
        with st.expander('Understand the selected SARIMA model', expanded=False):
            st.write('Seasonal autoregressive integrated moving average (SARIMA) uses past values, differences and past prediction errors.')
            # Show the actual fitted orders, not a hard-coded example.
            # STUDY L648: literal_eval converts the stored order tuple strings to Python tuples;
            # list concatenation gives seven values p,d,q,P,D,Q,s. Match them with the corresponding
            # parameter names and definitions.
            st.table(pd.DataFrame({'Parameter': ['p','d','q','P','D','Q','s'], 'Value': list(literal_eval(r['order'])) + list(literal_eval(r['seasonal'])), 'Meaning': ['Nonseasonal autoregressive order','Nonseasonal differencing order','Nonseasonal moving average order','Seasonal autoregressive order','Seasonal differencing order','Seasonal moving average order','Seasonal cycle in months']}))
        # STUDY L649: Warn that changing sidebar widgets or a failed run does not automatically
        # change the displayed result.
        st.caption('These results belong to the last successful run, not necessarily the settings currently selected. A failed or pending run does not replace them.')
        # STUDY L650: Display the recorded elapsed seconds only when present.
        if 'analysis_seconds' in r: st.caption(f"Analysis processing time: {r['analysis_seconds']:.1f} seconds")

# Restore the original horizontal tab navigation from v1.4.4.
# STUDY L653: Choose the set of tabs based on whether analysis results exist.
if 'result' in st.session_state:
    # STUDY L654: Unpack six tab objects when results exist so each can be populated in a matching
    # with block.
    home, history, forecast, evaluation, download, about = st.tabs(['Overview','Historical analysis','Monthly forecast','Model evaluation','Data & downloads','Methodology & help'])
else:
    # STUDY L656: Before the first result, only the overview and help tabs are available.
    home, about = st.tabs(['Overview','Methodology & help'])
# Populate the introductory tab.
# STUDY L658: The overview is static instructional text independent of whether a model has run.
with home:
    st.markdown('Explore monthly river discharge or surface runoff and forecast future values using seasonal ARIMA. Select a dataset and settings in the sidebar, then run the analysis. This educational tool is not an operational flood warning system.')
    st.info('USGS measures river discharge; GLDAS estimates land-surface runoff. These are different physical quantities.')
    # Summarize the geographic scope of all three supported sources.
    # STUDY L662: The multiline Markdown string contains geographic coverage bullets, not executable
    # data or branching code.
    st.markdown('''### Geographic coverage
- **USGS streamflow:** United States and supported territories, at available monitoring stations.
- **NASA GLDAS-2 runoff:** near-global land coverage at 0.25-degree resolution, subject to valid grid-cell and temporal data availability. No monitoring station is required.
- **Upload CSV:** any location for which the user has suitable daily or monthly data.
''')
# Display analysis outputs only after a successful run.
# STUDY L668: Only enter the chart, evaluation and ZIP export display blocks after a result exists.
if 'result' in st.session_state:
    # Use a short name for the stored result dictionary.
    r=st.session_state.result
    # STUDY L671: Identify the displayed run using stored metadata.
    st.caption(f"Displayed analysis: {r['source']} | {r['location']} | {r['mode']}")
    # Populate the historical data tab with a chart and descriptive statistics.
    # STUDY L673: Place the following elements in the Historical analysis tab.
    with history:
        st.markdown('Explore monthly observations and their descriptive statistics. The horizontal axis is calendar time; the vertical axis is the monthly mean of the selected variable.')
        # Call visualization.py to draw the monthly historical observations.
        # STUDY L676: Call the historical visualization helper and let Streamlit render its returned
        # Plotly figure.
        st.plotly_chart(historical_chart(r['y'],r['unit'],r['source'],r['location']),use_container_width=True)
        # Display count, mean, standard deviation, quartiles and extremes.
        # STUDY L678: describe returns standard descriptive statistics such as count, average,
        # sample standard deviation and quartiles.
        st.dataframe(r['y'].describe().rename('Observed values'))
        st.caption('Count = number of months; mean = average; std = standard deviation; 25%, 50%, 75% = quartiles; min/max = smallest/largest values.')
        # STUDY L680: Display the quality panel when the result contains a saved monthly report.
        if 'quality' in r:
            with st.expander('Monthly data quality', expanded=False):
                # STUDY L682: Reuse the same quality helper with a distinct download key.
                show_quality(r['quality'], r['quality_frequency'], r['quality_threshold'], 'success_quality_csv')
                # STUDY L683: A number greater than zero means some retained USGS daily records were
                # not marked approved; caution that they may be revised, not necessarily invalid.
                if r['metadata'].get('usgs_not_marked_approved', 0):
                    st.warning(f"{r['metadata']['usgs_not_marked_approved']} daily USGS records were not marked approved. They may be provisional or subject to revision.")
                # STUDY L685: Explain multiple returned series and identify the chosen one when the
                # parser found more than one eligible series.
                if r['metadata'].get('usgs_returned_series', 0) > 1:
                    st.caption(f"Multiple daily series were returned. The selected series was {r['metadata']['usgs_time_series_id']}, chosen by valid-day count; different series were not combined.")
    # Populate the future forecast tab.
    # STUDY L688: Everything in this block belongs to the Monthly forecast tab.
    with forecast:
        st.markdown('Predict future monthly values using the selected seasonal time-series model.')
        # STUDY L690: Display the actual selected specification, including Original mode's fixed
        # final seasonal order when applicable.
        st.write(f"SARIMA {r['order']} × {r['seasonal']}")
        # Warn the researcher if the final numerical fit did not converge.
        # STUDY L692: A fitted model can return results despite optimizer nonconvergence; flag that
        # concern to the user.
        if not r['converged']: st.warning('Final model did not converge; interpret results cautiously.')
        # Show the full historical series alongside the forecast and uncertainty band.
        # STUDY L694: Plot the entire retained record with the future forecast DataFrame and its
        # uncertainty interval.
        st.plotly_chart(chart(r['y'],r['future'],r['unit'],'Future forecast' + ' | ' + r['location'],r['source']),use_container_width=True)
        # Show a closer view using the last 24 observed months.
        # STUDY L696: tail(24) selects a closer view of the last 24 months, but still includes the
        # same forecast horizon.
        st.plotly_chart(chart(r['y'].tail(24),r['future'],r['unit'],'Detailed forecast (last 24 observed months)' + ' | ' + r['location'],r['source']),use_container_width=True)
        # Display the numeric predictions and interval bounds.
        # STUDY L698: Rename a copied forecast table for display, format month labels as full
        # month/year, and render it. Raw export columns and dates are preserved.
        table=r['future'].rename(columns={'forecast':'Predicted monthly value','lower_95':'Lower 95% model limit','upper_95':'Upper 95% model limit'}).copy(); table.index=table.index.strftime('%B %Y'); st.dataframe(table)
        # STUDY L699: Explain that truncation at zero alters the model-based intervals; these are
        # not guaranteed physical bounds.
        st.caption('Nominal 95% model-based intervals and predictions are clipped at zero; coverage is not guaranteed.')
    # Populate the held-out validation tab.
    # STUDY L701: The Model evaluation tab uses the original holdout predictions, not predictions
    # from the subsequently refitted full-history model.
    with evaluation:
        st.markdown('Assess forecast accuracy on historical months excluded from model training.')
        # STUDY L703: Show the dates and number of testing months.
        st.caption(f"Testing period: {r['test'].index[0]:%b %Y} to {r['test'].index[-1]:%b %Y} | {len(r['test'])} months")
        # Preserve internal metric keys and exported files; use descriptive labels in the interface.
        # STUDY L705: Three columns will display MAE, RMSE and NSE.
        cols=st.columns(3)
        # STUDY L706: zip walks the matched lists together, yielding one column, raw metric key,
        # descriptive label and explanation per iteration.
        for col,key,label,explanation in zip(cols, ['MAE','RMSE','NSE'], ['Mean absolute error (MAE)','Root mean squared error (RMSE)','Nash-Sutcliffe efficiency (NSE)'], ['Average absolute prediction error. Lower is better.','Prediction error with greater weight on large errors. Lower is better.','Dimensionless efficiency relative to the observed validation mean. Higher is better.']):
            # STUDY L707: Look up the raw metric value for this column.
            value=r['results'][key]
            # STUDY L708: Display an undefined value if missing. Otherwise format NSE to three
            # decimals and MAE/RMSE to two decimals.
            display='Undefined' if pd.isna(value) else (f'{value:,.3f}' if key=='NSE' else f'{value:,.2f}')
            # STUDY L709: The label and tooltip explain what the stored score means.
            col.metric(label,display,help=explanation)
            # STUDY L710: MAE/RMSE have the measured quantity's unit; NSE is dimensionless.
            col.caption((f"Unit: {r['unit']}. " if key != 'NSE' else 'Dimensionless. ') + explanation)
        # STUDY L711: Retrieve the raw NSE separately for contextual interpretation.
        nse=r['results']['NSE']
        # STUDY L712: If constant test observations made the NSE denominator zero, the value is NaN
        # and must not be interpreted as a numerical score.
        if pd.isna(nse):
            st.info('NSE is undefined when the observed testing values have no variation.')
        # STUDY L714: Negative NSE means squared prediction error exceeds the retrospective
        # observed-mean reference.
        elif nse < 0:
            st.warning('NSE is negative: squared prediction error exceeds the observed-mean reference. Interpret forecasts cautiously.')
        # STUDY L716: Zero NSE means equal squared error to that reference.
        elif nse == 0:
            st.info('NSE is zero: squared prediction error equals the observed-mean reference.')
        # STUDY L718: Positive NSE represents reduced squared error relative to the retrospective
        # testing mean, not proof of skill over real forecasting baselines.
        else:
            st.info(f'NSE = {nse:.3f}: squared prediction error is {100*nse:.1f}% lower than the observed-mean reference. A value of 1 indicates perfect agreement. This reference uses the testing-period mean, not an operational forecast. Compare the practical benchmarks below before drawing conclusions.')
        # STUDY L720: Show optional instructions and references for interpreting metrics.
        with st.expander('How to interpret forecasting metrics', expanded=False):
            st.markdown('MAE and RMSE retain the observation unit; NSE has no unit. There is no universal acceptable NSE threshold. Compare models on identical testing dates and consider engineering requirements. NSE is not squared correlation. Downloads use the NSE label.')
            st.markdown('[Forecast accuracy measures](https://otexts.com/fpp3/accuracy.html) | [Hydrological efficiency interpretation](https://doi.org/10.5194/hess-23-4323-2019)')
        # Plot predictions for withheld months alongside actual observations and recent history.
        # STUDY L724: Plot the test forecast against the last holdout plus twelve earlier observed
        # months for seasonal context.
        st.plotly_chart(chart(r['y'].tail(len(r['test'])+12),r['validation'],r['unit'],'Held-out validation' + ' | ' + r['location'],r['source']),use_container_width=True)
        st.caption('Model selection excludes validation months. NSE uses the held-out observed mean as reference.')
        # STUDY L726: AIC is a relative training fit-complexity criterion; convergence reports
        # numerical optimization, not forecasting accuracy.
        st.caption('AIC (Akaike information criterion): lower values indicate a better fit-complexity tradeoff on the same training data. p/q are nonseasonal autoregressive/moving average orders; P/Q are seasonal autoregressive/moving average orders. Converged indicates successful numerical optimization.')
        # Display the candidate model table for scientific inspection.
        # STUDY L728: The candidate table lets users inspect the training-based search.
        st.dataframe(r['scores'])
        # STUDY L729: Display baseline comparisons on the same held-out dates for a fair skill
        # comparison.
        st.subheader('Comparison with simple forecasting baselines')
        # STUDY L730: metric_table labels and rounds scores for the UI without changing the raw
        # export data.
        st.dataframe(metric_table(r['comparison'],r['unit']))
        # STUDY L731: Explain the two simple baselines, particularly the last-value and annual
        # repeated-month forecasts.
        st.markdown('**Persistence:** repeats the last training observation. **Annual seasonal naïve:** repeats the corresponding month of the previous year. **SARIMA:** estimates future values using historical temporal and seasonal relationships.')
        st.caption(f"MAE and RMSE units: {r['unit']}. NSE is dimensionless.")
        st.caption('Baselines use training observations only. Seasonal naïve repeats the last 12 months. Coverage is empirical on the holdout only.')
        # STUDY L734: These residuals represent in-sample fit diagnostics, not unseen validation.
        # Residuals describe training fit, not independent forecast skill.
        st.subheader('Training residuals')
        # STUDY L736: Render a residual chart computed from the training fit after the burn-in cut,
        # using a physical y-axis unit.
        st.plotly_chart(residual_chart(r['residuals'],r['unit'],r['source']),use_container_width=True,key='training_residuals')
        st.caption('Residual = observed minus model-estimated value. Positive values indicate underestimation; negative values indicate overestimation. The dashed line marks zero error.')
        st.caption('Residuals are in-sample errors, excluding initial model burn-in; they are not independent validation errors.')
        # STUDY L739: The remaining controls are an optional rolling-origin validation experiment;
        # they do not run just because a tab is rendered.
        # Explain the optional experiment before asking the researcher to run it.
        st.subheader('Advanced model validation (optional)')
        # STUDY L741: The experiment uses the already loaded time series, avoiding a new hydrology
        # download.
        st.markdown('Evaluate how consistently the forecasting model performs across different historical periods using the data already loaded. No additional hydrological data download is required.')
        st.markdown('**What you will receive:** charts and a table of forecasting errors, efficiency and available prediction interval coverage for each historical test period, comparing SARIMA with persistence and annual seasonal naïve forecasts. Results are included in the downloadable analysis ZIP.')
        st.caption('Recommended for research and publication. Repeated model fitting may take several minutes, depending on the model search settings and record length. Your existing future forecast remains unchanged.')
        # STUDY L744: An expandable explanation describes historical origins and six-month tests
        # before the user commits CPU time.
        with st.expander('How does rolling validation work?', expanded=False):
            st.markdown('The application repeats model selection and fitting at up to three historical starting points, using only earlier observations at each point. Each test predicts the next six months and compares predictions with actual observations, persistence and annual seasonal naïve forecasts. Short records may support fewer tests. Lower MAE and RMSE and higher NSE indicate better performance on the same test period. These tests assess historical forecast skill, not guaranteed future accuracy.')
            st.markdown('[Scientific reference: time-series cross-validation](https://otexts.com/fpp3/tscv.html)')
        # STUDY L747: Run only when pressed. If rolling results are already in r, disable rerunning
        # the same stored analysis.
        if st.button('Run advanced validation', help='Reuse loaded data; no new download.', type='primary', disabled='rolling' in r):
            # STUDY L748: Start a separate elapsed-time clock for the advanced validation.
            rolling_started = perf_counter()
            # STUDY L749: Initialize the rolling progress bar outside the spinner.
            progress=st.progress(0.0,text='Preparing historical experiments')
            # STUDY L750: Handle optional-test failures independently of the previously successful
            # main forecast.
            try:
                with st.spinner('Running advanced historical validation...', show_time=True):
                    # STUDY L752: Call rolling_validation with the retained data and stored
                    # settings. The callback reports overall fraction, status message and elapsed
                    # time. return_predictions=True asks for a score table and detailed dated
                    # predictions.
                    scores, detail = rolling_validation(r['y'],r['season'],r['mode'],lambda fraction,message: progress.progress(fraction,text=f'{message} | Overall progress: {fraction:.0%} | Elapsed: {perf_counter()-rolling_started:.1f} s'),return_predictions=True)
                # STUDY L753: Store scores and prediction details in the existing result dictionary.
                r['rolling'],r['rolling_predictions']=scores,detail
                # STUDY L754: Save the rolling-validation elapsed seconds separately.
                r['rolling_seconds']=perf_counter()-rolling_started
            # STUDY L755: The exception message does not deliberately replace the earlier main
            # forecast.
            except Exception as exc:
                st.error(f'Advanced validation failed: {exc}. Any previous successful results remain unchanged.')
            # STUDY L757: finally runs whether the optional operation succeeds or fails.
            finally:
                # STUDY L758: Remove the progress bar when the optional attempt is finished.
                progress.empty()
        # STUDY L759: Read rolling results only if they exist in the current stored analysis.
        if 'rolling' in r:
            st.success(f"Advanced validation results saved for this analysis. Processing time: {r.get('rolling_seconds',0):.1f} seconds.")
            # STUDY L761: If no historical origin qualified, the returned score table is empty.
            if r['rolling'].empty:
                st.warning('The historical record is too short for rolling validation.')
            # STUDY L763: For nonempty scores, show the experiment count, predictions and method
            # comparisons.
            else:
                # STUDY L764: Reuse the stored score table; no fitting happens while displaying it.
                scores=r['rolling']
                st.subheader('Advanced validation results')
                st.success('Advanced validation completed. New charts and results are displayed below.')
                # STUDY L767: Get detailed historical predictions or an empty DataFrame if absent.
                detail=r.get('rolling_predictions',pd.DataFrame())
                # STUDY L768: Create three summary cards.
                c1,c2,c3=st.columns(3)
                # STUDY L769: nunique counts distinct historical training end dates (the experiment
                # origins).
                c1.metric('Historical experiments',scores['Training ends'].nunique())
                # STUDY L770: Count distinct model names rather than score rows.
                c2.metric('Forecasting methods',scores.Model.nunique())
                # STUDY L771: The detail table has one row per month per experiment; otherwise
                # estimate total test months as six times the number of origins.
                c3.metric('Testing months',len(detail) if not detail.empty else 6*scores['Training ends'].nunique())
                # STUDY L772: Loop through the three stored metrics and construct a chart for each.
                for metric in ['NSE','MAE','RMSE']:
                    # STUDY L773: Use model performance across matching time periods as grouped
                    # bars.
                    st.plotly_chart(rolling_metric_chart(scores,metric,r['unit']),use_container_width=True,key='rolling_'+metric)
                    # STUDY L774: The optional NSE zoom checkbox appears only for the NSE plot.
                    if metric == 'NSE' and st.checkbox('Show detailed NSE view (−1 to 1)', key='nse_detail'):
                        # STUDY L775: Construct another figure from the same scores.
                        fig=rolling_metric_chart(scores,metric,r['unit'])
                        # STUDY L776: Limit only the visible plotted y-axis to [-1,1]; do not clip
                        # the scientific score values.
                        fig.update_yaxes(range=[-1,1])
                        # STUDY L777: Display the alternate zoomed figure with a separate Streamlit
                        # component key.
                        st.plotly_chart(fig,use_container_width=True,key='rolling_nse_detail')
                        st.caption('Zoomed view: values below −1 extend beyond the visible axis. The full chart and exported scores retain all values.')
                    # STUDY L779: A dictionary lookup gives the selected metric's unit and
                    # interpretation.
                    st.caption({'NSE':'Nash-Sutcliffe efficiency is dimensionless: 1 is perfect, 0 matches the observed testing mean reference, and negative values are worse than that reference.', 'MAE':f"Mean absolute error measures average absolute prediction error in {r['unit']}. Lower is better.", 'RMSE':f"Root mean squared error gives greater weight to large errors, in {r['unit']}. Lower is better."}[metric])
                # STUDY L780: Count historical experiments in which SARIMA has strictly lower MAE
                # than both practical baselines.
                wins=0
                # STUDY L781: Group all methods sharing the same historical training-end month.
                for _, group in scores.groupby('Training ends'):
                    # STUDY L782: Select the SARIMA row's MAE value for this experiment.
                    sarima=group.loc[group.Model=='SARIMA','MAE'].iloc[0]
                    # STUDY L783: Compare with the smallest MAE among non-SARIMA rows. int converts
                    # True/False into 1/0 for the counter.
                    wins+=int(sarima < group.loc[group.Model!='SARIMA','MAE'].min())
                # STUDY L784: Report the count over all available experiments, without claiming
                # guaranteed future accuracy.
                st.info(f'SARIMA had strictly lower MAE than both benchmarks in {wins} of {scores["Training ends"].nunique()} historical experiments. Historical skill does not guarantee future accuracy.')
                # STUDY L785: Only show prediction detail when a nonempty detail table was returned.
                if not detail.empty:
                    # STUDY L786: Select one origin from the actual stored origin values;
                    # testing_period formats it for display.
                    origin=st.selectbox('Historical testing period',detail['Training ends'].unique(),format_func=testing_period,key='rolling_origin')
                    # STUDY L787: Filter the table to the selected experiment.
                    selected=detail[detail['Training ends']==origin]
                    # STUDY L788: Report first and last testing dates drawn from that filtered
                    # table.
                    st.caption(f"Testing dates: {selected.Month.min():%b %Y} to {selected.Month.max():%b %Y}")
                    # STUDY L789: Draw actual observations, SARIMA prediction/interval and both
                    # baselines for the selected test window.
                    st.plotly_chart(rolling_prediction_chart(selected,r['unit'],r['source']),use_container_width=True,key='rolling_predictions_chart')
                    # STUDY L790: The download button exports all historical prediction rows, not
                    # just the visible experiment.
                    st.download_button('Download historical predictions (CSV)',detail.to_csv(index=False),'rolling_predictions.csv','text/csv')
                # STUDY L791: Format and display the full rolling metrics table.
                st.dataframe(metric_table(scores,r['unit']),hide_index=True)
                # STUDY L792: Coverage is a fraction within the interval; wide intervals or short
                # tests can make it uninformative about useful forecasting precision.
                st.caption('Prediction interval coverage is the percentage of observations within the nominal 95% SARIMA interval. Even 100% coverage may reflect very wide intervals; it does not establish accurate point forecasts or reliable calibration. Each six-month test has limited resolution. Benchmarks do not provide intervals.')
                # STUDY L793: Export rolling scores with original precision and column names.
                st.download_button('Download advanced validation scores (CSV)',scores.to_csv(index=False),'rolling_validation_scores.csv','text/csv')
    # Prepare reproducible exports of the completed analysis.
    # STUDY L795: The Data & downloads tab builds an archive from data already stored in memory.
    with download:
        st.markdown('Download historical observations, forecasts, validation results, candidate models, accuracy metrics, monthly data quality, metadata and an interactive HTML chart.')
        # Create an in-memory file so the server need not write a temporary archive to disk.
        # STUDY L798: A BytesIO buffer acts like a file without writing per-user output into the
        # server's filesystem.
        buffer=io.BytesIO()
        # Build a compressed ZIP archive in memory.
        # STUDY L800: The with block finalizes the ZIP central directory when it exits; ZIP_DEFLATED
        # compresses members.
        with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as z:
            # Export historical data, forecasts, validation pairs, candidate models and metrics as CSV
            # files.
            # STUDY L803: Write the monthly quality table only when present.
            if 'quality' in r: z.writestr('monthly_quality.csv', r['quality'].to_csv(index_label='date'))
            # STUDY L804: Write the actual retained history, indexed by calendar date and named
            # observed.
            z.writestr('historical.csv',r['y'].rename('observed').to_csv(index_label='date'))
            # STUDY L805: Write the original future forecast and endpoints, preserving raw values
            # and dates.
            z.writestr('forecast.csv',r['future'].to_csv(index_label='date'))
            # STUDY L806: join aligns observed test values with validation predictions by date,
            # yielding the full held-out pairs for independent analysis.
            z.writestr('validation.csv',r['validation'].join(r['test'].rename('observed')).to_csv(index_label='date'))
            # STUDY L807: Save candidate orders and AIC values without the DataFrame's artificial
            # row index.
            z.writestr('candidate_models.csv',r['scores'].to_csv(index=False))
            # STUDY L808: Convert the dictionary of primary scores to a two-column metric/value CSV.
            z.writestr('metrics.csv',pd.Series(r['results'],name='value').to_csv(index_label='metric'))
            # Export a standalone interactive chart in HTML format.
            # STUDY L810: Call the chart-building helper and serialize its returned Plotly figure to
            # HTML for independent viewing.
            z.writestr('forecast.html',chart(r['y'],r['future'],r['unit'],'Future forecast' + ' | ' + r['location'],r['source']).to_html())
            # Record the source, location, unit, model orders and convergence status.
            # Export benchmark scores and residuals alongside the primary forecasts.
            # STUDY L813: Write baseline MAE, RMSE, NSE and coverage for later research comparisons.
            z.writestr('baseline_comparison.csv',r['comparison'].to_csv(index_label='Model'))
            # STUDY L814: Export the date-indexed training residuals independently of the held-out
            # errors.
            z.writestr('training_residuals.csv',r['residuals'].rename('residual').to_csv(index_label='date'))
            # STUDY L815: Rolling-validation tables are included only after that optional experiment
            # returns results.
            if 'rolling' in r: z.writestr('rolling_validation.csv',r['rolling'].to_csv(index=False))
            if 'rolling_predictions' in r: z.writestr('rolling_predictions.csv',r['rolling_predictions'].to_csv(index=False))
            # STUDY L817: A dictionary comprehension copies selected reproducibility fields if each
            # exists in the result; this excludes unrelated interface state and private credentials.
            metadata={k:r[k] for k in ['source','location','unit','mode','order','seasonal','converged','metadata','season','requested_start','requested_end','analysis_seconds','rolling_seconds','quality_frequency','quality_threshold'] if k in r}
            # STUDY L818: Add actual retained historical/train/test/forecast boundaries, horizon,
            # interval settings, release version and rolling-validation design.
            metadata.update(software_version=APP_VERSION, historical_start=str(r['y'].index[0].date()), historical_end=str(r['y'].index[-1].date()), training_start=str(r['train'].index[0].date()), training_end=str(r['train'].index[-1].date()), testing_start=str(r['test'].index[0].date()), testing_end=str(r['test'].index[-1].date()), holdout_months=len(r['test']), forecast_months=len(r['future']), forecast_start=str(r['future'].index[0].date()), forecast_end=str(r['future'].index[-1].date()), rolling_completed='rolling' in r, rolling_horizon_months=6, rolling_max_origins=3, interval_nominal_level=0.95, interval_clipping='zero lower bound')
            # STUDY L819: When rolling results are nonempty, add the specific training end dates
            # used in the experiments.
            if 'rolling' in r and not r['rolling'].empty:
                metadata['rolling_training_end_months']=list(r['rolling']['Training ends'].unique())
            # STUDY L821: Serialize metadata as readable key: value lines joined with newline
            # characters.
            z.writestr('metadata.txt','\n'.join(f'{k}: {v}' for k,v in metadata.items()))
        # Offer the completed ZIP file to the user.
        # STUDY L823: After the ZIP context has closed, getvalue reads the finalized bytes and sends
        # them to the browser via a download button.
        st.download_button('Download analysis ZIP',buffer.getvalue(),'HydroForecast_results.zip','application/zip')
# Render the built-in user manual, scientific definitions, limitations and credits.
# STUDY L825: The final tab contains the built-in explanatory manual. The static multiline string
# documents sources, units, workflow, metrics, limitations and developer credits.
with about:
    # Render the following multiline content as formatted interface text or HTML.
    # STUDY L827: The contents until the closing triple quotes on line 906 are Markdown text
    # displayed in the interface, not separate Python statements. Edit carefully because changing
    # them changes the user-facing app.
    st.markdown("""### About HydroForecast v2.0

HydroForecast is a monthly hydrological time-series analysis and forecasting
application for research, engineering education and exploratory evaluation.
The original H2I Lab notebook by Qianjin Zheng and Adnan Rajib provides the
SARIMA research foundation. [Mohammad Shaito, Ph.D.](https://sites.google.com/view/mohammad-shaito/)
developed the enhanced Streamlit application, adding independent statistical
validation, model-choice flexibility, quality controls, data access and
reproducible results. Version 2.0 retains the scientific calculations of v1.5.

### Scientific and functional developments

The application differs from the notebook by selecting model orders on training
observations only, reserving recent months for independent evaluation and
refitting the selected specification on all usable observations for future
predictions. It adds MAE, RMSE and NSE, nominal 95% model intervals and empirical
holdout coverage, persistence and annual seasonal naïve comparisons, training
residual diagnostics, and optional rolling-origin validation at up to three
historical origins (six-month predictions). Fast/Advanced search 16/81 candidates
with configurable 4-, 6- or 12-month seasonality; Original notebook mode
attempts 256 candidates with a fixed four-month cycle and fixed final seasonal
order, but retains the holdout methodology.

The enhanced application uses the modern USGS Water Data API v1, station
discovery, metadata and single-series selection; supports NASA place search,
maps and confirmed coordinates; provides correct GLDAS flux/depth units,
calendar-day coverage and gap screening; supports daily and monthly CSV data,
and includes a real archived USGS example. Interactive charts, progress
indicators, validation tables, retained results and downloadable data, metadata
and figures support a repeatable research workflow. See the expandable **About
and how to use HydroForecast** panel for the full original-versus-app comparison.

### Geographic coverage

USGS streamflow is station-based and primarily covers the United States and
supported territories. NASA GLDAS-2.2 provides near-global modeled land-surface
runoff at 0.25-degree resolution, subject to data availability. Ocean and masked
grid cells cannot be analyzed. Uploaded CSV data can represent any geographic
location. Modeled runoff is not measured river discharge.

### How to run the application

1. Open **Hydrological analysis settings** in the sidebar. On a phone or narrow
   screen, use the top-left sidebar control.
2. Choose **USGS streamflow**, **NASA GLDAS-2 runoff**, or **Upload CSV**.
3. For USGS, enter a station ID (for example 08062500), or search for nearby
   gauges by city or map and select a station. For NASA, search by city, click the
   map, or edit the side-by-side coordinate fields. Verify the red marker and
   confirm the location before running. NASA requires server-side Earth Engine
   credentials. For CSV, select daily or monthly observations, upload columns
   named date and observed and specify the unit, or choose the real USGS sample.
4. Choose historical start and end dates for USGS or NASA. Prefer complete
   calendar months. The notebook's GLDAS example range is January 2003 through
   October 2024; actual availability depends on the dataset. Daily inputs default
   to 90% valid-day coverage; incomplete or unusable months are reported.
5. Choose **Fast** model search for initial runs, a seasonal period of 12 months
   for annual seasonality, six forecast months, and 12 historical testing
   months. Forecast 1–12 months and reserve 3–24 for testing. At least 36
   continuous training months are required, or three seasonal cycles if longer.
6. Click **Run hydrological analysis** once and wait for completion. Advanced
   searches may be slow. If Streamlit reports CPU throttling, wait for the stated
   expiry and avoid repeated runs. Check the last successful analysis summary.
7. Review the Historical analysis, Monthly forecast and Model evaluation tabs.
   Check quality, convergence, error metrics and comparisons against the
   practical forecasting benchmarks. Use **Run advanced validation** for optional
   rolling historical tests, which do not replace the future forecast.
8. Under **Data & downloads**, download the analysis ZIP for further analysis.
   Optional rolling results are included when that validation has been completed.

**Offline example:** choose **Upload CSV → Use real USGS sample (2015 to 2024)**.
The archived Trinity River at Dallas dataset (08057000) includes 3,653 daily
observations. With Fast mode, a 12-month seasonal cycle, six forecast months
and a 12-month holdout, it has 108 training months, 12 withheld months and six
future predicted months (January–June 2025). The earlier v2.0 regression verified
exact equality with v1.5 on these inputs; forecast accuracy elsewhere is not established.

### What each tab does
| Tab | Purpose |
|---|---|
| Overview | Introduces the application and data sources. |
| Historical analysis | Displays monthly observations, descriptive statistics and a monthly data quality report. |
| Monthly forecast | Displays future predictions, uncertainty intervals and a detailed recent-period chart. |
| Model evaluation | Compares predictions with withheld observations and lists candidate models. |
| Data & downloads | Exports data, metrics, model settings and an interactive chart. |
| Methodology & help | Provides instructions, definitions, credits and references. |

### Variables and chart axes
| Term | Definition |
|---|---|
| Calendar month (X-axis) | Time of the observation or prediction, shown by month and year. |
| River discharge (Y-axis, USGS) | Volume of water passing a river cross-section per second; monthly mean daily discharge in cubic feet per second (ft³/s). |
| Surface runoff (Y-axis, GLDAS) | Modeled water leaving the land surface; monthly mean daily runoff in mm/day, not monthly total. Original notebook mode retains raw flux in kg/m²/s. |
| Uploaded observations (Y-axis) | Monthly values in the unit supplied by the user. |
| Observed | Historical measured or modeled source values. |
| Monthly forecast | Model-predicted monthly values. |
| 95% model interval | Nominal model-based prediction interval; actual coverage is not guaranteed, particularly after clipping at zero. |

### Model settings and evaluation
SARIMA is a statistical time-series forecasting model. Its notation is (p,d,q) × (P,D,Q,s). Lowercase terms describe nonseasonal behavior; uppercase terms describe seasonal behavior. p/P are autoregressive orders (past values), d/D are differencing orders (changes used to reduce trends), q/Q are moving-average orders (past prediction errors), and s is the seasonal cycle length in months. This application fixes d and D at 1.

- **MAE (Mean Absolute Error):** average absolute difference between observed and predicted values, in the original measurement unit.
- **RMSE (Root Mean Squared Error):** square root of mean squared errors, in the original unit; penalizes large errors more strongly.
- **NSE (Nash–Sutcliffe Efficiency):** equivalent here to the residual-based R² score. A value of 1 is perfect, 0 matches the observed validation mean reference, and negative values are worse than that reference.
- **AIC (Akaike Information Criterion):** compares model fit and complexity on the same training data; lower is preferred.
- **Historical months reserved for testing:** recent observations withheld from training to test forecasting accuracy. The selected specification is then refitted using all observations for future prediction.

### Scientific glossary
| Abbreviation | Meaning |
|---|---|
| USGS | United States Geological Survey |
| NASA | National Aeronautics and Space Administration |
| GLDAS | Global Land Data Assimilation System |
| CSV | Comma-separated values |
| ARIMA | Autoregressive integrated moving average |
| SARIMA | Seasonal autoregressive integrated moving average |
| SARIMAX | Seasonal autoregressive integrated moving average with exogenous regressors (the software class; no external predictors are used here) |
| MAE | Mean absolute error |
| RMSE | Root mean squared error |
| NSE | Nash-Sutcliffe efficiency |
| R² | Coefficient of determination (residual-based here) |
| AIC | Akaike information criterion |
| HUC | Hydrologic unit code |
| NAVD88 | North American Vertical Datum of 1988 |
| H2I | Hydrology and Hydroinformatics Innovation |
| ID | Identifier |
| ft³/s | Cubic feet per second |
| mm/day | Millimeters per day |
| kg/m²/s | Kilograms per square meter per second |
| std | Standard deviation |
| HTML | Hypertext Markup Language |
| ZIP | Compressed archive format |

### Limitations
USGS discharge and GLDAS runoff are different physical quantities. SARIMA may miss abrupt floods, droughts or changing hydrological conditions. Wide intervals indicate substantial model uncertainty. Original notebook mode retains the four-month cycle and fixed seasonal refit but selects orders on the training subset, so it is not an exact full-notebook reproduction.

### Credits
Original research notebook: Qianjin Zheng and Adnan Rajib, H2I Lab, University of Texas at Arlington. Enhanced scientific workflow, statistical validation and Streamlit application: [Mohammad Shaito, Ph.D.](https://sites.google.com/view/mohammad-shaito/). Version 2.0 preserves the v1.5 scientific calculations.

### Sources
[Original notebook](https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1) · [H2I Lab](https://www.adnanrajib.com/) · [USGS](https://waterdata.usgs.gov/) · [GLDAS catalog](https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D) · [SARIMAX](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html)
""")

# Identify the release in the interface for reproducible reporting.
# STUDY L909: This is the final executable line of the source file. It displays the release number
# and educational/research purpose; none of the added teaching comments change it.
st.caption(f'HydroForecast v{APP_VERSION} | Research and educational software')
