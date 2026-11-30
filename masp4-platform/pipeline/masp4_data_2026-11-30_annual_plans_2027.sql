-- Annual Plans & Budgets — 2027 additions (files added to 02 PROJECT ANNUAL PLANS/2027 after the 2026-11-20 bulk load).
-- Safe to re-run: existing Drive files are skipped.
-- Not added (by the agreed rules): P2P Drafts/ files (finals exist), duplicate CROSL Gantt chart (1t9ko…),
-- Google Sheets copy of the Biochar 2027 workplan (the Excel original is listed).
insert into public.annual_plans
  (title, scope, doc_kind, status, programme, project_id, country, plan_year, period_label, drive_file_id, source_url, file_type, drive_path, added_by)
values
  ('USP Year 1 Workplan AA', 'project', 'plan', 'final', 'Uganda SEED Partnership (USP)', null, 'Uganda', 2027, 'Year 1', '1oeFYgPa4cSk6c-oHagqfVr3rHJ2Y1Say', 'https://drive.google.com/file/d/1oeFYgPa4cSk6c-oHagqfVr3rHJ2Y1Say/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/SEED', 'bulk load 2026-11-30'),
  ('ActNow Closeout Weekly Workplan Jan-Mar 2027', 'project', 'plan', 'final', 'Acting Now', null, 'Regional (ECA)', 2027, 'Jan–Mar 2027', '1U-wMCAVaoxDqyYr1cn94oSonfsf_J7Jh', 'https://drive.google.com/file/d/1U-wMCAVaoxDqyYr1cn94oSonfsf_J7Jh/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/Acting Now (shortcut — file kept outside the shared drive)', 'bulk load 2026-11-30'),
  ('HC Activity schedule 2027', 'project', 'plan', 'final', 'Harvesting Carbon: Carbon Mitigation DGBP Uganda', '645fbe15-ae26-4705-b03c-2620a28aebac'::uuid, 'Uganda', 2027, null, '158b3cAv5VJcFZP_BJ5pJLE2LOc_g9AJr', 'https://drive.google.com/file/d/158b3cAv5VJcFZP_BJ5pJLE2LOc_g9AJr/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/Harvesting Carbon', 'bulk load 2026-11-30'),
  ('Resilient Agroforestry Extension Project in Uganda (REAP) Work Plan 2027', 'project', 'plan', 'final', 'Resilient Agroforestry Extension Project (REAP)', '243872c1-77df-426d-b70b-0acdda351043'::uuid, 'Uganda', 2027, null, '1jeA0xYu9NSviWirlqTv8fUhWLcp-aHgp', 'https://drive.google.com/file/d/1jeA0xYu9NSviWirlqTv8fUhWLcp-aHgp/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/REAP Project', 'bulk load 2026-11-30'),
  ('2027 Workplan - Starbucks Project', 'project', 'plan', 'final', 'Starbucks', 'cf15aa14-cb72-464b-b03e-d4257454364f'::uuid, 'Uganda', 2027, null, '10xsTYr_gxPVUNuiuCLTvlgDCFDYg6-1W', 'https://drive.google.com/file/d/10xsTYr_gxPVUNuiuCLTvlgDCFDYg6-1W/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/Starbucks', 'bulk load 2026-11-30'),
  ('Budget_ Starbucks-Solidaridad Partnership', 'project', 'budget', 'final', 'Starbucks', 'cf15aa14-cb72-464b-b03e-d4257454364f'::uuid, 'Uganda', 2027, null, '1N3Pl1cF2FTSgDKK0H9PPIXHMDgCMv7u9', 'https://drive.google.com/file/d/1N3Pl1cF2FTSgDKK0H9PPIXHMDgCMv7u9/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/Starbucks', 'bulk load 2026-11-30')
on conflict (drive_file_id) do nothing;
