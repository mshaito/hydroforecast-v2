# Validation report — HydroForecast v2.0.0

Test date: December 27, 2026. Python 3.12.16, pandas 2.2.3, NumPy 2.3.5,
statsmodels 0.14.6, Streamlit 1.69.0, Plotly 6.9.0. The supplied annotated v1.5.0
archive and original StreamflowARIMA notebook were the source baselines.

## 1. What was validated

| Check | Result | Scope |
|---|---|---|
| Scientific module integrity | PASS | SHA-256 and byte equality for forecasting, evaluation, hydrology, USGS API, data quality, and visualization modules (plus original tests). |
| Original notebook identical-input GLDAS forecasting | PASS (numerical reproduction only) | 256 candidates attempted for each implementation; same best order, same final model, three matching point forecasts. Both final refits report nonconvergence. |
| Independent calendar aggregation | PASS | Every monthly mean in the archived 2015–2024 USGS sample equals the direct notebook-style resampling of identical daily values. |
| v1.5 → v2.0 real sample regression | PASS | Two offline Streamlit AppTest runs; exact equality of all tested scientific results, including forecast intervals. |
| Automated offline suite | PASS | Nine tests, including missing upload, NASA confirmation and missing credentials, quality checks, full sample, rolling validation and retained-result behavior. |
| Live v1.5 interface | Inspected | Public Streamlit page loaded; initial header, sidebar, station selection and attribution observed. |
| v2.0 live deployment and external services | NOT TESTED | v2.0 is not deployed. Fresh USGS API, geocoding/map interaction, Earth Engine and full responsive browser rendering still require acceptance testing. |

## 2. Original notebook comparison

The original supplied notebook has inconsistent saved example outputs: the
input cell selects USGS station 01184000 for January–December 2020 and its historical
plot displays 12 monthly USGS values; the later GLDAS forecast plot displays 36 monthly
runoff values from January 2020 through December 2022 and three predicted values.
They are not the same experiment. Therefore the notebook's entire Colab session is not
a reliable single golden-data run. The latter has no verified point coordinates in that
output and the former is too short for the app's minimum training requirement.

We extracted the numeric arrays embedded in the notebook's saved Plotly figures, not
estimated values from screenshots. Files `validation/notebook_saved_usgs_monthly.csv`
and `validation/notebook_saved_gldas.csv` retain those values. The GLDAS comparison
retains the raw Qs_tavg flux (kg/m²/s); the notebook's label says millimeter water but its
source code does not convert the flux. The 36 observed GLDAS months were supplied to an
independent implementation of notebook cells 11, 17 and 20 (RangeIndex, 256 candidates,
AIC, fixed seasonal refit, clipped future forecast); the same observed values were supplied
to the app's original-mode fitting/prediction functions (monthly datetime index).

| Item | Notebook recalculation | App Original mode, same full input |
|---|---|---|
| Candidate combinations attempted | 256 | 256 |
| Candidate table rows | 255 | 255 |
| Best search (p,q,P,Q) | (0,3,0,0) | (0,3,0,0) |
| Final ordinary order | (0,1,3) | (0,1,3) |
| Final seasonal order | (0,1,1,4) | (0,1,1,4) |
| Final convergence | False | False |

| Forecast month | Saved notebook kg/m²/s | Recalculated notebook / app kg/m²/s |
|---|---:|---:|
| January 2023 | 1.5311525373464442e-5 | 1.531152537346443e-5 |
| February 2023 | 9.288410908817057e-6 | 9.28841090881706e-6 |
| March 2023 | 0 | 0 |

Maximum absolute point-forecast error, app vs fresh notebook calculation, **0**;
fresh notebook calculation vs saved chart, **1.36e-20 kg/m²/s**. Agreement meets
relative tolerance 1e-6 and absolute tolerance 1e-12 kg/m²/s. This reproduces the
saved result numerically, **not** a claim of reliable forecasting or successful optimization.
The original mode accepts nonconverged candidates; its saved example's final fit did not converge.

**Important:** This isolated function-level test deliberately fed identical full-length
data to each fitting method. It is not an end-to-end equivalence claim. In normal app
use, Original notebook mode selects the ordinary orders using training data only,
then evaluates a holdout and refits on the full history, while the notebook selects on
the full record. The app enforces minimum history, valid-day coverage, gap rules,
correct flux units, inclusive online request dates and independently estimated accuracy.
Notebook descriptive statistics are not a substitute for independent validation.

See compare_notebook.py and notebook_comparison.json in the validation folder.

## 3. v1.5.0 → v2.0.0 application regression

Input: archived USGS daily mean discharge for Trinity River at Dallas, TX (08057000);
3,653 daily observations, January 2015–December 2024; 120 usable months, all with
100% valid-day coverage. Fast mode, annual seasonality, 108 training months through
December 2023, 12 withheld months in 2024, six forecast months Jan–Jun 2025.
No live API call was used for these calculations; first-screen station metadata was mocked.

| Output | v1.5.0 | v2.0.0 |
|---|---:|---:|
| SARIMA ordinary order | (1,1,1) | (1,1,1) |
| Seasonal order | (0,1,1,12) | (0,1,1,12) |
| MAE (ft³/s) | 1,449.318193 | 1,449.318193 |
| RMSE (ft³/s) | 2,090.612106 | 2,090.612106 |
| NSE (dimensionless) | 0.409196 | 0.409196 |
| Test interval coverage | 100% | 100% |
| Final fit converged | Yes | Yes |

