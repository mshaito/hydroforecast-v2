# HydroForecast v2.0.0 | Annotated scientific workflow

The application retains the detailed v1.5.0 study annotations. `STUDY L<number>`
comments refer to source lines in the older study guide, not the current file
line numbers. Supporting calculation modules are unmodified. The application
entry file has updated display, version metadata, and input/error feedback.

## Notebook-to-app study map
| Notebook step | Where to study in HydroForecast |
|---|---|
| 1–3 · dependencies/imports/authentication | requirements.txt, app.py, hydrology.py, GOOGLE_EARTH_ENGINE_SETUP.md |
| 4–5 · functions and data/location selection | hydrology.py, usgs_api.py, data_quality.py, app.py sidebar and location panels |
| 6 · monthly observations | data_quality.py, visualization.py, Historical analysis tab |
| 7 · candidate SARIMA selection | forecasting.py / fit_model; app.py chronological training/test split |
| 8 · future prediction | forecasting.py / predict; app.py final full-history refit |
| 9 · result plots | visualization.py; Monthly forecast and Model evaluation tabs |
| 10 · statistical comparison | evaluation.py; independent holdout, baselines and rolling validation |
| 11 · file export | app.py Data & downloads tab |

Read the modules in that order or begin with app.py. The notebook uses full-history
selection and descriptive summary statistics, whereas the app adds held-out testing
and data-quality screening. Original notebook mode retains its candidate space and
fixed seasonal refit but follows the app's training-only selection.

Run the included tests with the project root as the working directory. See
VALIDATION.md and validation/ for input provenance, test results and limitations.
