# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# READER GUIDE: Comments explain the scientific purpose and the Python workflow.
# Lines beginning with # are explanatory notes and are not executed.
# This module is part of HydroForecast; see README.md for setup and module relationships.

# STUDY L5: MODULE PURPOSE: turn already calculated monthly Series and DataFrames into Plotly
# figures and readable display tables. It does not fit models or change the stored scientific
# results.
"""Charts with physical variable names, units and readable forecast intervals."""
# Create interactive scientific charts.
import plotly.graph_objects as go
# STUDY L8: pandas supplies date formatting, offsets and table manipulation.
import pandas as pd

# STUDY L10: Map short metric keys to readable display names.
METRIC_NAMES = {"NSE": "Nash-Sutcliffe efficiency (NSE)", "MAE": "Mean absolute error (MAE)", "RMSE": "Root mean squared error (RMSE)"}
# STUDY L11: Map model and observation names to consistent chart colors (hexadecimal RGB strings).
COLORS = {"SARIMA": "#c65c13", "Persistence": "#777777", "Seasonal naïve": "#008577", "Observed": "#1769aa"}

# STUDY L13: Look up a method's chart color while tolerating the longer annual baseline label.
def model_color(name):
    # STUDY L14: Remove the optional (12 months) suffix, then fall back to neutral gray if the
    # method is not in COLORS.
    return COLORS.get(name.split(" (12 months)")[0], "#777777")

# STUDY L16: Convert the final training month into the human-readable six-month testing period used
# by rolling validation.
def testing_period(origin):
    # Monthly timestamps represent the last training month, not a daily cutoff.
    # STUDY L18: MonthBegin(1) advances to the next month-start, which is the first test month.
    start = pd.Timestamp(origin) + pd.offsets.MonthBegin(1)
    # STUDY L19: Five months after that first test month is the sixth and final test month.
    end = start + pd.DateOffset(months=5)
    # STUDY L20: Format the two dates using abbreviated month names and four-digit years.
    return f"{start:%b %Y} to {end:%b %Y}"

# STUDY L22: Plot in-sample residuals; this is not a holdout test. residuals is a date-indexed
# Series.
def residual_chart(residuals, unit, source):
    # STUDY L23: go.Scatter creates a line trace with dates on x and residual values on y, then
    # go.Figure wraps it as a chart.
    fig = go.Figure(go.Scatter(x=residuals.index, y=residuals, mode="lines", name="Training residual", line=dict(color=COLORS["Observed"])))
    # STUDY L24: Apply shared chart formatting first.
    layout(fig, unit, source, "SARIMA training residuals")
    # STUDY L25: Choose a source-specific physical quantity label, because stream discharge is not
    # land runoff.
    quantity = "discharge" if source.startswith("USGS") else "surface runoff" if source.startswith("NASA") else "observed value"
    # STUDY L26: Replace the generic y-axis title with a residual-specific quantity and unit.
    fig.update_yaxes(title=f"Residual {quantity} ({unit})")
    # STUDY L27: Mark zero with a horizontal dashed line: residuals above/below indicate
    # under/overestimation, respectively.
    fig.add_hline(y=0, line_dash="dash", line_color="#777777")
    # STUDY L28: Return the figure to app.py for display.
    return fig

# STUDY L30: Formatting helper: copy/rename visible metric columns without changing the export data.
def metric_table(frame, unit):
    # Presentation only: keep raw export column names and precision intact.
    # STUDY L32: MAE and RMSE display the observation unit; NSE and percentage coverage use
    # different interpretations.
    names = {"NSE": METRIC_NAMES["NSE"], "MAE": f"{METRIC_NAMES['MAE']} ({unit})", "RMSE": f"{METRIC_NAMES['RMSE']} ({unit})", "Interval coverage (%)": "95% prediction interval coverage (%)"}
    # STUDY L33: Round only columns present in the input, then apply descriptive column names. The
    # operations return a display table rather than writing back the raw scores.
    result = frame.round({k: v for k,v in {"MAE":2,"RMSE":2,"NSE":3,"Interval coverage (%)":1}.items() if k in frame.columns}).rename(columns=names)
    # STUDY L34: Historical experiments have an origin column, whereas basic holdout comparisons do
    # not.
    if "Training ends" in result:
        # STUDY L35: Use the origin to insert a human-readable test period as the second table
        # column.
        result.insert(1, "Historical testing period", result["Training ends"].map(testing_period))
    # STUDY L36: Return the formatted table.
    return result

