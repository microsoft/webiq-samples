# Logística Meridiana · Telecommunications services renewal 2027-2029

> **SYNTHETIC DOCUMENT.** Created for a Microsoft Foundry IQ and Web IQ demo. Logística Meridiana, S.A., Contoso Telecom, Fabrikam Networks and Northwind Communications are fictional companies. No figure, price or clause in this file comes from a real offer or contract.

| Field | Value |
|---|---|
| File | PROC-TEL-2026-031 |
| Owner | Procurement and IT (CIO) |
| Date | October 15, 2026 |
| Status | Offers received · decision pending |

## 1. Company profile (fictional)

- **Logística Meridiana, S.A.**: B2B parcel and warehousing operator in Spain, about 260 employees.
- **8 sites**: head office in Coslada (Madrid), 5 branches (Barcelona, Valencia, Seville, Zaragoza and Bilbao) and 2 warehouses (Getafe and Alcalá de Henares).
- **Critical services**: cloud warehouse management system (WMS), fleet tracking and customer phone support from the head office. A connectivity outage of more than 2 hours in a warehouse stops order picking (estimated impact: €18,000 per hour in peak season).
- **Microsoft 365 E3** for all staff, with Microsoft Teams Phone.

## 2. Current situation

- Current provider: **Northwind Communications**. The current contract (ref. NWC-CTR-2023-0412) ends on **March 31, 2027**.
- **Automatic renewal** for 12-month periods unless written notice is given **60 days** in advance. Notice deadline: **January 30, 2027**.
- Current spend: about €5,480 per month (excluding VAT), after the CPI update applied in January 2026.
- 2026 incidents: see `05-incident-log-2026.md`.

## 3. Requirements for 2027-2029

| Service | Volume |
|---|---|
| 5G mobile lines with unlimited data | 185 |
| Dedicated 1 Gb symmetric fiber with guaranteed bandwidth at the head office | 1 |
| 1 Gb fiber with 5G backup at branches | 5 |
| 600 Mb fiber at warehouses | 2 |
| Managed SD-WAN | 8 sites |
| Teams Phone (Operator Connect), extensions | 230 |

Minimum requirements:

1. Availability of **99.9%** or higher at every site and mean time to repair (MTTR) of **6 hours or less** at the warehouses.
2. Porting of all fixed and mobile numbers without service interruption.
3. Stable pricing: limit the risk of CPI or other price increases during the contract.
4. Right to exit the contract if the service misses the agreed service levels.

## 4. Evaluation criteria

| Criterion | Weight |
|---|---|
| Price: 36-month total cost of ownership (TCO) | 40% |
| SLA and technical capability | 25% |
| Contract flexibility (minimum term, price review, exit) | 15% |
| Reputation and service quality (complaints, outages, user reviews, news about price increases) | 20% |

> The committee has no objective, current data for the **reputation** criterion. It must be completed before the decision with recent external sources: news about price increases, official complaint reports, satisfaction surveys and user reviews.

## 5. Offers received

| Provider | Document | Reference |
|---|---|---|
| Contoso Telecom | `01-offer-contoso-telecom.md` | CTT-BIZ-2026-1147 |
| Fabrikam Networks | `02-offer-fabrikam-networks.md` | FBN-ES-2026-88213 |
| Northwind Communications (current provider) | `03-renewal-northwind-communications.md` | NWC-REN-2026-0412 |

The preliminary financial and technical comparison is in `04-current-comparison.md`.
