# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# STUDY L1: MODULE PURPOSE: build a calendar-aware quality report and a regular monthly series. Data
# completeness is evaluated before forecasting, not after fitting the model.
"""Calendar-aware quality checks for monthly hydrological modeling."""
# STUDY L2: Future annotation behavior is enabled for this module.
from __future__ import annotations

# STUDY L4: math is imported in the original release; this module currently performs the threshold
# rounding with NumPy.
import math
# STUDY L5: NumPy supplies finite-value checks and ceiling (round up to a whole day).
import numpy as np
# STUDY L6: pandas handles dates, calendar months, tables and missing observations.
import pandas as pd


# STUDY L9: Helper: normalize a date to the first day of its calendar month.
def _month(value):
    # STUDY L10: Convert to a Timestamp, then a monthly Period, then its start timestamp (for
    # example, 2024-02-17 becomes 2024-02-01).
    return pd.Timestamp(value).to_period("M").to_timestamp()


# STUDY L13: Helper: convert daily date labels to midnight while preserving each recorded local
# calendar date.
def _day_index(values):
    # The supported daily format is a calendar date; keep the date in its
    # recorded local offset, rather than shifting measurements across days.
    # STUDY L16: The list comprehension converts each supplied date to a pandas Timestamp.
    dates = [pd.Timestamp(x) for x in values]
    # STUDY L17: any returns True if any date is missing or unparseable as NaT; the function refuses
    # an incomplete date index.
    if any(pd.isna(x) for x in dates):
        raise ValueError("All observation dates must be valid.")
    # STUDY L19: Remove timezone information without moving the local calendar day, and normalize to
    # midnight. Return a date index used to align observations.
    return pd.DatetimeIndex([x.tz_localize(None).normalize() if x.tz is not None
                             else x.normalize() for x in dates])