# STUDY L38: Choose a physically meaningful chart y-axis label based on the source prefix.
def axis_label(unit, source):
    """Identify the physical quantity, not just its unit."""
    # Choose the physical variable label according to the source; runoff is not river discharge.
    # STUDY L41: The nested conditional expression selects one of three variable names.
    variable = 'Monthly mean river discharge' if source.startswith('USGS') else 'Monthly mean surface runoff' if source.startswith('NASA') else 'Monthly observed value'
    # Include the measurement unit in the axis label.
    return f'{variable} ({unit})'

# STUDY L45: Apply consistent formatting to a figure object regardless of the plot type.
def layout(fig, unit, source, title):
    # Set the chart title, axes, white theme and shared hover display.
    # STUDY L47: hovermode='x unified' groups values at a date in one tooltip; the template gives
    # the figure a white background.
    fig.update_layout(title=title, yaxis_title=axis_label(unit,source), xaxis_title='Calendar month (year and month)', template='plotly_white', hovermode='x unified')
    # Display abbreviated month/year ticks and full month names when hovering.
    # STUDY L49: The abbreviated tick labels reduce visual clutter without changing the underlying
    # timestamps.
    fig.update_xaxes(tickformat='%b %Y', hoverformat='%B %Y')
    # Send the configured chart back to the caller.
    return fig

# The historical chart uses the same physical axis conventions as forecast charts.
# STUDY L54: Create a historical chart from the monthly series and optional location label.
def historical_chart(observed, unit, source, location=''):
    # Draw historical values as a blue line against their calendar dates.
    # STUDY L56: Plot dates from the Series index, not row positions, so the x-axis represents real
    # calendar time.
    fig=go.Figure(go.Scatter(x=observed.index,y=observed, name='Observed',mode='lines',line=dict(color='#1769aa')))
    # Apply common formatting before returning the chart.
    return layout(fig,unit,source,'Historical monthly observations | '+location)

# STUDY L60: Create both forecasting and validation charts using the same historical/forecast input
# structure.
def chart(observed, forecast, unit, title, source=''):
    # Create an empty interactive Plotly chart.
    fig=go.Figure()
    # Draw the historical observations as a blue line.
    # STUDY L64: Observed data are an existing Series, while forecast is a table with
    # forecast/lower_95/upper_95 columns.
    fig.add_scatter(x=observed.index,y=observed,name='Observed',mode='lines',line=dict(color='#1769aa'))
    # Add the invisible lower boundary of the uncertainty band.
    # STUDY L66: Hide the lower-bound line by giving it zero width. This trace must precede the
    # upper-bound trace for tonexty filling.
    fig.add_scatter(x=forecast.index,y=forecast.lower_95,mode='lines',line=dict(width=0),showlegend=False,hoverinfo='skip')
    # Fill the area between the lower and upper boundaries to show nominal uncertainty.
    # STUDY L68: The upper bound uses fill='tonexty' to shade down to the preceding lower bound,
    # giving a translucent model interval.
    fig.add_scatter(x=forecast.index,y=forecast.upper_95,mode='lines',fill='tonexty',fillcolor='rgba(230,120,35,0.20)',line=dict(width=0),name='95% model interval',hoverinfo='skip')
    # Draw orange dashed predictions with markers and show forecast and bounds in hover text.
    # STUDY L70: Attach the two forecast bounds as custom hover data. Plotly formats values to two
    # decimals; the raw values remain in the input DataFrame.
    fig.add_scatter(x=forecast.index,y=forecast.forecast,name='SARIMA forecast',mode='lines+markers',line=dict(color='#c65c13',dash='dash'),customdata=forecast[['lower_95','upper_95']].to_numpy(),hovertemplate='Forecast: %{y:,.2f}<br>Lower: %{customdata[0]:,.2f}<br>Upper: %{customdata[1]:,.2f}<extra></extra>')
    # Apply common formatting before returning the chart.
    return layout(fig,unit,source,title)


