# Underwriting Standing Policy v2.1 (ACTIVE)

*Effective 2026-01-15. Owner: Underwriting Manager.*

## Standing tiers (based on oldest unpaid premium invoice in QuickBooks)
| Age of oldest unpaid premium invoice | Standing |
|---|---|
| <= 45 days | Good Standing |
| 46 - 90 days | In Arrears |
| > 90 days | Suspended |

## Effects
- **In Arrears / Suspended**: no claim payouts, no new endorsements, no certificate issuance.
- **Exception (cure window)**: if the policyholder remits all overdue premium within **10 business days** of the standing review, the account is restored to Good Standing and any claim in review may proceed.
- Standing is reviewed monthly (last business day) and recorded in Salesforce `health_status` and Zendesk organization tags.

## Due diligence note
For new commercial accounts, pull Companies House register activity (dissolution/incorporation rates, e.g. ~1.3% annual dissolution in 2015/16 register data) as a baseline solvency screen before binding.
