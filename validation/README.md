# Validation artifacts

- notebook_saved_usgs_monthly.csv: all 12 numeric observations from the supplied notebook's historical Plotly chart (cell 15).
- notebook_saved_gldas.csv: 36 observed runoff values and the 39-month fitted/predicted trace from the supplied notebook's later chart (cell 22). First five fitted values and final three observed values are missing by design; the original input cells refer to a different USGS example.
- compare_notebook.py: identical-input independent numerical comparison using the saved GLDAS values.
- notebook_comparison.json: actual result of that comparison in the tested runtime.
- compare_releases.py: exact-equality assertions using real-sample Streamlit AppTest workflows.
- app_regression.json: actual result of the archived sample application regression.
- unchanged_modules.sha256: checksums for unmodified modules.
- VALIDATION.md in the project root: full context, engineering interpretation, and limitations.

No external data or credentials are needed for the offline comparisons. Notebook
values are from the user-provided notebook, not live USGS or Earth Engine retrieval.
