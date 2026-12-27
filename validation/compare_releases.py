"""Compare v1.5 and v2.0 on the archived daily sample with real SARIMA fits.
Usage: python validation/compare_releases.py /path/to/v1.5/app.py
"""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_app_v2 import sample_workflow

def main():
    old_path=Path(sys.argv[1]).resolve()
    previous=sample_workflow(old_path).session_state.result
    updated=sample_workflow(ROOT/'app.py').session_state.result
    for key in ('y','train','test','residuals'):
        pd.testing.assert_series_equal(previous[key],updated[key],check_exact=True)
    for key in ('quality','scores','validation','future','comparison'):
        pd.testing.assert_frame_equal(previous[key],updated[key],check_exact=True)
    for key in ('order','seasonal','converged','results'):
        assert previous[key]==updated[key], key
    out=dict(exact_equality=True, months=len(updated['y']),train=len(updated['train']),test=len(updated['test']),
        forecast_order=updated['order'],forecast_seasonal=updated['seasonal'],
        final_converged=updated['converged'],metrics=updated['results'],
        comparison=updated['comparison'].where(pd.notna(updated['comparison']),None).to_json(),
        future=updated['future'].reset_index().to_json(date_format='iso'),
        matches=['observations','train','test','residuals','quality','candidate scores','held-out forecasts','future forecasts and intervals','benchmark scores','orders','convergence','metrics'])
    (ROOT/'validation/app_regression.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':
    main()
