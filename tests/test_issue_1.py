import ast
import json
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from lunardate import LunarDate

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ics_create import Icswriter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CALENDER_PATH = ROOT / "calender.json"
SCRATCH_BASE = Path(r"F:\DeepSeek WOKR\work\pytest-scratch-lunar")

# 29 complete ordinary lunar months restored into calender.json.
# Each of these (year, month) pairs is the ordinary month sharing its number with
# that lunar year's leap month (so both ordinary and leap month had been dropped),
# including 2099 month 2 (20990220-20990321, fully inside 20210101-20991231).
REPAIRED_TARGETS = [
    (2023, 2), (2025, 6), (2028, 5), (2031, 3), (2033, 11), (2036, 6),
    (2039, 5), (2042, 2), (2044, 7), (2047, 5), (2050, 3), (2052, 8),
    (2055, 6), (2058, 4), (2061, 3), (2063, 7), (2066, 5), (2069, 4),
    (2071, 8), (2074, 6), (2077, 4), (2080, 3), (2082, 7), (2085, 5),
    (2088, 4), (2090, 8), (2093, 6), (2096, 4), (2099, 2),
]


def ymd(d):
    return d.strftime("%Y%m%d")


def parse_ymd(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


def lunar_solar(year, month, day, leap=False):
    return ymd(LunarDate(year, month, day, is_leap_month=leap).to_solar_date())


def load_calendar():
    return json.loads(CALENDER_PATH.read_text(encoding="utf-8"))


def dtstarts(ics_text):
    return re.findall(r"(?m)^DTSTART;VALUE=DATE:(\d{8})$", ics_text)


@pytest.fixture
def tmp_path():
    # pytest's default basetemp fell back to the repository cwd on this machine,
    # so explicitly isolate scratch .ics output outside the repository and clean
    # it up after each test.
    SCRATCH_BASE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="case_", dir=str(SCRATCH_BASE)) as directory:
        path = Path(directory)
        assert ROOT not in path.parents
        yield path


@pytest.fixture(scope="module")
def calendar_data():
    return load_calendar()


def test_issue_1_default_50_year_ordinary_june_and_2025_anchors(tmp_path, calendar_data):
    ics = Icswriter(file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "june_d1"))
    assert ics.year == 50
    assert ics.run("阿六", 6, 1) is None
    text_d1 = (tmp_path / "june_d1" / "阿六.ics").read_text(encoding="utf-8")
    dates_d1 = dtstarts(text_d1)
    expected_d1 = [lunar_solar(y, 6, 1) for y in range(2021, 2071)]
    assert dates_d1 == expected_d1
    assert len(dates_d1) == 50
    assert text_d1.count("BEGIN:VEVENT\n") == 50
    assert text_d1.count("END:VEVENT\n") == 50
    assert text_d1.count("SUMMARY:阿六生日\n") == 50
    assert text_d1.startswith("BEGIN:VCALENDAR\nPRODID:-//Google Inc//Google Calendar 70.9054//EN\nVERSION:2.0\n")
    assert text_d1.endswith("END:VCALENDAR\n")

    # Hong Kong Observatory 2025 official table hard anchors (no oracle needed).
    assert dates_d1[2025 - 2021] == "20250625"
    assert "DTSTART;VALUE=DATE:20250625\nDTEND;VALUE=DATE:20250626\n" in text_d1
    assert "DTSTART;VALUE=DATE:20250725\n" not in text_d1
    assert "20250725" not in calendar_data["2025"]["6"].values()

    ics_d15 = Icswriter(file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "june_d15"))
    assert ics_d15.run("阿六十五", 6, 15) is None
    text_d15 = (tmp_path / "june_d15" / "阿六十五.ics").read_text(encoding="utf-8")
    dates_d15 = dtstarts(text_d15)
    assert dates_d15 == [lunar_solar(y, 6, 15) for y in range(2021, 2071)]
    assert dates_d15[2025 - 2021] == "20250709"
    assert "DTSTART;VALUE=DATE:20250725\n" not in text_d15

    ics_d29 = Icswriter(file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "june_d29"))
    assert ics_d29.run("阿六廿九", 6, 29) is None
    dates_d29 = dtstarts((tmp_path / "june_d29" / "阿六廿九.ics").read_text(encoding="utf-8"))
    assert dates_d29 == [lunar_solar(y, 6, 29) for y in range(2021, 2071)]
    assert dates_d29[2025 - 2021] == "20250723"


