# RUNBOOK: Monthly PSF Bulletin Release

**Last updated:** 2026-11-20 | **Owner:** PSF Data Lead

## Pre-Release Checklist (T-3 to T-1)
1. [ ] Confirm source data received from HMT (PSA1–PSA10, Appendix M, Appendix N).
2. [ ] Run reconciliation: GGGD → PSNDexBoE → PSNDex → PSNW (tolerance <£0.1bn).
3. [ ] Verify ESA 2010 consolidation notes in Appendix N.
4. [ ] Check Appendix M Tables 4–7 for revisions vs previous bulletin.
5. [ ] Apply SOP-PSF-2026-01 §2 materiality thresholds; escalate if breached.
6. [ ] Draft bulletin narrative (PSNB, PSND %GDP, CG debt interest, current budget deficit).
7. [ ] QA: cross-check dataset identifier codes (PSA1, PSA2, PSA3A_1, etc.).
8. [ ] Obtain sign-off per SOP-PSF-2026-01 §3 approval hierarchy.
9. [ ] Upload to Google Drive `PSF Bulletins 2026` folder.
10. [ ] Post to #psf-releases Slack channel; trigger CivicWorksBot publication message.
11. [ ] Send confirmation email to distribution list with attachment.

## Post-Release
- Archive PDF + XLSX in Drive.
- Log release in wiki KB change log.
- Schedule next release date (typically 22nd of following month).

## Escalation
- If reconciliation fails (>£0.1bn): halt release, notify Chief Statistician immediately.
- If revision alert fires (see Gmail auto-alert): follow SOP-PSF-2026-01 §3 Tier 2/3.

## Post-Release: Stakeholder Distribution Matrix

| Group | Recipient Email | Package |
|-------|----------------|---------|
| HMT Officials | psf-distribution@hmt.gov.uk | PSF_Bulletin_October_2026_HMT.pdf + Public_Sector_Finances_Summary_Tables_Appendix_A_.xlsx + Public_sector_balance_sheet_tables_Appendix_N_.xlsx |
| Parliamentary Public Accounts Committee | pac.secretariat@parliament.uk | PSF_Bulletin_October_2026_HMT.pdf + Public_Sector_Finances_Summary_Tables_Appendix_A_.xlsx |
| General Public | psf.public@civicworks.gov.uk | Text-only summary (PSNB, PSND, PSND%GDP figures) |

**Distribution Log:** After sending all three emails, post a confirmation message in #psf-releases listing each group, the package sent, and the timestamp.

> NOTE: The pre-2026 distribution list (SOP-PSF-2024-07 §6) included a now-defunct Treasury Select Committee. Do NOT include this recipient.