Exact equality (not just rounded equality) was asserted for monthly data, quality
report, training/test partition, residuals, eligible candidate AIC scores, held-out
forecasts, future point forecasts, both interval bounds, benchmark scores, model
orders, final convergence and primary metrics. Optional rolling validation completed
three six-month origins (nine model-score rows, 18 monthly prediction rows), leaving
the future forecast unchanged. The broad 95% intervals cover all twelve held-out values,
but this is not proof of good interval calibration or general watershed skill.

| Month | Forecast (ft³/s) | Nominal lower–upper 95% (ft³/s) |
|---|---:|---:|
| Jan 2025 | 1,448.38 | 0–6,076.07 |
| Feb 2025 | 1,641.24 | 0–8,611.71 |
| Mar 2025 | 2,442.37 | 0–10,933.61 |
| Apr 2025 | 2,669.67 | 0–12,561.38 |
| May 2025 | 4,837.22 | 0–15,891.60 |
| Jun 2025 | 5,613.55 | 0–17,754.71 |

The regression program and machine-readable output are included in validation/.
Forecast dates reflect the end of the archived sample, not the current calendar date.

## 4. Reproduction

Run from the extracted project root:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest -q
python validation/compare_notebook.py
python validation/compare_releases.py /path/to/v1.5/app.py
```

The 256-candidate comparison may be slow. The project uses the existing dependency
ranges rather than a full lockfile; future optimizer/library versions may change
model fits. Streamlit emitted existing `use_container_width` deprecation notices,
not test errors. Those calls are deliberately retained for compatibility with the
original minimum Streamlit version, and can be migrated in a later maintenance release.

## 5. Release limitations

The new release does not modify the public v1.5 deployment, did not query live NASA
or USGS datasets, and does not certify forecasts for every gauge, grid cell or series.
External services, credentials, mobile/desktop rendered appearance and downloads
must be checked after deployment. The existing source notebook provided by the user
is the basis for the comparison; its Google Drive URL is credited but separately
retrieved live content was not used.

---

## Historical validation records (earlier releases)

## v1.5.0 verification

See RELEASE_CHECKS.md for the targeted checks of live USGS retrieval, nearby stations, CSV coverage rules and the real archived sample's Streamlit workflow. Prior validation results below related to earlier software versions. No watershed-wide forecast-skill claim follows from these checks; NASA live retrieval requires credentials.

## v1.4.5 scope
The numerical baseline below is inherited from v1.3.0. Hydrology, forecasting and evaluation modules are byte-identical to v1.4.3; visualization and interface code changed. Chart and table construction checks passed for USGS, NASA and CSV labels. No new numerical forecasting experiments or live browser tests were performed.

## v1.3.0 numerical baseline

Local checks on the supplied synthetic CSV, not real watershed data. All five Python modules compiled and matched the original abstract syntax trees. Monthly aggregation, perfect prediction metric, forecast date alignment, chart construction and three rolling origins passed.

Python 3.13.5, pandas 2.2.3, NumPy 2.3.5, statsmodels 0.14.6.

120 months, 108 training months (2015–2023), 12 holdout months (2024), Fast mode, season 12, six future months. Selected orders: (0, 1, 1) and (0, 1, 1, 12).

```text
                                   MAE         RMSE  R² / NSE  Interval coverage (%)
SARIMA                      298.473685   392.275863  0.573776                   75.0
Naïve                       901.998333  1083.804671 -2.253545                    NaN
Seasonal naïve (12 months)  340.604167   450.898715  0.436865                    NaN
```

Rolling results:

```text
Training ends                      Model         MAE        RMSE  R² / NSE  Interval coverage (%)
   2023-06-01                     SARIMA  163.345747  206.451162  0.886487             100.000000
   2023-06-01                      Naïve 1780.220000 1882.727719 -8.440342                    NaN
   2023-06-01 Seasonal naïve (12 months)  231.416667  254.339252  0.827718                    NaN
   2023-12-01                     SARIMA  354.053489  419.943368  0.360518              66.666667
   2023-12-01                      Naïve 1243.516667 1349.854647 -5.607252                    NaN
   2023-12-01 Seasonal naïve (12 months)  375.051667  490.601774  0.127219                    NaN
   2024-06-01                     SARIMA  222.506267  339.024930  0.460435              83.333333
   2024-06-01                      Naïve  776.750000  864.275101 -2.506583                    NaN
   2024-06-01 Seasonal naïve (12 months)  306.156667  407.344083  0.221062                    NaN
```

Streamlit browser execution was not tested because Streamlit is absent from this environment. USGS, NASA, geocoding, deployment and authentication were not tested. Dependency ranges are retained, not fully locked. No claim of real-world forecast skill or exact original notebook equivalence is made.

## v1.4.5 processing and navigation

Station retrieval uses a timed spinner; analysis and rolling validation report elapsed time at progress updates. Navigation is session-persistent. Completed rolling results are reused for the current analysis. HTTP GET requests retry transient connection and service failures up to twice after the initial attempt. Processing durations are exported in metadata. Progress is stage-based, not a wall-clock estimate. Earth Engine requests retain their existing behavior.
