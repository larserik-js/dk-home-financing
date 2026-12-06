"""Historical price development of Danish homes by area, from Boliga.

Fetches Boliga's history of prices per m² for each of its area codes
(postal areas and municipalities), for houses (parcel- og rækkehuse) and
owner-occupied flats (ejerlejligheder), in parallel threads. Each response is
cached as parquet in the user cache directory for 30 days. For each area
and property type it computes the total change and the geometric average
annual change, and writes them, sorted by the average, to
`outputs/real_estate_returns.csv`.

Run from the repo root: `uv run python scripts/real_estate_returns.py`.
"""

from concurrent.futures import ThreadPoolExecutor
import csv
from functools import cached_property
import hashlib
import os
import pathlib
import re
import requests
import time

from bs4 import BeautifulSoup, Tag
import numpy as np
from numpy.typing import NDArray
import pandas as pd
from platformdirs import user_cache_dir

from dk_home_financing.output import OutputManager


class _FetchError(Exception):
    """Raised when fetching data from Boliga fails."""

    pass


def _get_area_codes() -> NDArray[np.int64]:
    # Values in range 1000-1999
    postal_codes = np.arange(21000, 30000, 1)
    commune_identifiers = np.arange(71000, 80000, 1)
    area_codes = np.concatenate([postal_codes, commune_identifiers])
    return area_codes


class _Cache:
    def __init__(self, ttl_days: float) -> None:
        self._ttl_seconds = ttl_days * 86400

    @cached_property
    def cache_dir(self) -> pathlib.Path:
        cache_dir = pathlib.Path(user_cache_dir("dk_home_financing"))
        cache_dir.mkdir(exist_ok=True)
        return cache_dir

    def make_cache_path(self, cache_key_source: str) -> pathlib.Path:
        cache_key = hashlib.sha256(cache_key_source.encode()).hexdigest()
        cache_path = self.cache_dir / f"{cache_key}.parquet"
        return cache_path

    def is_fresh(self, cache_path: pathlib.Path) -> bool:
        if not cache_path.exists():
            return False
        mtime = os.path.getmtime(cache_path)
        return (time.time() - mtime) < self._ttl_seconds


def _fetch_html(
    prepared_req: requests.models.PreparedRequest,
) -> BeautifulSoup:
    with requests.Session() as session:
        response = session.send(prepared_req)
        response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def _find_section_heading(soup: BeautifulSoup) -> Tag:
    """
    Find the <h3> heading for the target section:
    Something like 'Udvikling i ...'.
    """
    for h3 in soup.find_all("h3"):
        if "Udvikling i" in h3.get_text():
            return h3
    raise RuntimeError('Could not find section <h3> containing "Udvikling i"')


def _extract_area_name(heading: Tag) -> str:
    area_name = heading.text.split(" for ", 1)[1]
    area_name = area_name.rstrip()
    return area_name


def _parse_header_row(header_span: Tag) -> list[str]:
    """
    Extracts the column names from the header <span>.
    """
    return [elem.get_text(strip=True) for elem in header_span.find_all()]


def _parse_data_rows(header_span: Tag) -> list[list[str]]:
    """
    Extracts all rows after the header <span>.
    Rows are in subsequent <div> elements until the next <h3>.
    """
    rows = []

    for div in header_span.find_all_next("div"):
        # Stop when we reach the next section
        next_heading = div.find_previous_sibling("h3")
        if next_heading and next_heading != header_span.find_previous("h3"):
            break

        # Extract text from children
        cols = [elem.get_text(strip=True) for elem in div.find_all()]

        # Only include non-empty rows
        if cols:
            rows.append(cols)

    return rows


def _fetch_boliga_price_dev(
    prepared_req: requests.models.PreparedRequest,
) -> tuple[str, list[list[str]]]:
    """
    Fetches and structures the 'Udvikling i ...' data from Boliga.
    Returns the area name and a list of rows, where each row is a list of
    cell values.
    """
    soup = _fetch_html(prepared_req)

    heading = _find_section_heading(soup)
    area_name = _extract_area_name(heading)

    header_span = heading.find_next("span")
    if header_span is None:
        raise RuntimeError("Could not find the header <span> after <h3>.")

    header = _parse_header_row(header_span)
    rows = _parse_data_rows(header_span)

    header_and_rows = [header] + rows

    return area_name, header_and_rows


def _is_eligible(row: list[str], pattern: re.Pattern[str]) -> bool:
    is_eligible = pattern.match(row[0]) is not None
    return is_eligible


def _filter_rows(rows: list[list[str]]) -> list[list[str]]:
    pattern = re.compile(r"^\d\.\s[a-z]{2}\s\d{4}$")
    filtered_rows = [row for row in rows if _is_eligible(row, pattern)]
    return filtered_rows


class _DataFrameBuilder:
    def __init__(
        self,
        area_name: str,
        property_type_idx: int,
        filtered_rows: list[list[str]],
    ) -> None:
        self._area_name = area_name
        self._property_type_idx = property_type_idx
        self._property_types = [
            "parcel- og rækkehuse",
            "ejerlejligheder",
            "fritidshuse",
        ]
        self._filtered_rows = filtered_rows

    def _process_df(self) -> pd.DataFrame:
        columns = [
            "Periode",
            "Pris pr. m2",
            "Ændring",
            "Ændring 1 år",
            "Ændring siden 1992",
        ]

        if not self._filtered_rows:
            return pd.DataFrame(columns=columns)
        else:
            df = pd.DataFrame(self._filtered_rows)
            df = df.loc[:, (df != "").any()]
            df.columns = columns
        return df

    def _attach_metadata(self, processed_df: pd.DataFrame) -> None:
        processed_df.attrs["area_name"] = self._area_name
        processed_df.attrs["property_type"] = self._property_types[
            self._property_type_idx
        ]

    @cached_property
    def prepared_df(self) -> pd.DataFrame:
        df = self._process_df()
        self._attach_metadata(df)
        return df


