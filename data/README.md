# Where the numbers come from

Source snapshot taken on 30 December 2026 from the SEC's [Company Facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). Company disclosures are the underlying source. Each local JSON file keeps the CIK and a subset of USD facts under the original US GAAP concept names. The extracts retain comparative observations within each filing. Other concepts, units, labels and descriptions are omitted.

| Symbol | Company Facts | Year end in this sample |
| --- | --- | --- |
| AAPL | [Apple](https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json) | September |
| AMZN | [Amazon](https://data.sec.gov/api/xbrl/companyfacts/CIK0001018724.json) | December |
| GOOGL | [Alphabet](https://data.sec.gov/api/xbrl/companyfacts/CIK0001652044.json) | December |
| META | [Meta Platforms](https://data.sec.gov/api/xbrl/companyfacts/CIK0001326801.json) | December |
| MSFT | [Microsoft](https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json) | June |

[Annual export](../docs/annual.csv) includes the original filing dates, SEC accession numbers and direct document links. The [filename mapping](../cashbridge/documents.json) uses primary documents from SEC submissions records. An additional accession will link to the filing index until its document name is added.

## Inclusion rules

Only original 10-Ks with FY labels of 2021 or later are eligible. The selected period must end in the filing's fiscal label year and cover 364, 365, 366 or 371 days. These conditions suit this group. A company that uses a different fiscal labeling convention would need a separate rule. Amendments, quarterly contexts and prior-year figures carried forward in later filings are excluded. The parser expects consecutive annual periods.

Revenue may use either of two concepts. Alphabet changes tags within this sample. Microsoft and Amazon change the tag for the exchange-rate effect. If multiple accepted tags supply inconsistent dollar values for one context, the parser stops. All amounts come from a single accession per observation.

The purchases field uses `PaymentsToAcquirePropertyPlantAndEquipment` except for Amazon's `PaymentsToAcquireProductiveAssets`. The Amazon mapping refers to the cash purchase line verified in these statements. Its meaning should be reviewed before using the same tag for a different issuer. The full mapping is in [filings.py](../cashbridge/filings.py).

## Reading the exports

Monetary fields are nominal USD. Purchases are positive outflow magnitudes. Net investing and financing cash flows retain the signed amounts in the filing. The exchange-rate field is blank when the statement carries no separate line. Cash change uses the reported combined concept, which includes restricted cash when applicable.

The cash residual is the reported change less the flows and separate FX effect. The residual check cannot validate revenue or purchases. The inline filing check independently reads those values too. Neither check establishes the economic merits of the investment.

The comparison export stores the beginning and ending annual FCF and their difference. Each row compares endpoints only. A comparison from 2021 to 2025 does not accumulate the intervening years. Contribution values are serialized as floating-point dollars. Exact equality is checked before serialization.

[SEC information on use of filing content](https://www.sec.gov/about/webmaster-frequently-asked-questions) · [Access guidelines](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
