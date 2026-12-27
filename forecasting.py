# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# READER GUIDE: Comments explain the scientific purpose and the Python workflow.
# Lines beginning with # are explanatory notes and are not executed.
# This module is part of HydroForecast; see README.md for setup and module relationships.

# STUDY L5: MODULE PURPOSE: choose a seasonal ARIMA specification using training data and generate
# monthly point predictions plus nominal prediction intervals. It has no knowledge of station
# coordinates or the data source.
"""Seasonal ARIMA model selection and forecasting."""
# Generate combinations of candidate model parameters.
from itertools import product
# Control temporary numerical warning messages.
import warnings
# Work with dated observations and tables.
import pandas as pd
# Fit statistical time-series models.
from statsmodels.tsa.statespace.sarimax import SARIMAX


# STUDY L16: Input y is a regular monthly pandas Series. season is the seasonal period, mode
# controls search size, and progress is an optional callback supplied by the interface.
def fit_model(y, season=12, mode='Fast', progress=None):
    # STUDY L17: AIC = 2k - 2 log-likelihood; smaller values favor a trade-off between fit and
    # parameter count. This does not show which candidate will predict unseen months best.
    # AIC compares candidate models fitted to the same training observations.
    # Generate every combination of four model orders: p, q, P and Q. Fast uses 2^4, Advanced 3^4,
    # Original 4^4.
    # STUDY L20: product(..., repeat=4) enumerates four orders independently, resulting in 16, 81 or
    # 256 combinations. The search does not vary d or D.
    orders = list(product(range(4 if mode=='Original notebook' else 2 if mode=='Fast' else 3), repeat=4))
    # No candidate has been selected yet.
    best = None
    # Store the AIC and convergence status of eligible candidates for the evaluation table.
    scores = []
    # Try each combination of nonseasonal and seasonal autoregressive and moving-average orders.
    # STUDY L26: enumerate provides the zero-based position i so the code can report progress. Tuple
    # unpacking assigns p, q, P and Q.
    for i, (p,q,P,Q) in enumerate(orders):
        # A failed candidate should not stop the entire search.
        try:
            # STUDY L29: A warnings context temporarily suppresses optimizer warnings; normal
            # warning behavior is restored outside this block.
            # Suppress numerical warnings during the candidate search; convergence is checked separately.
            with warnings.catch_warnings():
                # Hide warnings only inside this temporary warning context.
                warnings.simplefilter('ignore')
                # Fit SARIMA with ordinary and seasonal differencing both fixed at one; limit optimization to 50
                # iterations.
                # STUDY L35: SARIMAX is the statsmodels class; no exogenous predictors are passed
                # here. p and P are autoregressive orders, q and Q are moving-average orders, d=D=1
                # means ordinary and seasonal differencing. .fit estimates parameters by numerical
                # optimization.
                fit = SARIMAX(y, order=(p,1,q), seasonal_order=(P,1,Q,season)).fit(disp=False, maxiter=50)
            # Check whether the numerical optimizer reported successful convergence.
            # STUDY L37: mle_retvals is the optimizer result dictionary. The default False treats a
            # missing convergence flag as not converged.
            converged = bool(fit.mle_retvals.get('converged', False))
            # Keep candidates with a defined AIC and convergence, except Original mode also accepts
            # nonconverged fits.
            # STUDY L40: pd.notna tests whether AIC is defined. Fast and Advanced require
            # convergence; Original notebook is allowed to retain an unconverged candidate.
            if pd.notna(fit.aic) and (converged or mode=='Original notebook'):
                # Record the model's score and orders for later inspection.
                # STUDY L42: Each score row records the exact candidate orders and convergence flag,
                # not only the AIC value.
                scores.append((fit.aic,p,q,P,Q,converged))
                # Replace the current best candidate if this candidate has a lower AIC.
                # STUDY L44: best starts as None, so the first eligible candidate is accepted. Later
                # eligible models replace it only if AIC decreases.
                if best is None or fit.aic < best.aic:
                    # Keep the fitted model object, not just its numerical score.
                    best = fit
        # STUDY L47: Catch expected numerical/model fitting exceptions so a failed specification
        # does not prevent all other candidates from being tried.
        except (ValueError, ArithmeticError, RuntimeError):
            # Intentionally do nothing for a failed candidate.
            pass
        # Notify the interface of the fraction of candidates attempted.
        # STUDY L51: Test whether a callback was supplied before calling it. Progress is a fraction
        # between 0 and 1 of all candidates attempted.
        if progress: progress((i+1)/len(orders))
    # Stop if no usable model was found.
    # STUDY L53: If all candidates fail, stop with a clear error rather than trying to forecast with
    # None.
    if best is None: raise ValueError('No suitable model fitted. Try a longer historical period.')
    # Original mode overrides the seasonal orders after the candidate search.
    if mode=='Original notebook':
        # Reproduce the notebook's final fixed seasonal specification.
        # Refit with the selected ordinary orders and the notebook's fixed seasonal (0,1,1,4)
        # specification.
        # STUDY L59: Original notebook mode performs this extra seasonal refit after the search, so
        # its final specification may differ from the best-AIC row.
        best = SARIMAX(y, order=best.model.order, seasonal_order=(0,1,1,4)).fit(disp=False)
    # Return the fitted model and a table ranked by AIC; Original mode's final refit is not
    # necessarily the top table entry.
    # STUDY L62: Convert the score tuples into a labeled table, sort by AIC, and return it alongside
    # the fitted model.
    return best, pd.DataFrame(scores, columns=['AIC','p','q','P','Q','converged']).sort_values('AIC')


# STUDY L65: Input model is already fitted; months is the forecast horizon. No model-selection work
# is performed here.
def predict(model, months):
    # Ask the fitted model to predict the requested number of future monthly steps.
    # Forecast steps are months because the input uses a regular monthly index.
    # STUDY L68: get_forecast returns an object including predictions and information needed for the
    # model-based intervals.
    result = model.get_forecast(steps=months)
    # Compute nominal 95% model-based prediction intervals (alpha = 0.05).
    # STUDY L70: A nominal 95% interval uses alpha=0.05. It is an uncertainty estimate conditional
    # on the model, not a guaranteed future range.
    interval = result.conf_int(alpha=.05)
    # Hydrological quantities cannot be negative; disclose this truncation.
    # Return predictions and interval bounds, clipping negative values to zero. Clipping changes the
    # interval properties.
    # STUDY L74: Return a DataFrame with an automatically aligned monthly index and three named
    # columns. iloc[:,0] and iloc[:,1] select the two interval endpoints by position.
    return pd.DataFrame({'forecast':result.predicted_mean.clip(lower=0), 'lower_95':interval.iloc[:,0].clip(lower=0), 'upper_95':interval.iloc[:,1].clip(lower=0)})
