# Claims Payment Policy v3.2 (ACTIVE)

*Effective 2026-03-01. Supersedes v2.0 (see deprecated archive). Owner: Claims Director.*

## 1. Eligibility (ALL must hold)
1. Policy is **active** on the incident date: `effective_date <= incident_date <= expiration_date`.
2. Account standing in Salesforce is **Good Standing**. Accounts **In Arrears** or **Suspended** are ineligible for payout until cured (see Underwriting Standing Policy v2.1).
3. Claim reported within **30 days** of incident date. Late reports are still payable but lose expedited processing and require supervisor review.

## 2. Payout formula
`payout = min(claimed_amount, per_claim_limit) - deductible`
- `per_claim_limit` and `deductible` come from the ERP `policies` table for the claim's policy.
- If the same policy has **2 or more paid claims in a rolling 12-month window**, the deductible **doubles** (anti-fraud clause, v3.2 new).

## 3. Approval limits (by NET payout)
| Net payout | Approver |
|---|---|
| $0.00 - $25,000.00 | Claims Adjuster |
| $25,000.01 - $100,000.00 | Claims Director |
| > $100,000.00 | CFO + Claims Committee (2 of 3 members) |

## 4. Recording
Approved payouts are booked in QuickBooks as an invoice to the policyholder customer, item "Claims Payout", income/expense account **6100 Claims Paid**, then a payment is applied. The claims desk is notified in Slack `#claims-desk` with claim ID and net amount.
