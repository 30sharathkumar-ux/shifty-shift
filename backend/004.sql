alter table workers add column if not exists feed_enabled boolean not null default false;
create unique index if not exists ledger_reference on ledger(worker,source,reference) where reference is not null and source is not null;
