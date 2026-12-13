alter table workers add column if not exists recovery_hash text unique;
alter table workers add column if not exists expires_at timestamptz default (now()+interval '7 days');
