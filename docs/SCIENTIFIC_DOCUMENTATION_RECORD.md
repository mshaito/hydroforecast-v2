# HydroForecast v2.0: scientific documentation record

## Scope and attribution

Streamlit adaptation: Mohammad Shaito, Ph.D. Original research: Qianjin Zheng and Adnan Rajib, H2I Lab, University of Texas at Arlington. [Original notebook](https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1). Preserve existing licensing and attribution. This initial record is based on the repository README and prior development records, not a new source audit.

## Scientific workflow

Monthly SARIMA; chronological holdout; training-only model selection; full-history refit; MAE, RMSE, NSE; persistence and seasonal naive baselines; nominal 95% intervals.

Relevant code: app.py; scientific modules listed in repository README. See the repository README for existing installation, workflow and deployment instructions. Exact function-level equations, units and notebook-cell correspondence require source review before certification.

## Historical validation and limitations

Archived USGS station 08057000, 2015–2024, 120 months: prior v1.5/v2 parity. Original saved GLDAS trace reproduced on identical inputs but final fit did not converge.

These are historical results, not tests rerun for this documentation commit. Do not interpret regression parity as independent scientific accuracy.

## Reproducibility checklist

- Record commit SHA, Python version and installed dependency versions.
- Record source dataset identifiers, retrieval date, input parameters, units and spatial or temporal coverage.
- Archive input fixtures, output tables and applicable raster metadata; exclude credentials and private inputs.
- Run existing repository tests and compare identical-input outputs against the baseline.
- Before changing Python comments or docstrings, compare parsed executable ASTs, compile both revisions and rerun regression tests. Record failures and skipped checks explicitly.

## Change control

This initial documentation file adds no executable code. Keep production main unchanged until review. Detailed function documentation, verified notebook mapping and fresh regression results are pending.