# STUDY L23: Main daily-quality function. Inputs are a Series indexed by day, start/end dates and a
# coverage fraction such as 0.90. Keyword-only settings distinguish online requests from CSV and
# allow deterministic tests.
def monthly_quality(daily, start, end, min_coverage=0.90, *, requested_boundaries=True, today=None):
    """Return a monthly series plus transparent counts that include unavailable months.

    For online retrieval, requested partial boundary months are excluded.
    Daily CSV has no explicit requested interval, so its boundary months are
    judged using their observed day coverage. All unfinished calendar months
    are excluded. No missing observations are filled.
    """
    # STUDY L31: Only a positive threshold at or below 1 (100%) is valid for this function.
    if not 0 < min_coverage <= 1:
        raise ValueError("Minimum coverage must be between 0 and 100%.")
    # STUDY L33: Normalize start and end to local midnight for inclusive date filtering.
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    # STUDY L34: Reject a reversed interval before generating calendar dates.
    if start > end:
        raise ValueError("Invalid historical data range.")
    # STUDY L36: Find the first day of the current month. The optional today parameter lets
    # automated tests specify a fixed date.
    current = _month(pd.Timestamp.today() if today is None else today)
    # STUDY L37: Generate every month start in the requested interval, even months with no returned
    # observations. MS stands for month start.
    index = pd.date_range(_month(start), _month(end), freq="MS", name="date")
    # STUDY L38: Build a new numeric Series. Nonnumeric values become NaN, but their dates are
    # retained so the report can count invalid days separately from missing days.
    s = pd.Series(pd.to_numeric(daily, errors="coerce").to_numpy(),
                  index=_day_index(daily.index), name="observed")
    # STUDY L40: One daily value per day is required. Duplicate days would falsely increase reported
    # coverage.
    if s.index.has_duplicates:
        raise ValueError("Duplicate daily dates detected. Provide one daily mean per date.")
    # STUDY L42: Keep dates inside the requested interval and sort ascending.
    s = s.loc[(s.index >= start) & (s.index <= end)].sort_index()
    # STUDY L43: A day is valid only when its value is finite and nonnegative. where preserves the
    # index and masks invalid values with NaN.
    valid = s.where(np.isfinite(s) & (s >= 0))
    # STUDY L44: Group valid values by month; converting day indexes through monthly Periods assigns
    # them to month starts.
    groups = valid.groupby(valid.index.to_period("M").to_timestamp())
    # STUDY L45: Group the original received records too, including invalid values, for a separate
    # count.
    rawgroups = s.groupby(s.index.to_period("M").to_timestamp())
    # STUDY L46: Create the report with the complete monthly calendar as its index.
    q = pd.DataFrame(index=index)
    # STUDY L47: Use the actual number of days in each month, automatically handling leap years.
    q["expected_days"] = index.days_in_month
    # STUDY L48: size counts received rows whether or not the value is valid. Insert zero counts for
    # unreturned months.
    q["received_days"] = rawgroups.size().reindex(index, fill_value=0).astype(int)
    # STUDY L49: count counts only nonmissing valid values. Align it to the same complete month
    # index.
    q["valid_days"] = groups.count().reindex(index, fill_value=0).astype(int)
    # STUDY L50: Invalid days were received but failed the numeric or nonnegative check.
    q["invalid_days"] = q["received_days"] - q["valid_days"]
    # STUDY L51: Missing days were expected on the calendar but not received.
    q["missing_days"] = q["expected_days"] - q["received_days"]
    # STUDY L52: Example: 27 valid days out of 29 gives 93.1% coverage. Denominator is the calendar
    # length, not the count received.
    q["coverage_pct"] = q["valid_days"] / q["expected_days"] * 100
    # STUDY L53: mean skips invalid values; this is an average daily quantity within the month, not
    # a sum or imputation.
    q["mean_valid_days"] = groups.mean().reindex(index)
    # STUDY L54: Start with a default status of Usable, then overwrite it for specific exclusion
    # conditions.
    q["status"] = "Usable"
    # STUDY L55: Zero valid days cannot produce a meaningful average.
    q.loc[q["valid_days"] == 0, "status"] = "No valid observations"
    # STUDY L56: Require at least ceil(expected days * coverage fraction) valid days; subtract a
    # tiny epsilon to avoid floating-point rounding at exact integer thresholds.
    q.loc[(q["valid_days"] > 0) &
          (q["valid_days"] < np.ceil(q["expected_days"]*min_coverage-1e-9)),
          "status"] = "Below minimum coverage"
    # STUDY L59: For explicit online date ranges, exclude partial requested boundary months
    # regardless of achieved coverage.
    if requested_boundaries:
        # STUDY L60: If start is not on day 1, the first requested month is partial.
        if start.day != 1:
            q.loc[index[0], "status"] = "Partial requested boundary"
        # STUDY L62: If end is not on the last calendar day, the last requested month is partial.
        if end.day != end.days_in_month:
            q.loc[index[-1], "status"] = "Partial requested boundary"
    # STUDY L64: Overwrite the status of the current or any future month because daily sources
    # require fully completed months.
    q.loc[q.index >= current, "status"] = "Unfinished or future month"
    # STUDY L65: Convert the status into a True/False mask indicating eligibility.
    q["usable"] = q["status"].eq("Usable")
    # STUDY L66: A usable observed monthly mean is retained; all excluded values are NaN in the
    # modeling series, while diagnostic counts remain in the report.
    q["observed"] = q["mean_valid_days"].where(q["usable"])
    # STUDY L67: Return both the monthly Series (one column of data) and the full DataFrame report.
    return q["observed"].rename("observed"), q