def _fetch_df(
    prepared_req: requests.PreparedRequest, property_type_idx: int
) -> pd.DataFrame:
    area_name, table_rows = _fetch_boliga_price_dev(prepared_req)
    if len(area_name) == 0:
        raise _FetchError(
            f"No data found for area_code={area_name}, "
            + f"property_type_idx={property_type_idx}"
        )
    filtered_rows = _filter_rows(table_rows)
    df_builder = _DataFrameBuilder(area_name, property_type_idx, filtered_rows)
    df = df_builder.prepared_df
    return df


def _get_df(
    area_code: int, property_type_idx: int, cache: _Cache
) -> pd.DataFrame | None:
    # 'data': 0 = pris pr. m2; 1 = antal handler
    params = {"area": area_code, "type": property_type_idx, "data": 0}
    headers = {"User-Agent": "Mozilla/5.0"}
    req = requests.Request(
        "GET",
        "https://www.boliga.dk/boligpriser/resultater",
        params=params,
        headers=headers,
    )

    prepared_req = req.prepare()
    cache_key_source = prepared_req.url
    if cache_key_source is None:
        raise RuntimeError("The prepared request has no URL.")
    cache_path = cache.make_cache_path(cache_key_source)
    failed_marker = cache_path.with_suffix(".failed")

    if failed_marker.exists():
        return None
    else:
        if cache.is_fresh(cache_path):
            df = pd.read_parquet(cache_path)
            return df
        else:
            try:
                df = _fetch_df(prepared_req, property_type_idx)
                df.to_parquet(cache_path)
                return df
            except _FetchError:
                failed_marker.touch()
                return None


def _run_with_threads(
    area_codes: NDArray[np.int64],
    property_type_inds: list[int],
    cache: _Cache,
) -> list[pd.DataFrame]:
    with ThreadPoolExecutor() as executor:
        futures = []
        for area_code in area_codes:
            for property_type_idx in property_type_inds:
                futures.append(
                    executor.submit(
                        _get_df, area_code, property_type_idx, cache
                    )
                )
        dfs = [res for res in (f.result() for f in futures) if res is not None]

    return dfs


def _get_valid_latest_idx(df: pd.DataFrame) -> int:
    n_tries = 10
    max_i = min(n_tries, len(df))

    for i in range(max_i):
        price = float(df["Pris pr. m2"].iloc[i])
        if not np.isclose(price, 0.0):
            return i
    raise ValueError


def _get_total_change_pct(df: pd.DataFrame, latest_idx: int) -> float:
    total_change_pct = df["Ændring siden 1992"].iloc[latest_idx]
    # Remove ' %'
    total_change_pct = total_change_pct[:-2]
    total_change_pct = float(total_change_pct)
    return total_change_pct


def _extract_year(period_str: str) -> int:
    return int(period_str[-4:])


def _get_n_years(df: pd.DataFrame, latest_idx: int) -> int:
    periods = df["Periode"]
    first_year = _extract_year(periods.iloc[-1])
    last_year = _extract_year(periods.iloc[latest_idx])
    n_years = last_year - first_year
    return n_years


def _calc_avg_yearly_change_pct(
    total_change_pct: float, n_years: int
) -> float:
    avg_yearly_change = (1 + 0.01 * total_change_pct) ** (1 / n_years) - 1
    avg_yearly_change_pct = avg_yearly_change * 100.0
    return avg_yearly_change_pct


def _calc_returns(df: pd.DataFrame, latest_idx: int) -> tuple[float, float]:
    total_change_pct = _get_total_change_pct(df, latest_idx)
    n_years = _get_n_years(df, latest_idx)
    avg_yearly_change_pct = _calc_avg_yearly_change_pct(
        total_change_pct, n_years
    )
    return avg_yearly_change_pct, total_change_pct


_ReturnEntry = dict[str, str | float]

_COLUMNS = (
    "Area name",
    "Property type",
    "Average annual change (%)",
    "Total change (%)",
)


def _get_return_data(dfs: list[pd.DataFrame]) -> list[_ReturnEntry]:
    return_data: list[_ReturnEntry] = []

    for df in dfs:
        try:
            latest_idx = _get_valid_latest_idx(df)
        except ValueError:
            continue

        avg_yearly_change_pct, total_change_pct = _calc_returns(df, latest_idx)

        table_entry = {
            "Area name": df.attrs["area_name"],
            "Property type": df.attrs["property_type"],
            "Average annual change (%)": round(avg_yearly_change_pct, 2),
            "Total change (%)": round(total_change_pct, 2),
        }

        return_data.append(table_entry)

    return_data.sort(
        key=lambda entry: entry["Average annual change (%)"], reverse=True
    )

    return return_data


def _save_table(
    return_data: list[_ReturnEntry], output_path: pathlib.Path
) -> None:
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_COLUMNS)
        writer.writeheader()
        writer.writerows(return_data)


def main() -> None:
    """Fetch the price histories and save the returns table."""
    area_codes = _get_area_codes()
    property_type_inds = [0, 1]

    cache = _Cache(ttl_days=30)
    dfs = _run_with_threads(area_codes, property_type_inds, cache)

    return_data = _get_return_data(dfs)
    output = OutputManager(base_dir="outputs")
    _save_table(return_data, output.file_path("real_estate_returns.csv"))


if __name__ == "__main__":
    main()