def test_issue_1_default_50_year_month_2_and_2023_anchor(tmp_path):
    ics = Icswriter(file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "m2_d1"))
    ics.run("二月一", 2, 1)
    text = (tmp_path / "m2_d1" / "二月一.ics").read_text(encoding="utf-8")
    dates = dtstarts(text)
    assert dates == [lunar_solar(y, 2, 1) for y in range(2021, 2071)]
    assert len(dates) == 50
    assert dates[2023 - 2021] == "20230220"
    # Leap month 2 of 2023 starts 2023-03-22 and must not be ordinary month 2.
    assert lunar_solar(2023, 2, 1, True) == "20230322"
    assert "DTSTART;VALUE=DATE:20230322\n" not in text


@pytest.mark.parametrize("year,month", REPAIRED_TARGETS)
def test_issue_1_repaired_months_run_oracle_and_leap_separation(year, month, tmp_path, calendar_data):
    span = year - 2020
    ics = Icswriter(year=span, file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / f"out_{year}_{month}"))
    ics.run(f"p_{year}_{month}", month, 15)
    path = tmp_path / f"out_{year}_{month}" / f"p_{year}_{month}.ics"
    text = path.read_text(encoding="utf-8")
    dates = dtstarts(text)
    expected = [lunar_solar(y, month, 15) for y in range(2021, year + 1)]
    assert dates == expected
    assert len(dates) == span
    assert text.count("BEGIN:VEVENT\n") == span
    assert dates[-1] == calendar_data[str(year)][str(month)]["15"] == lunar_solar(year, month, 15)

    block = calendar_data[str(year)][str(month)]
    assert list(block.keys()) == [str(d) for d in range(1, len(block) + 1)]
    assert len(block) in (29, 30)
    values = list(block.values())
    for day_str, value in block.items():
        assert value == lunar_solar(year, month, int(day_str), False)
    for earlier, later in zip(values, values[1:]):
        assert parse_ymd(later) - parse_ymd(earlier) == timedelta(days=1)

    # Explicit leap-month distinction: is_leap_month=True dates are a separate month
    # and are omitted from calender.json per its existing ordinary-month-only schema.
    leap_days = {}
    for day_num in range(1, 31):
        try:
            leap_days[str(day_num)] = lunar_solar(year, month, day_num, True)
        except ValueError:
            continue
    assert len(leap_days) in (29, 30)
    assert set(block.values()).isdisjoint(leap_days.values())
    assert block["1"] != leap_days["1"]

    # Boundary continuity with untouched neighboring ordinary months.
    prev_last = next(reversed(calendar_data[str(year)][str(month - 1)].values()))
    next_first = calendar_data[str(year)][str(month + 1)]["1"]
    assert parse_ymd(block["1"]) - parse_ymd(prev_last) == timedelta(days=1)
    assert parse_ymd(values[-1]) + timedelta(days=1) == parse_ymd(leap_days["1"])
    assert parse_ymd(leap_days[next(reversed(leap_days))]) + timedelta(days=1) == parse_ymd(next_first)


def test_issue_1_day30_run_on_consecutive_big_months(tmp_path):
    # run() loops i in range(2021, 2021 + self.year); lunar months 2021-2024 of
    # month 5 all have day 30 (lunar 2025 month 5 has only 29 days, untouched).
    for y in range(2021, 2025):
        assert lunar_solar(y, 5, 30)
    ics = Icswriter(year=4, file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "day30"))
    ics.run("五月三十", 5, 30)
    text = (tmp_path / "day30" / "五月三十.ics").read_text(encoding="utf-8")
    assert dtstarts(text) == [lunar_solar(y, 5, 30) for y in range(2021, 2025)]
    assert text.count("BEGIN:VEVENT\n") == 4