# STUDY L70: For a monthly CSV, accept one supplied monthly value instead of calculating from daily
# observations. Daily coverage cannot be reconstructed.
def monthly_csv_quality(dates, values):
    """Validate one supplied value/month; daily completeness is unknown."""
    # STUDY L72: Normalize input dates to month starts even if the user supplied a date in the
    # middle of the month.
    idx = _day_index(dates).to_period("M").to_timestamp()
    # STUDY L73: Two entries in the same calendar month are not valid monthly input; they might
    # require Daily observations mode instead.
    if idx.has_duplicates:
        raise ValueError("Monthly CSV contains duplicate months. Select Daily observations only for daily records.")
    # STUDY L75: Reject an empty date index.
    if len(idx)==0:
        raise ValueError("The CSV contains no observations.")
    # STUDY L77: Convert input values to numbers and order the values by normalized calendar month.
    s = pd.Series(pd.to_numeric(values, errors="coerce").to_numpy(), index=idx).sort_index()
    # STUDY L78: Create a table with a regular month-start frequency. asfreq inserts any interior
    # months not present in the CSV.
    q = s.to_frame("provided_value").asfreq("MS")
    # STUDY L79: Label the row index date so exports are self-describing.
    q.index.name = "date"
    # STUDY L80: Distinguish an absent month from a supplied but invalid number.
    q["provided_month"] = q.index.isin(idx)
    # STUDY L81: Set the default status before checking exceptions.
    q["status"] = "Usable"
    # STUDY L82: Mark inserted months missing, without inventing values.
    q.loc[~q["provided_month"], "status"] = "Missing month"
    # STUDY L83: Mark supplied nonfinite or negative values invalid. This monthly path does not
    # calculate daily coverage or exclude the current month.
    q.loc[q["provided_month"] & (~np.isfinite(q["provided_value"]) |
                                 (q["provided_value"] < 0)), "status"] = "Invalid monthly value"
    # STUDY L85: Only Usable rows enter the intended modeling series.
    q["usable"] = q["status"].eq("Usable")
    # STUDY L86: Keep the original provided_value in the report and mask unusable values in
    # observed.
    q["observed"] = q["provided_value"].where(q["usable"])
    # STUDY L87: Return the observed series and report separately.
    return q["observed"].rename("observed"), q


# STUDY L90: Public CSV dispatcher: decide whether to use daily aggregation or monthly-input
# validation.
def csv_monthly(frame, frequency, min_coverage=0.90, today=None):
    """Use the existing date/observed schema for both daily and monthly CSV."""
    # STUDY L92: Require both columns, using a set membership check. Other columns can be present
    # but are not used here.
    if not {"date","observed"}.issubset(frame.columns):
        raise ValueError("CSV must contain date and observed columns. Use YYYY-MM-DD dates.")
    # STUDY L94: The file must contain at least one observation row.
    if frame.empty:
        raise ValueError("The CSV contains no observations.")
    # STUDY L96: Monthly input takes the monthly validation path; no second averaging is necessary.
    if frequency == "Monthly observations":
        return monthly_csv_quality(frame["date"], frame["observed"])
    # STUDY L98: Reject unsupported frequency labels rather than assuming daily input.
    if frequency != "Daily observations":
        raise ValueError("Unknown CSV frequency.")
    # STUDY L100: Normalize daily CSV dates before constructing the values Series.
    idx = _day_index(frame["date"])
    # STUDY L101: Convert observed values to numbers; leave invalid values missing in the numeric
    # series.
    daily = pd.Series(pd.to_numeric(frame["observed"], errors="coerce").to_numpy(), index=idx)
    # In a daily CSV the file cannot establish whether a missing boundary day
    # was outside the requested interval, so evaluate all calendar days.
    # STUDY L104: The earliest/latest recorded dates bound the assessment.
    # requested_boundaries=False means the first/last months are judged by full-calendar coverage,
    # not automatically rejected as partial requests.
    return monthly_quality(daily, idx.min(), idx.max(), min_coverage,
                           requested_boundaries=False, today=today)


# STUDY L108: Require a continuous time series so a monthly SARIMA step always represents one
# calendar month.
def contiguous_usable(y):
    """Trim unusable edges explicitly, but never bridge missing interior months."""
    # STUDY L110: Locate the first and last nonmissing usable monthly observations.
    first, last = y.first_valid_index(), y.last_valid_index()
    # STUDY L111: If either is absent, every value was unusable.
    if first is None or last is None:
        raise ValueError("No usable months after data quality checks. Review the quality table.")
    # STUDY L113: Trim unusable edges and explicitly restore monthly spacing.
    series = y.loc[first:last].asfreq("MS")
    # STUDY L114: An intervening NaN represents a gap. Do not collapse the time axis or invent
    # missing streamflow.
    if series.isna().any():
        # STUDY L115: Format missing calendar labels into readable month/year strings.
        gaps = series[series.isna()].index.strftime("%b %Y")
        # STUDY L116: Show at most six examples while reporting the full number of missing months.
        example = ", ".join(gaps[:6])
        # STUDY L117: Raise an error with practical guidance; neighboring values are not used to
        # fill the gaps.
        raise ValueError(f"Your usable history contains {len(gaps)} interior gap(s), e.g. {example}. "
                         "Choose a continuous date range or correct the source data; no imputation is performed.")
    # STUDY L119: Return a regular, contiguous Series named observed.
    return series.rename("observed")
