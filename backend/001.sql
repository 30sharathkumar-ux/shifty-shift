create table if not exists workers(
 id uuid primary key default gen_random_uuid(), token_hash text unique not null,
 profile jsonb not null, cash numeric(14,2), expected numeric(14,2), reserve numeric(14,2) default 0,
 currency text default 'INR' check(currency='INR'), consent boolean default false,
 created_at timestamptz default now(), updated_at timestamptz default now()
);
create table if not exists sources(
 id uuid primary key default gen_random_uuid(), worker uuid references workers on delete cascade,
 name text not null, created_at timestamptz default now(), unique(worker,name)
);
create table if not exists ledger(
 id uuid primary key default gen_random_uuid(), worker uuid not null references workers on delete cascade,
 kind text not null, label text not null, source text, amount numeric(14,2) not null check(amount>0),
 tips numeric(14,2), bonus numeric(14,2), deduction numeric(14,2), currency text default 'INR' check(currency='INR'),
 day date not null, payout date, frequency text, reference text, origin text not null,
 verification text default 'unverified', fingerprint text, created_at timestamptz default now(),
 foreign key(worker,source) references sources(worker,name), unique(worker,fingerprint)
);
create index if not exists entries_by_day on ledger(worker,day);
create table if not exists events(
 id uuid primary key default gen_random_uuid(), worker uuid references workers on delete cascade,
 action text not null, details jsonb not null, created_at timestamptz default now()
);
create index if not exists history on events(worker,created_at);
