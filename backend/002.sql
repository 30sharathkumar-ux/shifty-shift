alter table workers add column if not exists cadence text not null default 'off';
create table if not exists briefings(
 worker uuid not null references workers on delete cascade,
 day date not null, slot text not null, content jsonb not null,
 primary key(worker,day,slot)
);
