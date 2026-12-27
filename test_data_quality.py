# HydroForecast v1.5.0: personal study edition (comment-only annotation).
# Each STUDY L<number> note refers to that line in the original v1.5.0 file.
# Original source statements and existing comments are retained without edits.
# Added comments explain programming syntax, data flow and scientific interpretation.
# See STUDY_README.md for the module order and verification details.

# STUDY L1: MODULE PURPOSE: verify key data-quality behavior using reproducible, small test cases.
# pytest discovers functions whose names start with test_. No live API calls are needed.
import pandas as pd
# STUDY L2: NumPy supplies an approximate floating-point comparison for the sample mean.
import numpy as np
# STUDY L3: pytest provides the test runner and an assertion context for expected errors.
import pytest
# STUDY L4: Import the actual production functions rather than duplicate their logic in the tests.
from data_quality import monthly_quality, csv_monthly, contiguous_usable
# STUDY L5: parse_daily processes an in-memory example of USGS features.
from usgs_api import parse_daily


# STUDY L8: Test a leap-year February with one missing and one invalid observation.
def test_leap_month_and_day_coverage():
    # STUDY L9: Create an inclusive daily calendar spanning three months; February 2020 has 29 days.
    dates=pd.date_range("2020-01-01","2020-03-31")
    # STUDY L10: Assign a constant value of 5 to all dates, then deliberately remove February 15.
    daily=pd.Series(5.,index=dates).drop(pd.Timestamp("2020-02-15"))
    # STUDY L11: Assign a negative value to a different date to simulate an invalid received
    # observation.
    daily.loc["2020-02-16"]=-1
    # STUDY L12: Calculate monthly quality at 90% coverage using a fixed today value for
    # reproducibility.
    y,q=monthly_quality(daily,dates[0],dates[-1],.90,today="2021-01-01")
    # STUDY L13: Check that the denominator includes leap day.
    assert q.loc["2020-02-01","expected_days"]==29
    # STUDY L14: 29 expected - 1 missing - 1 invalid = 27 valid days.
    assert q.loc["2020-02-01","valid_days"]==27
    # STUDY L15: Check that the absent day is counted as missing rather than invalid.
    assert q.loc["2020-02-01","missing_days"]==1
    # STUDY L16: Check that the received negative value is counted as invalid rather than missing.
    assert q.loc["2020-02-01","invalid_days"]==1
    # STUDY L17: All three means are 5 and February still meets 90% coverage; no values are
    # fabricated.
    assert contiguous_usable(y).eq(5).all()
    # STUDY L18: Repeat using 100% coverage, so February becomes unusable.
    y,q=monthly_quality(daily,dates[0],dates[-1],1,today="2021-01-01")
    # STUDY L19: pytest.raises passes only if the expected exception is raised and matches the given
    # text.
    with pytest.raises(ValueError,match="interior gap"):
        # STUDY L20: The unusable February is between usable months, so continuity must fail.
        contiguous_usable(y)


# STUDY L23: Test that explicitly requested partial boundaries and an unfinished current month are
# rejected.
def test_requested_boundaries_and_unfinished():
    # STUDY L24: The sample begins on January 2 and ends on April 15.
    dates=pd.date_range("2020-01-02","2020-04-15")
    # STUDY L25: The current date is set to April 20; the observation value is constant.
    y,q=monthly_quality(pd.Series(2.,index=dates),dates[0],dates[-1],today="2020-04-20")
    # STUDY L26: Only February and March are complete, continuous usable months.
    assert list(contiguous_usable(y).index)==list(pd.date_range("2020-02-01","2020-03-01",freq="MS"))
    # STUDY L27: January is partial because the requested first date was not January 1.
    assert q.status.iloc[0]=="Partial requested boundary"
    # STUDY L28: April is unfinished; that status takes precedence over partial boundary status.
    assert q.status.iloc[-1]=="Unfinished or future month"


# STUDY L31: Test that missing monthly CSV values are explicit gaps and duplicate calendar months
# are rejected.
def test_monthly_csv_and_duplicates():
    # STUDY L32: Two supplied values skip February 2019; the January date is not a month-start date.
    f=pd.DataFrame({"date":["2019-01-15","2019-03-01"],"observed":[1,5]})
    # STUDY L33: Normalize and assess the two values as monthly observations.
    y,q=csv_monthly(f,"Monthly observations")
    # STUDY L34: The inserted February row should be marked Missing month.
    assert q.status.iloc[1]=="Missing month"
    # STUDY L35: Require the continuity helper to reject the missing interior month.
    with pytest.raises(ValueError,match="interior gap"):
        contiguous_usable(y)
    # STUDY L37: Concatenating the same CSV with itself duplicates months, which should be rejected.
    with pytest.raises(ValueError,match="duplicate months"):
        csv_monthly(pd.concat([f,f]),"Monthly observations")


# STUDY L41: Test the real archived Trinity River at Dallas daily sample included with the app.
def test_sample():
    # STUDY L42: The relative path expects pytest to run from the app's project folder (with the
    # original CSV).
    f=pd.read_csv("HydroForecast_sample_USGS_daily_2015_2024.csv")
    # STUDY L43: Aggregate the daily file to monthly data and compute its report.
    y,q=csv_monthly(f,"Daily observations")
    # STUDY L44: Ten years from 2015 through 2024 contain 3,653 days and 120 months; assert both.
    assert len(f)==3653 and len(contiguous_usable(y))==120
    # STUDY L45: Every month in this fixed sample should have 100% valid-day coverage.
    assert q.coverage_pct.eq(100.).all()
    # STUDY L46: Compare the first monthly observation with the independently calculated January
    # 2015 daily mean. np.isclose allows tiny floating-point differences.
    assert np.isclose(y.iloc[0],f.loc[f.date.str.startswith("2015-01"),"observed"].mean())


# STUDY L49: Test that the USGS parser chooses one measurement series and prefers a marked-approved
# duplicate.
def test_series_selection_and_deduplication():
    # STUDY L50: This helper creates one fake GeoJSON feature with chosen date, value, series ID and
    # approval text.
    def row(d,v,s,approval="Approved"):
        # STUDY L51: Return a dictionary shaped like the properties of a real feature. No HTTP
        # request is performed.
        return {"properties":{"time":d,"value":v,"time_series_id":s,"unit_of_measure":"ft^3/s","approval_status":approval}}
    # STUDY L52: Series a contains three distinct dates and a duplicate January 1; series b has one
    # date.
    daily,meta=parse_daily([
        row("2020-01-01",100,"a","Provisional"),row("2020-01-01",5,"a"),
        row("2020-01-02",10,"a"),row("2020-01-03",20,"a"),row("2020-01-04",30,"b")])
    # STUDY L55: The selected approved record has value 5 rather than the provisional value of 100;
    # the other series is not mixed in.
    assert list(daily)==[5,10,20]
    # STUDY L56: Check the selected series identifier in the returned provenance.
    assert meta["usgs_time_series_id"]=="a"
    # STUDY L57: Exactly one duplicate was removed from the selected series. This is the last test
    # assertion.
    assert meta["usgs_duplicate_records_removed"]==1
