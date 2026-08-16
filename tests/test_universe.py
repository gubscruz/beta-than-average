import io
import zipfile

from beta_than_average.data.universe import parse_ibovespa_sources


def test_ibovespa_parser_adds_yahoo_suffix_and_b3_sector() -> None:
    portfolio = b'''{
      "header": {"date": "15/08/26"},
      "results": [
        {"cod":"PETR4","asset":"PETROBRAS","type":"PN      N2",
         "part":"8,123","theoricalQty":"4.000.000"},
        {"cod":"VALE3","asset":"VALE","type":"ON      NM",
         "part":"10,500","theoricalQty":"5.000.000"}
      ]
    }'''
    sector_workbook = _sector_workbook()

    result, portfolio_date = parse_ibovespa_sources(portfolio, sector_workbook)

    assert portfolio_date.isoformat() == "2026-08-15"
    assert result["symbol"].tolist() == ["PETR4.SA", "VALE3.SA"]
    assert result.loc[result["symbol"] == "PETR4.SA", "sector"].item() == "Petróleo"
    assert result.loc[result["symbol"] == "VALE3.SA", "subsector"].item() == "Mineração"
    assert result.loc[result["symbol"] == "PETR4.SA", "index_weight_percent"].item() == 8.123


def _sector_workbook() -> bytes:
    strings = [
        "SETOR",
        "SUBSETOR",
        "SEGMENTO",
        "EMISSOR",
        "CÓDIGO",
        "SEGMENTO DE NEGOCIAÇÃO",
        "Petróleo",
        "Exploração",
        "Refino",
        "PETROBRAS",
        "PETR",
        "Nível 2",
        "Materiais Básicos",
        "Mineração",
        "Minerais Metálicos",
        "VALE",
        "Novo Mercado",
    ]
    shared_items = "".join(f"<si><t>{value}</t></si>" for value in strings)
    shared = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{shared_items}</sst>"
    )
    rows = [
        [0, 1, 2, 3, 4, 5],
        [6, 7, 8, 9, 10, 11],
        [12, 13, 14, 15, 15, 16],
    ]
    row_xml = ""
    for row_number, values in enumerate(rows, start=1):
        cells = "".join(
            f'<c r="{column}{row_number}" t="s"><v>{value}</v></c>'
            for column, value in zip("BCDEFG", values, strict=True)
        )
        row_xml += f'<row r="{row_number}">{cells}</row>'
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{row_xml}</sheetData></worksheet>"
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("xl/sharedStrings.xml", shared)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return output.getvalue()
