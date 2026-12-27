# HydroForecast v2.0.0

Monthly river discharge and surface runoff forecasting for scientific research and education.

**Streamlit application:** [Mohammad Shaito, Ph.D.](https://sites.google.com/view/mohammad-shaito/)

**Original research tool:** Qianjin Zheng & Adnan Rajib, Hydrology and Hydroinformatics Innovation (H2I) Lab, Department of Civil Engineering, The University of Texas at Arlington. [Original notebook](https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1) · [H2I Lab](https://www.adnanrajib.com/)

Previous version: https://hydroforecast-v15.streamlit.app/ — v2.0.0 is a separate, deployment-ready project, not an update already published to that URL.

The shared FPLUC-style academic header uses the developer-supplied, linked CSE@UTA logo for the developer’s PhD background and the linked UTA Civil Engineering signature for the original H2I Lab research affiliation. Both preserve their full original artwork and adapt to available column width; each opens its official department website in a new tab. See [branding assets and provenance](assets/branding/README.md). This update is display-only. When updating an existing repository, copy app.py, academic_branding.py, and the complete assets/branding directory together (and the updated tests/documentation if desired). Do not overwrite local credentials.

## What's new in v2.0

- Shared TopoTool v2.1 / ClimateWise v2.0 navy-to-teal header, light theme, expanded sidebar, responsive guidance and metric cards.
- Consolidated About and how to use, original research credits and linked notebook.
- Clear numeric station-ID and Earth Engine configuration errors; raw NASA exceptions are no longer shown to app visitors.
- Versioned export metadata, improved deployment documentation and included reproducible validation scripts and results.
- Fixed the Git ignore rule for the required archived sample metadata; private JSON credentials and Streamlit secrets remain excluded.
- Six scientific/data/visualization modules are byte-for-byte identical to v1.5.0. The chronological split, selection, scores, full-history refit, forecasts and comparisons are unchanged.

## Run locally

Python 3.12 is the tested runtime. Python 3.11 may also be used if all dependencies are compatible.

```bash
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows use `.venv\Scripts\activate` instead of the source command.

## Deploy with GitHub Desktop and Streamlit Community Cloud

1. Unzip this project. In GitHub Desktop, create a **new** repository, e.g. `hydroforecast-v2`, or use a separate branch if you intend to replace the previous app.
2. Copy the project contents into the repository root, including the hidden `.streamlit/config.toml`, `.gitignore`, `.python-version`, and both sample files and their metadata JSON. Ensure no private key, `.env`, credentials JSON or `.streamlit/secrets.toml` is committed.
3. Review changes in GitHub Desktop, commit, and publish/push the repository.
4. In [Streamlit Community Cloud](https://share.streamlit.io/), create a new app pointing to that repository, branch and `app.py`. Select Python 3.12.
5. For GLDAS, configure the authorized Earth Engine service account under app settings → Secrets as described in GOOGLE_EARTH_ENGINE_SETUP.md. The previous app's private credentials are not included and are not copied automatically. USGS and CSV work independently.
6. Run the archived sample and then test live USGS, geocoding/maps and credentialed NASA retrieval. Check desktop and mobile. Use the new app URL to share after confirming its availability.

## Data sources and workflow

| Source | Output quantity |
|---|---|
| USGS Water Data API v1 (parameter 00060, statistic 00003) | Monthly arithmetic mean daily river discharge (ft³/s) |
| NASA GLDAS-2.2 CLSM 0.25° daily Qs_tavg | Monthly mean runoff (mm/day in Fast/Advanced; raw kg/m²/s in Original notebook mode) |
| Daily or monthly uploaded CSV | User-defined unit; required columns `date,observed` |

Choose the source, location and period in the app. Set the SARIMA search, season, forecast horizon and chronological holdout length. Click Run hydrological analysis. Inspect data quality, history, forecast, held-out accuracy, baseline comparison and optional rolling validation. Export the results ZIP.

For the reproducible offline example, choose **Upload CSV → Use real USGS sample (2015 to 2024)**. Leave Fast mode, 12-month season, forecast 6 months, holdout 12 months. This uses station 08057000, Trinity River at Dallas, Texas. The 120 monthly observations and January–June 2025 forecast reproduce v1.5.0 exactly in the tested runtime.

## Scientific methodology

- Daily quality: a default 90% valid-day coverage threshold; partial requested boundaries and unfinished daily months are excluded. Missing observations are not imputed. Unusable interior months prevent fitting. Monthly CSV checks validity and continuity but cannot verify daily coverage.
- Fast/Advanced/Original attempt 16/81/256 SARIMA models, respectively. Ordinary and seasonal differencing are fixed at 1. Original mode fixes seasonality to four months and the final seasonal order to (0,1,1,4); its independent holdout selection differs from the notebook's full-period selection.
- Model selection uses training data only; errors use withheld observations. The chosen model specification is then refitted on the full retained history for future prediction.
- MAE/RMSE retain the observation unit; NSE is dimensionless and can be negative. Compare with persistence and annual seasonal naïve forecasts. Nominal 95% intervals and point predictions are clipped at zero; interval coverage is not proof of useful skill.

## Validation and documentation

See VALIDATION.md for the v2.0 results and limitations. The isolated notebook's saved GLDAS trace was reproduced numerically on identical inputs, but the example final fit did **not** converge. The full live Colab workflow was not replayed; the notebook's saved USGS input and GLDAS forecast output refer to different examples. The preserved v2.0 app is not an exact replacement of the notebook's holdout-free methodology.

Run the offline suite with:

```bash
python -m pip install pytest
python -m pytest -q
python validation/compare_notebook.py
# Optional, with the original v1.5 project extracted:
python validation/compare_releases.py /path/to/v1.5/app.py
```

Read USER_MANUAL.md, TECHNICAL_DOCUMENTATION.md, SETUP_DOCUMENTATION.md, GOOGLE_EARTH_ENGINE_SETUP.md, STUDY_README.md, REFERENCES.md and CHANGELOG.md.

## Limits and attribution

Discharge and runoff are different physical quantities. SARIMA does not explicitly model future weather or watershed processes. This application is a research and teaching tool, not an operational flood warning system or independent basis for engineering design. Cite HydroForecast v2.0.0 and acknowledge the original notebook authors. Live data can change; no guarantee of future forecast skill is made.
