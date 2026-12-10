# Current comparison of offers · File PROC-TEL-2026-031

> **SYNTHETIC DOCUMENT.** Created for a Microsoft Foundry IQ and Web IQ demo. Logística Meridiana and the three providers are fictional and the offers analyzed are not real.

| Field | Value |
|---|---|
| Prepared by | Procurement (financial analysis) and IT (technical analysis) |
| Date | October 20, 2026 |
| Status | **Draft.** The reputation criterion (20%) is missing. |

## 1. Financial summary

36-month TCO (excluding VAT) with 2.5% annual CPI and the price review clauses of each offer:

| Provider | Monthly fee | Installation | Year 1 | Year 2 | Year 3 | 36-month TCO | Premium |
|---|---|---|---|---|---|---|---|
| Fabrikam Networks | €4,924.50 | €2,400 | €59,094 | €60,571 | €62,086 | **€184,151** | — |
| Northwind Communications (renewal) | €5,144.00 | €0 | €61,728 | €63,271 | €64,853 | **€189,852** | +3.1% |
| Contoso Telecom | €5,199.50 | €0 | €62,394 | €64,578 | €66,838 | **€193,810** | +5.2% |

Sensitivity with **4% CPI**: Fabrikam €186,868, Northwind €190,795 (3% cap) and Contoso €196,697 (CPI + 1 point). The uncapped clauses of Fabrikam and Contoso move the inflation risk to Logística Meridiana.

## 2. Technical and contract summary

| Aspect | Contoso Telecom | Fabrikam Networks | Northwind Communications |
|---|---|---|---|
| Availability | 99.95% head office; 99.9% other sites | 99.9% | 99.9% |
| MTTR | 4 h, 24×7 | 6 business hours (8:00-20:00, Mon-Sat) | 6 h head office; **8 h warehouses** ✗ |
| SLA credit cap | 30% | 20% | 25% |
| Minimum term | **36 months** | 24 months | 24 months |
| Price review | **CPI + 1 point, no cap** | **Average CPI, no cap**, plus commercial changes with 1 month of notice | Frozen 12 months; then CPI **capped at 3%** |
| Early termination | 100% of remaining SD-WAN fees | **50% of all remaining fees** | Proportional to discounts |
| Renewal notice | 90 days | 30 days | 60 days |
| Migration | Yes (8 sites) | Yes (8 sites) | No |

## 3. Provisional decision matrix

Scores use the weights of the file. **Price**: 40 points for the cheapest offer and 2 points less for each 1% of TCO premium. **SLA** and **flexibility**: technical assessment by IT and Legal.

| Criterion (weight) | Contoso | Fabrikam | Northwind |
|---|---|---|---|
| Price (40) | 29.5 | **40.0** | 33.8 |
| SLA and technical capability (25) | **23.0** | 17.0 | 14.0 |
| Contract flexibility (15) | 5.0 | 9.0 | **13.0** |
| Reputation (20) | *pending* | *pending* | *pending* |
| **Subtotal (out of 80)** | 57.5 | **66.0** | 60.8 |

**Provisional conclusion:** Fabrikam Networks leads the comparison by 5.2 points over Northwind, mainly on price.

## 4. Open items before the decision

1. **Reputation review (20 points).** The committee has no current data on:
   - recent price increases and use of CPI clauses;
   - official complaints to the telecom regulator and consumer associations;
   - major service outages;
   - regulatory fines;
   - user opinions and reviews of each provider.

   A difference of 6 points or more on this criterion **would change the order** of the matrix.
2. Validate with Legal the uncapped price review clauses (Contoso 7.2 and Fabrikam 9.1 and 9.4).
3. Ask Northwind for the price with "Premium Repair" included to meet the 6-hour MTTR at the warehouses.

## 5. Key dates

| Milestone | Date |
|---|---|
| Fabrikam offer expires (45 days) | November 27, 2026 |
| Contoso offer expires (60 days) | December 8, 2026 |
| Northwind offer expires (60 days) | December 13, 2026 |
| Procurement committee | December 10, 2026 |
| Notice deadline to Northwind to avoid renewal | **January 30, 2027** |
| End of the current contract | March 31, 2027 |
