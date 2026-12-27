# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# READER GUIDE: Comments explain the scientific purpose and the Python workflow.
# Lines beginning with # are explanatory notes and are not executed.
# This module is part of HydroForecast; see README.md for setup and module relationships.

# STUDY L5: MODULE PURPOSE: quantify chronological out-of-sample prediction error and compare SARIMA
# with simple operational baselines. It also repeats the experiment at historical forecast origins.
"""Evaluate predictions against observations not used for model selection."""
# Perform numerical calculations on arrays.
import numpy as np
# Work with dated observations and tables.
import pandas as pd

# STUDY L11: actual and predicted should be timestamped Series so errors can be paired by calendar
# month.
def metrics(actual, predicted):
    # Align observations and predictions by their date index and discard unmatched or missing pairs.
    # STUDY L13: concat(axis=1) places the two named Series next to one another; pandas aligns their
    # indexes, and dropna removes unmatched rows.
    pair = pd.concat([actual.rename('actual'), predicted.rename('predicted')], axis=1).dropna()
    # An accuracy score is not meaningful without matching dates.
    if pair.empty: raise ValueError('No matching validation observations.')
    # Compute observed minus predicted values for every matched month.
    # STUDY L17: An error above zero means the forecast underestimated the recorded observation.
    error = pair.actual-pair.predicted
    # Calculate observed variability around the validation-period mean, the NSE reference.
    # STUDY L19: This is the sum of squared deviations from the test observations' own mean. The
    # observed mean is a retrospective reference and not a deployable forecast made in advance.
    denominator = ((pair.actual-pair.actual.mean())**2).sum()
    # MAE averages absolute errors; RMSE takes the square root of mean squared errors; NSE is 1
    # minus squared error divided by observed variability. Constant observations give undefined NSE
    # (NaN).
    # STUDY L23: MAE and RMSE retain the physical unit. NSE is dimensionless; 1 is perfect, 0
    # matches the retrospective mean reference, below 0 is worse. The denominator is zero for
    # constant observations.
    return {'MAE':float(abs(error).mean()), 'RMSE':float(np.sqrt((error**2).mean())), 'NSE':float(1-(error**2).sum()/denominator) if denominator>0 else float('nan')}


# STUDY L26: Compare the withheld predictions with simple forecasts made using only the original
# training history.
def compare_models(train, test, validation):
    """Compare fixed-origin predictions on exactly the same withheld months."""
    # Persistence repeats the last training value at every forecast horizon.
    # STUDY L29: iloc[-1] is the last value of train; broadcasting it over the test dates creates a
    # constant persistence forecast.
    naive = pd.Series(train.iloc[-1],index=test.index)
    # Repeat the last twelve training months, even when SARIMA uses another period.
    # STUDY L31: np.resize repeats the most recent twelve training observations if more than twelve
    # test months are requested. This baseline always uses an annual cycle.
    seasonal = pd.Series(np.resize(train.iloc[-12:].to_numpy(),len(test)),index=test.index)
    # Score all three methods against the identical withheld observations.
    # STUDY L33: A dictionary comprehension evaluates exactly the same test observations against
    # each of three methods.
    rows = {name:metrics(test,pred) for name,pred in [('SARIMA',validation.forecast),('Persistence',naive),('Seasonal naïve (12 months)',seasonal)]}
    # Coverage is the percentage of withheld values inside the clipped interval.
    # STUDY L35: The two inequalities test whether an observation is within both bounds. True values
    # average to the fraction of included observations.
    rows['SARIMA']['Interval coverage (%)'] = float(100*((test>=validation.lower_95)&(test<=validation.upper_95)).mean())
    # STUDY L36: Build one row per model; only SARIMA supplies prediction interval coverage, so
    # baseline coverage cells are missing.
    return pd.DataFrame.from_dict(rows,orient='index')


