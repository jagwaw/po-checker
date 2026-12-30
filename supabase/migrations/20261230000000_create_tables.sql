create table public.jobs (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  client_name text not null,
  created_at timestamptz not null default now()
);

create table public.estimate_lines (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.jobs (id) on delete cascade,
  cost_code text not null,
  description text not null,
  budget_amount numeric(12, 2) not null check (budget_amount >= 0),
  unique (job_id, cost_code)
);

-- Amounts read from a PDF use plain numeric, so nothing is rounded on the way in.
create table public.documents (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.jobs (id) on delete cascade,
  file_path text not null,
  file_sha256 text not null,
  supplier text,
  doc_number text,
  doc_date date,
  subtotal numeric,
  tax numeric,
  total numeric,
  status text not null default 'processing'
    check (status in ('processing', 'needs_review', 'approved', 'rejected', 'failed')),
  error text,
  created_at timestamptz not null default now(),
  approved_at timestamptz,
  unique (job_id, file_sha256)
);

create table public.document_lines (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents (id) on delete cascade,
  description text not null,
  quantity numeric,
  unit text,
  unit_price numeric,
  line_total numeric,
  cost_code text,
  flags text[] not null default '{}'
);

create index document_lines_document_id_idx on public.document_lines (document_id);

create table public.alerts (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents (id) on delete cascade,
  kind text not null,
  message text not null,
  sent_at timestamptz,
  error text,
  unique (document_id, kind)
);

-- One row per cost code. Only approved documents count. Amounts are before tax.
-- security_invoker makes the view obey row level security on the tables below it.
create view public.job_budget with (security_invoker = true) as
select
  e.job_id,
  e.cost_code,
  e.description,
  e.budget_amount,
  coalesce(a.approved_amount, 0) as approved_amount,
  e.budget_amount - coalesce(a.approved_amount, 0) as remaining_amount
from public.estimate_lines e
left join (
  select d.job_id, l.cost_code, sum(l.line_total) as approved_amount
  from public.document_lines l
  join public.documents d on d.id = l.document_id
  where d.status = 'approved'
  group by d.job_id, l.cost_code
) a on a.job_id = e.job_id and a.cost_code = e.cost_code;

-- Row level security with no policies: only the server's secret key can read or write.
alter table public.jobs enable row level security;
alter table public.estimate_lines enable row level security;
alter table public.documents enable row level security;
alter table public.document_lines enable row level security;
alter table public.alerts enable row level security;

-- Supabase may grant new tables to the public roles by default. Take that away too.
revoke all on
  public.jobs, public.estimate_lines, public.documents,
  public.document_lines, public.alerts, public.job_budget
from anon, authenticated;

grant select, insert, update, delete on
  public.jobs, public.estimate_lines, public.documents,
  public.document_lines, public.alerts
to service_role;

grant select on public.job_budget to service_role;
