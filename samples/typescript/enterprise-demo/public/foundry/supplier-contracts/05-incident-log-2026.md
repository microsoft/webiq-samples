# Telecommunications incident log 2026 · Logística Meridiana

> **SYNTHETIC DOCUMENT.** Created for a Microsoft Foundry IQ and Web IQ demo. Logística Meridiana and Northwind Communications are fictional. These incidents are invented and **do not describe the real service of any provider**.

Internal IT log (January to September 2026) for the service delivered by the current provider under contract NWC-CTR-2023-0412.

## 1. Measured monthly availability

| Site | Average availability | Worst month |
|---|---|---|
| Head office (Coslada) | 99.97% | June: 99.91% |
| Branches (average of 5) | 99.93% | March: 99.82% (Valencia) |
| Warehouses (average of 2) | 99.90% | July: 99.71% (Getafe) |

## 2. Relevant incidents

| Date | Site | Cause | Duration | Within SLA? |
|---|---|---|---|---|
| Mar 11, 2026 | Valencia branch | Fiber cut by third-party roadworks | 5 h 40 min | Yes |
| Jun 18, 2026 | Head office | Main router failure; 5G backup took over in 4 minutes | 2 h 10 min (degraded service) | Yes |
| Jul 22, 2026 | Getafe warehouse | Fault in the access manhole in peak season | **9 h 15 min** | **No.** Credit applied: 25% (cap) |
| Sep 3, 2026 | Alcalá warehouse | Power cut in the industrial estate | 3 h 05 min | Not applicable (external cause) |

## 3. Impact and lessons learned

- The Getafe incident on July 22 stopped order picking during the afternoon shift. Estimated impact: **about €160,000**, against an SLA credit received of **€16.25**. SLA credits do not cover the real business impact.
- IT recommendation: require in the new contract an **MTTR of 6 hours or less 24×7 at warehouses**, 5G backup at every site and credits capped at 30% or more.
- Satisfaction with the current provider's account manager is high (8/10 in the internal survey).