# STUDY L39: Run repeated historical tests at up to three distinct forecast origins.
# return_predictions allows the caller to request both the score table and dated predictions.
def rolling_validation(y, season, mode, progress=None, return_predictions=False):
    """Three historical origins, six-month forecasts; reselect using past data only."""
    # STUDY L41: Import forecasting helpers locally when this optional experiment runs.
    from forecasting import fit_model, predict
    # STUDY L42: Collect one row per model per historical origin.
    rows=[]
    # STUDY L43: Collect the dated observations, predictions and bounds from each experiment.
    predictions=[]
    # STUDY L44: Leave 18, 12 or 6 months at the end of y only if enough earlier training months
    # remain: at least 36 or three seasonal cycles.
    origins=[n for n in (18,12,6) if len(y)-n>=max(36,3*season)]
    # Origins leave 18, 12 or 6 months at the end; each predicts the next six.
    # STUDY L46: Each origin is an independent fixed-origin fit with a six-month test window.
    for i, remaining in enumerate(origins):
        # Use only observations available at this historical origin.
        # STUDY L48: iloc slices by row position: the first slice excludes the final remaining
        # months, the second selects the next six observations after training.
        train=y.iloc[:-remaining]; test=y.iloc[len(train):len(train)+6]
        # Skip origins without the minimum training history.
        # STUDY L50: Defensive minimum-history check repeats the condition used to choose origins.
        if len(train)<max(36,3*season): continue
        # Repeat model selection independently to avoid future-data leakage.
        # STUDY L52: If there is a UI progress callback, report which experiment is beginning.
        if progress: progress(i/len(origins), f"Experiment {i+1} of {len(origins)}: fitting models")
        # STUDY L53: Fit on the current training subset only. The lambda converts within-search
        # progress into an overall experiment fraction, reserving the last 10% of the experiment for
        # remaining work.
        model,_=fit_model(train,season,mode, lambda f: progress((i+f*0.9)/len(origins), f"Experiment {i+1} of {len(origins)}: candidate search progress {f:.0%}") if progress else None)
        # STUDY L54: Generate as many forecast steps as there are held-out values.
        forecast=predict(model,len(test))
        # STUDY L55: Compute all three methods' metrics on the same historical test dates.
        scores=compare_models(train,test,forecast)
        # STUDY L56: Copy the SARIMA forecast table so adding comparison columns does not change the
        # original object.
        detail=forecast.copy()
        # STUDY L57: Align and add real withheld observations by month.
        detail["Observed"]=test
        # STUDY L58: Add the constant persistence forecast.
        detail["Persistence"]=train.iloc[-1]
        # STUDY L59: Add the repeated previous-year observations for the annual seasonal naïve
        # forecast.
        detail["Seasonal naïve"]=np.resize(train.iloc[-12:].to_numpy(),len(test))
        # STUDY L60: Record the final training date as the experiment identifier.
        detail["Training ends"]=str(train.index[-1].date())
        # STUDY L61: Expose the monthly index in a named Month column for plotting and export.
        detail["Month"]=detail.index
        # STUDY L62: Reset the row index before adding the detail table to the list of all
        # historical experiments.
        predictions.append(detail.reset_index(drop=True))
        # STUDY L63: Report the completed fraction of the full rolling-validation task if a callback
        # is present.
        if progress: progress((i+1)/len(origins), f"Completed experiment {i+1} of {len(origins)}")
        # STUDY L64: iterrows yields each model name and its row of scores.
        for name,row in scores.iterrows():
            # STUDY L65: Construct a plain dictionary with the origin, model and metric fields; **
            # expands the metric dictionary.
            rows.append({'Training ends':str(train.index[-1].date()),'Model':name,**row.to_dict()})
    # STUDY L66: Convert the accumulated dictionaries into a scores table.
    scores=pd.DataFrame(rows)
    # STUDY L67: If requested, return a tuple of the scores and all concatenated prediction rows (or
    # an empty table). Otherwise return only scores. No final future model is modified.
    return (scores,pd.concat(predictions,ignore_index=True) if predictions else pd.DataFrame()) if return_predictions else scores
