"""Offline UI tests: real archived USGS sample, no network calls or secrets."""
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import numpy as np
from streamlit.testing.v1 import AppTest
from data_quality import csv_monthly, contiguous_usable

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app.py'
def fake_station(site):
    return {'id': site, 'name': 'Offline test gauge', 'lat': 32.8, 'lon': -96.8}

def boot(path=APP):
    # Patch the adapter used on the first (USGS) screen. All forecasting on
    # the bundled sample remains real, including statsmodels fitting.
    with patch('hydrology.station_metadata', side_effect=fake_station):
        at = AppTest.from_file(str(path), default_timeout=180).run()
    assert not at.exception, at.exception
    return at

def sample_workflow(path=APP):
    at = boot(path)
    at.sidebar.radio[0].set_value('Upload CSV').run()
    assert not at.exception, at.exception
    at.sidebar.checkbox[0].check().run()
    assert not at.exception, at.exception
    at.button(key='main_run').click().run(timeout=180)
    assert not at.exception, at.exception
    assert 'result' in at.session_state, [x.value for x in at.error]
    return at

def test_initial_ui_and_missing_upload():
    at = boot()
    assert any('HydroForecast v2.0' in x.value for x in at.markdown)
    assert any('About and how to use HydroForecast' in x.label for x in at.expander)
    at.sidebar.radio[0].set_value('Upload CSV').run()
    at.button(key='main_run').click().run()
    assert not at.exception
    assert any('Upload a CSV first' in x.value for x in at.error)

def test_real_sample_and_retained_result():
    at = sample_workflow()
    r = at.session_state.result
    assert len(r['y'])==120 and len(r['train'])==108 and len(r['test'])==12 and len(r['future'])==6
    assert r['quality'].coverage_pct.eq(100).all()
    assert list(r['future'].index)==list(pd.date_range('2025-01-01',periods=6,freq='MS'))
    assert np.isfinite(r['future'].to_numpy()).all()
    assert (r['future'].to_numpy()>=0).all()
    assert np.isfinite(list(r['results'].values())).all()
    assert len(at.tabs)==6
    assert any(e.proto.label=='Download analysis ZIP' for e in at.get('download_button'))
    expected=r['future'].copy()
    # Run the optional rolling evaluation on the actual sample.
    next(b for b in at.button if b.label=='Run advanced validation').click().run(timeout=180)
    assert not at.exception, at.exception
    updated=at.session_state.result
    assert len(updated['rolling'])==9
    assert len(updated['rolling_predictions'])==18
    pd.testing.assert_frame_equal(updated['future'],expected)
    # Invalid new run must not discard the previously calculated forecast.
    at.sidebar.checkbox[0].uncheck().run()
    at.button(key='main_run').click().run()
    assert not at.exception
    assert any('Upload a CSV first' in x.value for x in at.error)
    pd.testing.assert_frame_equal(at.session_state.result['future'],expected)

def test_independent_notebook_monthly_aggregation():
    # Direct resample follows notebook cells 11/13 on the same archived input.
    frame=pd.read_csv(ROOT/'HydroForecast_sample_USGS_daily_2015_2024.csv', parse_dates=['date'])
    reference=frame.resample('MS',on='date').observed.mean()
    actual,quality=csv_monthly(frame,'Daily observations',1.0,today='2026-01-01')
    actual=contiguous_usable(actual)
    pd.testing.assert_series_equal(actual,reference,check_names=False,check_freq=False)
    assert quality.coverage_pct.eq(100).all()

def test_nasa_confirmation_and_missing_credentials():
    at=boot()
    at.secrets['offline_test']='no Earth Engine configuration'
    # Avoid rendering a live map. Test only the UI confirmation and the missing-secrets path.
    with patch('streamlit_folium.st_folium',return_value={}):
        at.sidebar.radio[0].set_value('NASA GLDAS-2 runoff').run()
        assert not at.exception,at.exception
        at.button(key='main_run').click().run()
        assert any('Confirm the selected location' in x.value for x in at.error)
        at.checkbox(key='runoff_confirmed').check().run()
        at.button(key='main_run').click().run()
        assert not at.exception,at.exception
        assert any('Earth Engine service account configured' in x.value for x in at.error)
