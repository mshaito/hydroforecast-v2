"""Re-run the supplied notebook's numerical search and final point forecast on its saved GLDAS trace.

The original Colab input cells are not replayed: their saved USGS selection, historical
chart, and GLDAS forecast chart refer to different series. This is an isolated,
offline identical-input comparison, not a new live Earth Engine retrieval.
"""
from itertools import product
from pathlib import Path
import sys, warnings, json
import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forecasting import fit_model, predict

def notebook_reference(values):
    # Notebook cell 11: candidate search, allowing successful nonconverged fits.
    records = []
    for i, (p, q, P, Q) in enumerate(product(range(4), repeat=4)):
        try:
            model = SARIMAX(values, order=(p,1,q), seasonal_order=(P,1,Q,4)).fit(disp=-1)
            records.append(((p,q,P,Q), model.aic))
        except Exception:
            continue
        if i % 32 == 31:
            print(f'Notebook candidates attempted: {i+1}/256', flush=True)
    ranked = pd.DataFrame(records, columns=['orders','AIC']).sort_values('AIC').reset_index(drop=True)
    p,q,_,_ = ranked.iloc[0].orders
    # Notebook cell 17 fixes the final seasonal specification.
    final = SARIMAX(values, order=(p,1,q), seasonal_order=(0,1,1,4)).fit(dis=-1)
    return final, ranked

def main():
    frame = pd.read_csv(Path(__file__).with_name('notebook_saved_gldas.csv'), parse_dates=['date'])
    values = frame.observed.dropna().reset_index(drop=True)
    dates = pd.DatetimeIndex(frame.date.iloc[:len(values)], freq='MS')
    y = pd.Series(values.to_numpy(), index=dates)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        notebook, ranked = notebook_reference(values)
        expected = np.asarray(notebook.predict(start=len(y),end=len(y)+2)).clip(min=0)
        candidate, scores = fit_model(y,season=4,mode='Original notebook',
            progress=lambda x: print(f'App candidates attempted: {round(x*256)}/256',flush=True) if round(x*256)%32==0 else None)
        actual = predict(candidate,3).forecast.to_numpy()
    saved = frame.saved_prediction.iloc[-3:].to_numpy()
    out = dict(months=len(y), units='kg/m²/s (raw Qs_tavg flux)',
        notebook_candidate_count=len(ranked), app_candidate_count=len(scores),
        notebook_best_candidate=list(ranked.iloc[0].orders), app_best_candidate=[int(scores.iloc[0][i]) for i in ('p','q','P','Q')],
        notebook_final_order=list(notebook.model.order), app_final_order=list(candidate.model.order),
        notebook_final_seasonal=list(notebook.model.seasonal_order), app_final_seasonal=list(candidate.model.seasonal_order),
        notebook_refit_converged=bool(notebook.mle_retvals['converged']), app_refit_converged=bool(candidate.mle_retvals['converged']),
        notebook_recomputed=expected.tolist(), app_same_input=actual.tolist(), notebook_saved_output=saved.tolist(),
        max_error_app_vs_reference=float(np.max(np.abs(expected-actual))),
        max_error_reference_vs_saved=float(np.max(np.abs(expected-saved))),
        matched_reference=bool(np.allclose(expected,actual,rtol=1e-6,atol=1e-12)),
        matched_saved=bool(np.allclose(expected,saved,rtol=1e-6,atol=1e-12)))
    Path(__file__).with_name('notebook_comparison.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':
    main()