def test_issue_1_original_months_no_regression(tmp_path, calendar_data):
    may = calendar_data["2025"]["5"]
    july = calendar_data["2025"]["7"]
    assert may == {
        "1": "20250527", "2": "20250528", "3": "20250529", "4": "20250530",
        "5": "20250531", "6": "20250601", "7": "20250602", "8": "20250603",
        "9": "20250604", "10": "20250605", "11": "20250606", "12": "20250607",
        "13": "20250608", "14": "20250609", "15": "20250610", "16": "20250611",
        "17": "20250612", "18": "20250613", "19": "20250614", "20": "20250615",
        "21": "20250616", "22": "20250617", "23": "20250618", "24": "20250619",
        "25": "20250620", "26": "20250621", "27": "20250622", "28": "20250623",
        "29": "20250624",
    }
    assert july["1"] == "20250823"
    assert july["15"] == "20250906"
    assert july["29"] == "20250920"
    assert july["30"] == "20250921"
    assert len(july) == 30

    ics_may = Icswriter(year=5, file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "may"))
    ics_may.run("五月十五", 5, 15)
    may_text = (tmp_path / "may" / "五月十五.ics").read_text(encoding="utf-8")
    assert dtstarts(may_text) == [calendar_data[str(y)]["5"]["15"] for y in range(2021, 2026)]
    assert may_text.count("SUMMARY:五月十五生日\n") == 5

    ics_jul = Icswriter(year=5, file_loc=str(CALENDER_PATH), save_dir=str(tmp_path / "jul"))
    ics_jul.run("七月十五", 7, 15)
    jul_text = (tmp_path / "jul" / "七月十五.ics").read_text(encoding="utf-8")
    assert dtstarts(jul_text) == [calendar_data[str(y)]["7"]["15"] for y in range(2021, 2026)]
    assert jul_text.count("BEGIN:VEVENT\n") == 5

    assert ics_may.run("非法月", 13, 1) == "error"
    assert ics_may.run("非法日", 5, 31) == "error"
    assert not (tmp_path / "may" / "非法月.ics").exists()
    assert not (tmp_path / "may" / "非法日.ics").exists()


def test_issue_1_coverage_boundaries_and_generator_dependencies_unchanged(calendar_data):
    data = calendar_data
    assert list(data.keys()) == [str(y) for y in range(2020, 2100)]
    assert list(data["2025"].keys()) == [str(m) for m in range(1, 13)]
    for year in range(2021, 2099):
        assert list(data[str(year)].keys()) == [str(m) for m in range(1, 13)]

    # Known non-target items deliberately left untouched and disclosed:
    # 1) 2020 months 1-10 are entirely before the file's 20210101 Gregorian start.
    assert list(data["2020"].keys()) == ["11", "12"]
    assert data["2020"]["11"]["18"] == "20210101"
    assert data["2020"]["12"]["1"] == "20210113"
    for m in range(1, 11):
        valid = []
        for d in range(1, 31):
            try:
                valid.append(lunar_solar(2020, m, d))
            except ValueError:
                pass
        assert len(valid) in (29, 30)
        assert valid[-1] < "20210101"

    # 2) 2099 original "12" block holds 20991212-20991231 (lunar 11/1-11/20 per HKO);
    #    kept byte-identical, and "11" is not duplicated into overlapping dates.
    assert "11" not in data["2099"]
    assert data["2099"]["12"]["1"] == "20991212"
    assert data["2099"]["12"]["20"] == "20991231"
    assert len(data["2099"]["12"]) == 20

    # HKO 2033 and 2099 hard anchors for other repaired special months.
    assert data["2033"]["11"]["1"] == "20331122"
    assert data["2033"]["11"]["30"] == "20331221"
    assert "20331222" not in data["2033"]["11"].values()
    assert data["2099"]["2"]["1"] == "20990220"
    assert data["2099"]["2"]["30"] == "20990321"
    assert "20990322" not in data["2099"]["2"].values()

    # lunardate is an offline oracle only, never a runtime dependency of the tool.
    source = (ROOT / "ics_create.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module)
    assert sorted(imported) == ["json", "os"]
    assert "lunardate" not in source
    assert "for i in range(2021, 2021 + self.year):" in source
    assert "data = self.jsondata[str(i)][str(month)][str(day)]" in source

    # No .ics files leaked into the repository directory.
    assert list(ROOT.rglob("*.ics")) == []
