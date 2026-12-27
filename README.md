# Industrial Project Performance & Cost Control

**Power BI project source · DAX · Power Query · dimensional modeling · Earned Value Management**

An independent PMO case study inspired by industrial planning experience. Eight fictional industrial projects in Austria and Germany are tracked from January through June 2026. All project names, budgets, progress and costs are synthetic, generated from transparent assumptions. No employer or client data is used.

[Explore the interactive web preview](https://mansooremahjoobian-arch.github.io/projects/industrial-pmo.html)

## Decision question

Which projects need management attention, and what is the potential budget exposure if their observed cost efficiency continues?

## June 2026 portfolio findings

| KPI | Result |
| --- | ---: |
| Budget at completion (BAC) | €3,500,000 |
| Planned value to date (PV) | €2,229,900 |
| Earned value to date (EV) | €2,135,160 |
| Actual cost to date (AC) | €2,200,693 |
| CPI / SPI | 0.970 / 0.958 |
| Cost / schedule variance | −€65,533 / −€94,740 |
| Indicative EAC | €3,638,351 |
| Indicative overrun | €138,351 |
| Projects flagged | 2 of 8 |

Warehouse automation deserves first review: CPI 0.829, SPI 0.824 and forecast overrun around €98,925. Quality inspection cell is also flagged by SPI 0.894. Review the work-package schedule, reforecast remaining costs, and investigate variance causes before committing resources. This dataset contains no causal evidence about why delays occurred.

## Power BI report source

The editable project uses PBIP + enhanced PBIR report definition + TMSL semantic model, with the full synthetic input embedded in Power Query M import partitions (no credentials or absolute file paths). Two report pages contain native cards, slicers, a cumulative line chart, variance bar chart and exception table. The model includes 15 explicit DAX measures. The source is manually authored against Microsoft's published file-format examples; **it has not been opened/refreshed or rendered in Power BI Desktop**. Use the independent Python outputs as acceptance checks before presenting native report screenshots. The linked web preview is a separate implementation, not a Power BI Service embed.

### Open and verify on Windows

1. Download the entire repository (Code → Download ZIP) and extract to a short local path.
2. Open `PowerBI/IndustrialPMO.pbip` in a recent version of Power BI Desktop supporting enhanced report format. If the build requires enabling project/enhanced report format features, use Desktop's Options → Preview features, then restart.
3. Refresh the semantic model; the embedded M data requires no external source.
4. Verify the default June totals against the table above and clear any filters. Select a workstream on the overview or a month and project on the detail page. Compare results with `outputs/summary.json` or the web preview.
5. If the installed Desktop version rejects the newer project format or any native visual metadata, use the three CSV files and definitions in `PowerBI/Measures.dax` to recreate the report with the relationships below. Save as PBIX if desired using Desktop. No PBIX file is shipped.

## Model (star schema)

```text
Projects [Project ID]  1 ─── * Progress [Project ID]
Periods  [Month]       1 ─── * Progress [Month]
```

- **Projects**: one row per project, BAC in EUR (full baseline, never repeated as a fact).
- **Periods**: one row per reporting month, January–June 2026.
- **Progress**: one row per project and period, incremental EUR-denominated PV, EV, AC (48 records). All projects have records in all periods. Relationships are single-direction from dimensions to fact.
- Measures live on Progress. Cumulative calculations accumulate from January to the latest selected month, removing only the Periods filter; project/stream/country filters remain. An as-of month is not a single-month expense filter.

## Measure logic

| Measure | Definition |
|---|---|
| CPI | Cumulative EV ÷ cumulative AC |
| SPI | Cumulative EV ÷ cumulative PV |
| CV | Cumulative EV − cumulative AC |
| SV | Cumulative EV − cumulative PV, expressed in euros (not calendar days) |
| Project EAC | BAC ÷ CPI (assumes current cost efficiency persists) |
| Portfolio EAC | Sum of individual project EACs; **not** portfolio BAC ÷ portfolio CPI |
| Forecast overrun | EAC − BAC |
| Earned progress | Cumulative EV ÷ BAC |
| At risk | CPI < 0.90 or SPI < 0.90 (illustrative policy, not an industry-mandated threshold) |

Ratios are computed from underlying aggregated values, never simple averages of project ratios. EAC is a scenario-based estimate, not guaranteed final expenditure. Zero denominators are handled by DAX DIVIDE; the supplied dataset contains no missing or zero denominators. Cost variance compares earned scope with actual spend and should not be confused with PV minus AC or the forecast overrun.

## Reproduce / test

Python 3, standard library only:
```bash
python build.py
python -m unittest discover -s tests -v
```
The generator creates CSVs, the Power BI source and reference outputs. It independently reconciles PV, EV and AC via SQLite. Tests cover fact grain, aggregation, filters, budgets, and structural report binding/layout checks. They do not execute Power Query, DAX or the Desktop report rendering engine.

## Repository layout

- `data/`: synthetic input tables for independent analysis or manual import.
- `PowerBI/`: editable PBIP, native enhanced PBIR JSON report and TMSL `model.bim`; `Measures.dax` for reference.
- `outputs/`: reference portfolio summary and project-level KPI export.
- `build.py`, `tests/`: reproducible generation and validation.

## Technical references

- [Microsoft Learn — Power BI Desktop project report folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)
- [Microsoft Learn — semantic model folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset)
- [Microsoft Learn — Fabric report definition](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/report-definition)
- [Microsoft Learn — Fabric semantic model definition](https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/semantic-model-definition)
