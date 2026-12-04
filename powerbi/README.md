# DocFlow in Power BI (browser, no install)

The dashboard is a Power BI report built in the browser at [app.powerbi.com](https://app.powerbi.com). It works on Linux: you need no Windows and no Power BI Desktop.

## 1. Account

The Power BI service takes a **work or school** Microsoft account; Gmail, Outlook.com and Hotmail accounts are refused ([Microsoft: sign up as an individual](https://learn.microsoft.com/en-us/power-bi/fundamentals/service-self-service-signup-purchase-for-power-bi)).

- **University account (try first):** sign in with your university Microsoft 365 address, if it has one. The free licence is enough to build the report in *My workspace*.
- **No university account:** Microsoft's documented route is to start a Microsoft 365 trial, which creates a work account ending in `onmicrosoft.com`, and to sign up for Power BI with that account ([Microsoft: sign up with a Microsoft 365 trial](https://learn.microsoft.com/en-us/power-bi/enterprise/service-admin-signing-up-for-power-bi-with-a-new-office-365-trial)). Check the trial terms before you start one.

Sharing the report with other people needs a Pro licence. For the portfolio you only need screenshots, and the README links those.

## 2. Make the workbook

```bash
make build migration powerbi     # writes powerbi/DocFlow.xlsx (about 40 MB, 5 tables)
```

| Excel table | Rows (full data) | What |
|---|---|---|
| `Items` | 251,734 | One row per PO item: company, vendor, spend area, month, flow, status, reason, KPI columns |
| `Flags` | 58,504 | One row per control or match flag on an item |
| `Events` | 409,215 | Every event of the items that have an exception or a flag; `Evidence For` names the rule each event proves |
| `Migration` | 71,805 | One row per readiness finding at cut-over 2019-01-01 |
| `ConfigAdvice` | 29 | Block rate and blocked item-days per spend area and match flow |

## 3. Load it

1. In Power BI, open **My workspace** → **New item** → **Semantic model** → **Excel**, and upload `DocFlow.xlsx`. Tick all five tables. (Menu names move around between releases; *Get data → Excel* leads to the same place.)
2. Open the new semantic model and choose **Open data model** (web modeling). If the button is greyed out, your organisation's admin has turned web modeling off; skip the relationships step, and every visual below still works on its own table.
3. **Relationships.** In the model view, check for these two and draw any that are missing (drag one field onto the other):
   - `Items[Item ID]` 1 → * `Flags[Item ID]`
   - `Items[Item ID]` 1 → * `Events[Item ID]`

   `Migration` and `ConfigAdvice` stay separate: they are their own pages.
4. **Measures (optional).** Paste the measures from [`measures.dax`](measures.dax) with **New measure**. You can skip this: the workbook's 0/1 columns make every KPI a plain Sum or Average (see the table in step 5).
5. **Create report** from the semantic model. Optional: **View → Themes → Browse for themes** and load [`DocFlow-theme.json`](DocFlow-theme.json) (the same colour-blind-checked colours as the rest of the project).

## 4. Build the pages

Keep slicers in one row at the top, one blue for every bar chart, and data labels on bars. Colour carries meaning only for status.

### Page 1: Match and controls

**Slicers** (dropdown style, one row): `PO Month` (between), `Company`, `Spend Area`, `Match Flow`.

**KPI cards** (Card visual, one field each). Make the first one larger: it is the headline.

| Card title | Field | Summarise as | Format | Full-data value |
|---|---|---|---|---|
| First-pass match rate | `First Pass Clean` | Average | % (1 dp) | **78.3%** |
| Touchless rate | `Is Touchless` | Average | % (1 dp) | 69.1% |
| Invoice to clearing (median days) | `Invoice To Clear Days` | Median | 1 dp | 42.1 |
| Exceptions | `Is Exception` | Sum | whole | 40,422 |
| After-the-fact POs | `Is Retro PO` | Average | % (2 dp) | 1.47% |
| SoD conflicts | `Is SoD Conflict` | Sum | whole | 5,149 |

If a card shows a different number on the full data with no slicer set, the summarisation is wrong (Power BI defaults to Sum).

**Status of every item:** 100% stacked bar. Legend `Status`, X `Item ID` (Count). Colours: CLEAN `#257de0`, EXCEPTION `#f47230`, OPEN `#00b894`, CLOSED `#f2a600`. Expect 159,660 / 40,422 / 43,151 / 8,501.

**Exceptions by reason:** clustered bar. Y `Reason`, X `Item ID` (Count), visual filter `Status` is `EXCEPTION`, sorted descending. Top bar: *Blocked, then released (MRBR)*, 39,741.

**Control flags:** clustered bar from the `Flags` table. Y `Flag`, X `Item ID` (Count), visual filter `Kind` is `control`. Top bar: *Price/qty changed after GR*, 5,771.

**Top 10 vendors by exceptions:** clustered bar. Y `Vendor Name`, X `Item ID` (Count), visual filters `Status` is `EXCEPTION` and `Vendor Name` Top N = 10 by Count of Item ID. Top bar: 4,230.

Clicking a bar cross-filters the rest of the page; that is the click-to-filter from the original design.

**Items table** at the bottom: `PO`, `PO Item`, `Vendor Name`, `Status`, `Reason`, `Manual Touches`, `Invoice To Clear Days`.

### Page 2: Document flow (drill-through)

1. New page named *Document flow*. In the **Drill through** well of the page's Visualizations pane, add `Items[Item ID]`.
2. **Cards** for the item: `PO`, `PO Item`, `Vendor Name`, `Match Flow`, `Status`, `Reason` (each as First).
3. **Table** from `Events`: `Time`, `Activity`, `SAP Transaction`, `User`, `User Kind`, `Value`, `Evidence For`, sorted by `Seq`. Conditional formatting → Background colour on `Evidence For`: rule *is not blank* → `#fde3d6`, so the events the rules cite stand out. The text names the rule, so the highlight is not colour alone.
4. **Flags table** from `Flags`: `Code`, `Flag`, `Kind`.

Back on page 1, right-click any row in the Items table → **Drill through → Document flow**. A good item to try: PO `2000000030`, item `00001`, which has `VALUE_EXCEEDS_GR`.

### Page 3: Migration readiness (cut-over 2019-01-01)

- Text box: *ECC to S/4HANA readiness as of 2019-01-01. Only events before the cut-over count.*
- Slicer: `Area`.
- **Findings by type:** clustered bar. Y `Finding Name`, X `Object` (Count), small multiples or a slicer by `Area`. Expect: vendor open items 36,176, open POs 15,119, received not invoiced 14,938, stale POs 3,013, GR reversal without a GR 1,061, inactive vendors 247, duplicate names 126.
- **Findings table:** `Finding Name`, `Object`, `Vendor`, `Same Name As`, `Evidence Events`, `Meaning`.

### Page 4: Configuration advice

- **Table** from `ConfigAdvice`: `Spend Area`, `Match Flow`, `Items`, `Blocked Items`, `Block Rate %`, `Median Days Blocked`, `Blocked Item Days`, `Paid Before GR`, `Tolerance Advice`, `GR-based IV Advice`, sorted by `Blocked Item Days` descending. Conditional formatting → Data bars on `Blocked Item Days`.
- Text box with the caveat: *The log does not say whether a block was for price or quantity, and holds per-document values for under 2% of items. This table ranks where to review tolerance keys and GR-based invoice verification; it does not promise how many blocks a change would remove.*
- Top row on full data: Packaging, invoice before GR, 21,637 blocked items, 22.5%, 240,652 blocked item-days.

## 5. Screenshots for the README

Use **File → Export → PDF**, or a browser screenshot of each page at full width, and save them as `docs/img/powerbi-overview.png`, `powerbi-drillthrough.png`, `powerbi-migration.png` and `powerbi-advice.png`. The repo README shows the overview image once it exists.
