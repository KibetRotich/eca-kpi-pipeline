-- Annual Plans & Budgets — 2027 additions (files added to 02 PROJECT ANNUAL PLANS/2027 after the 2026-11-30 load).
-- Already applied to public.annual_plans on 2026-12-01. Safe to re-run: existing Drive files are skipped.
-- Already registered, not repeated here: CSV Maize Bridging 2027/"Ammended CSV Maize_Bridge Fund Workplan and budget 2027"
--   (1i2yL…, manual add 2026-11-23).
-- Not added (by the agreed rules):
--   CSV Maize Bridging 2027/"Workplan and budget 2027 _01092026 (1) (1).xlsx" (125o0…) — earlier version of the amended file
--   CSV Maize Bridging 2027/"Access to Finance … Workplan and budget 2027" (1LJDF…) — copy of the Pentapay (A2F) file, filed in the wrong folder
-- New project for the PentaPay access-to-finance programme (created 2026-12-01). Commodity is required by the
-- schema; Coffee was chosen because 5 of its 9 target cooperatives are coffee (it also covers dairy and food security).
insert into public.projects (project_code, project_name, country, commodity, start_year, end_year, active)
values ('KE-A2F-001', 'Unlocking Access to Finance for Smallholder Farmers, Cooperatives and Agri-MSMEs (PentaPay)', 'Kenya', 'Coffee', 2027, 2028, true)
on conflict (project_code) do nothing;

insert into public.annual_plans
  (title, scope, doc_kind, status, programme, project_id, country, plan_year, period_label, drive_file_id, source_url, file_type, drive_path, added_by)
values
  ('Access to Finance for Smallholder Farmers and Agri-MSMEs Workplan and Budget 2027', 'project', 'plan_budget', 'final', 'Pentapay (A2F)', (select id from public.projects where project_code = 'KE-A2F-001'), 'Kenya', 2027, 'Year 1 (Jan–Dec 2027)', '1-q9pLZe6eqB57svR6DewVoBJW60aLWjb', 'https://drive.google.com/file/d/1-q9pLZe6eqB57svR6DewVoBJW60aLWjb/view', 'xlsx', '02 PROJECT ANNUAL PLANS/2027/Pentapay (A2F)', 'bulk load 2026-12-01')
on conflict (drive_file_id) do nothing;
update public.annual_plans set project_id = (select id from public.projects where project_code = 'KE-A2F-001')
where drive_file_id = '1-q9pLZe6eqB57svR6DewVoBJW60aLWjb' and project_id is null;
