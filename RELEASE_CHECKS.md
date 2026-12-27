# HydroForecast v2.0.0 release checklist

- [x] Python source compilation.
- [x] Six scientific/data/visualization modules byte-identical to v1.5.0, verified with SHA-256.
- [x] Nine offline automated tests passed (real archived sample, rolling validation, data quality, UI behavior and NASA confirmation/missing-credentials feedback).
- [x] Real archived USGS sample v1.5/v2.0 numerical regression: exact equality.
- [x] Original notebook saved GLDAS example independently recomputed: same result on identical input, with nonconverged final refit explicitly documented.
- [x] v1.5 public application landing page inspected.
- [x] New theme, attribution, help and archive metadata version updated.
- [ ] Deploy v2.0 to separate GitHub / Streamlit project.
- [ ] Verify actual desktop and mobile rendering.
- [ ] Check fresh USGS API retrieval, station and city search, map selection.
- [ ] Verify credentialed NASA GLDAS live retrieval and resulting unit.
- [ ] Download result ZIP from deployed site and inspect contents (affirm required sample JSON tracked).

See VALIDATION.md for actual test output and qualifications. Local test success is
not a guarantee about externally hosted service or future forecasting performance.
