from beta_than_average.data.universe import parse_sp500_html


def test_sp500_parser_normalizes_yahoo_symbols() -> None:
    html = b"""
    <table>
      <tr><th>Symbol</th><th>Security</th><th>GICS Sector</th>
          <th>GICS Sub-Industry</th><th>Date added</th><th>CIK</th></tr>
      <tr><td>BRK.B</td><td>Berkshire</td><td>Financials</td>
          <td>Insurance</td><td>2010-02-16</td><td>1067983</td></tr>
      <tr><td>AAPL</td><td>Apple</td><td>Technology</td>
          <td>Hardware</td><td>1982-11-30</td><td>320193</td></tr>
    </table>
    """

    result = parse_sp500_html(html)

    assert result["symbol"].tolist() == ["AAPL", "BRK-B"]
    assert result.loc[result["symbol"] == "BRK-B", "source_symbol"].item() == "BRK.B"
    assert result.loc[result["symbol"] == "AAPL", "cik"].item() == "0000320193"