# STUDY L75: Create grouped bars comparing one selected metric on the same historical periods.
def rolling_metric_chart(scores, metric, unit):
    """Compare methods on identical historical forecast origins."""
    # STUDY L77: Start with an empty Figure, then add a separate trace for each method.
    fig=go.Figure()
    # STUDY L78: Group scores by Model, keeping the input group order.
    for name, group in scores.groupby('Model',sort=False):
        # STUDY L79: Each bar uses the corresponding testing-period label and metric value. Hover
        # precision is three decimals for NSE and two for other metrics.
        fig.add_bar(x=group['Training ends'].map(testing_period),y=group[metric],name=name,marker_color=model_color(name),hovertemplate='%{x}<br>%{y:,.3f}<extra>%{fullData.name}</extra>' if metric=='NSE' else '%{x}<br>%{y:,.2f}<extra>%{fullData.name}</extra>')
    # STUDY L80: Set grouped bars to compare models side-by-side. NSE is dimensionless, MAE/RMSE
    # carry the observation unit.
    fig.update_layout(template='plotly_white',barmode='group',title=METRIC_NAMES[metric]+' across historical validation periods',xaxis_title='Historical testing period',yaxis_title=METRIC_NAMES[metric]+' (dimensionless)' if metric=='NSE' else f'{METRIC_NAMES[metric]} ({unit})')
    # STUDY L81: Explicit category ordering puts historical periods in chronological order.
    fig.update_xaxes(type='category', categoryorder='array', categoryarray=[testing_period(x) for x in sorted(scores['Training ends'].unique())])
    # STUDY L82: Place the horizontal legend below the plot and add bottom margin to preserve
    # readability.
    fig.update_layout(legend=dict(orientation='h',y=-0.28),margin=dict(b=150))
    # STUDY L83: NSE can be negative, so show zero as the retrospective reference.
    if metric=='NSE': fig.add_hline(y=0,line_dash='dash',line_color='#777777')
    # STUDY L84: Return the chart without changing the underlying score table.
    return fig


# STUDY L87: Build a dated predictions chart for one historical testing window already selected by
# app.py.
def rolling_prediction_chart(detail, unit, source):
    """Show actual observations and each historical forecast without refitting."""
    # STUDY L89: Start an empty chart.
    fig=go.Figure()
    # STUDY L90: First add the hidden lower-interval trace.
    fig.add_scatter(x=detail.Month,y=detail.lower_95,line=dict(width=0),showlegend=False)
    # STUDY L91: Add the upper-interval trace and shade the space between the two.
    fig.add_scatter(x=detail.Month,y=detail.upper_95,line=dict(width=0),fill='tonexty',fillcolor='rgba(198,92,19,0.20)',name='Nominal 95% SARIMA interval')
    # STUDY L92: A list of (column, display-name) tuples determines which four time series to plot.
    for key,name in [('Observed','Observed'),('forecast','SARIMA'),('Persistence','Persistence'),('Seasonal naïve','Seasonal naïve')]:
        # STUDY L93: Use the Month column as calendar time, the chosen method's values on y, and the
        # shared color convention.
        fig.add_scatter(x=detail.Month,y=detail[key],name=name,mode='lines+markers',line=dict(color=model_color(name)))
    # STUDY L94: Apply the common axis and hover formatting, returning the final chart object.
    return layout(fig,unit,source,'Historical predictions versus observations')
