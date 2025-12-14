from concurrent.futures import ThreadPoolExecutor
import re
import requests
from typing import List

from bs4 import BeautifulSoup
import pandas as pd


def fetch_html(area: int, property_type: int, data_type: int) -> BeautifulSoup:
    """
    Fetches the result HTML page from Boliga with given parameters
    and returns a BeautifulSoup object.
    """
    url = 'https://www.boliga.dk/boligpriser/resultater'
    params = {'area': area, 'type': property_type, 'data': data_type}
    headers = {'User-Agent': 'Mozilla/5.0'}

    response = requests.get(url, params=params, headers=headers)
    response.raise_for_status()

    return BeautifulSoup(response.text, 'html.parser')


def find_section_heading(soup: BeautifulSoup) -> BeautifulSoup:
    """
    Find the <h3> heading for the target section:
    Something like 'Udvikling i ...'.
    """
    for h3 in soup.find_all('h3'):
        if 'Udvikling i' in h3.get_text():
            return h3
    raise RuntimeError('Could not find section <h3> containing "Udvikling i"')


def parse_header_row(header_span: BeautifulSoup) -> List[str]:
    """
    Extracts the column names from the header <span>.
    """
    return [elem.get_text(strip=True) for elem in header_span.find_all()]


def parse_data_rows(header_span: BeautifulSoup) -> List[List[str]]:
    """
    Extracts all rows after the header <span>.
    Rows are in subsequent <div> elements until the next <h3>.
    """
    rows = []

    for div in header_span.find_all_next('div'):
        # Stop when we reach the next section
        next_heading = div.find_previous_sibling('h3')
        if next_heading and next_heading != header_span.find_previous('h3'):
            break

        # Extract text from children
        cols = [elem.get_text(strip=True) for elem in div.find_all()]

        # Only include non-empty rows
        if cols:
            rows.append(cols)

    return rows


def fetch_boliga_price_dev(
        area: int,
        property_type: int,
        data_type: int
    ) -> List[List[str]]:
    """
    Fetches and structures the 'Udvikling i ...' data from Boliga.
    Returns a list of rows, where each row is a list of cell values.
    """
    soup = fetch_html(area, property_type, data_type)

    heading = find_section_heading(soup)
    header_span = heading.find_next('span')

    if header_span is None:
        raise RuntimeError('Could not find the header <span> after <h3>.')

    header = parse_header_row(header_span)
    rows = parse_data_rows(header_span)

    return [header] + rows


def _is_eligible(row, pattern):
    is_eligible = pattern.match(row[0])
    return is_eligible


def _filter_rows(rows):
    pattern = re.compile(r'^\d\.\s[a-z]{2}\s\d{4}$')
    filtered_rows = [row for row in rows if _is_eligible(row, pattern)]
    return filtered_rows


def _extract_year(period_str):
    return int(period_str[-4:])


def _get_n_years(df):
    periods = df['Periode']
    first_year = _extract_year(periods.iloc[-1])
    last_year = _extract_year(periods.iloc[0])
    n_years = last_year - first_year
    return n_years


def _get_total_change_pct(df):
    total_change_pct = df['Ændring siden 1992'].iloc[0]
    # Remove ' %'
    total_change_pct = total_change_pct[:-2]
    total_change_pct = float(total_change_pct)
    return total_change_pct


def _calc_avg_yearly_change_pct(total_change_pct, n_years):
    avg_yearly_change = (1 + 0.01 * total_change_pct)**(1/n_years) - 1
    avg_yearly_change_pct = avg_yearly_change * 100.0
    return avg_yearly_change_pct


def _run(area, area_code, property_type, data_type):
    table_rows = fetch_boliga_price_dev(area_code, property_type, data_type)
    filtered_rows = _filter_rows(table_rows)

    df = pd.DataFrame(filtered_rows)

    df = df.loc[:, (df != '').any()]
    df.columns = [
        'Periode', 'Pris pr. m2', 'Ændring', 'Ændring 1 år',
        'Ændring siden 1992'
    ]
    return (area, df)
    

def _calc_and_display_returns(dfs_by_area):
    for area, df in dfs_by_area.items():
        n_years = _get_n_years(df)

        total_change_pct = _get_total_change_pct(df)
        avg_yearly_change_pct = _calc_avg_yearly_change_pct(
            total_change_pct, n_years
        )

        print(
            f'{area}'.ljust(20) 
            + f'{avg_yearly_change_pct:.3f} %'.ljust(10)
            + f'{total_change_pct:.3f} %'.rjust(10)
        )



def _run_with_threads(codes_by_area, property_type, data_type):
    with ThreadPoolExecutor() as executor:
        futures = []
        for area, area_code in codes_by_area.items():
            futures.append(
                executor.submit(_run, area, area_code, property_type, data_type)
            )
        results = [f.result() for f in futures]

    dfs_by_area = dict(results)

    return dfs_by_area


def main():
    codes_by_area = {'Hele landet': 72000,
             '9400 Nørresundby': 29400,
             '2000 Frederiksberg': 22000,
             '2100 København Ø': 22100,
             '2200 København N': 22200,
             '2300 København S': 22300,
             '2900 Hellerup': 22900,
             'Gentofte kommune': 77157}

    property_type = 1 # 0 = parcelhuse, 1 = ejerlejligheder
    data_type = 0

    dfs_by_area = _run_with_threads(codes_by_area, property_type, data_type)

    _calc_and_display_returns(dfs_by_area)


if __name__ == '__main__':
    main()
