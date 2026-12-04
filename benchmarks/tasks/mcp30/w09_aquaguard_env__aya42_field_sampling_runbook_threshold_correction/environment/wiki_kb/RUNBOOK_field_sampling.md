# Runbook: Field Sampling & Sample Chain-of-Custody

**Version:** 1.4 | **Last Updated:** 2026-05-20

## Steps
1. Verify station ID against Airtable registry (e.g., 593233161265700 = Arolik River).
2. Collect sample per SampleMediumCode (WS = water sample).
3. Record SampleDate/SampleTime in ISO-8601 (YYYY-MM-DD, HH:MM:SS).
4. Assign SampleType (9 = routine).
5. Label with LabID (format: YYYY + sequence + 00000).
6. Ship to assigned lab (LabCode 27 = USGS-N, 2333 = FWS, 1793 = ICP-MS, 3116 = Kone).
7. Log in Airtable within 24h of collection.

## Common Stations
- ARL08: Arolik River, Togiak NWR, AK
- KAR50: Karluk River, AK
- SCT05: Scottie Creek, Alaska Hwy near Northway, AK
- NAB02: Nabesna River, AK
- DSP06: Desper Creek, AK
- GAR04: Gardiner Creek, AK

## Escalation
If sample integrity compromised (temp > 4C for > 2h), flag ValueQualifier = `comp` and notify Lab Director.
