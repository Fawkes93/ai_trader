-- Message audience for the AI trader bot. Not a Factor user and not a cTrader account.
-- Run once in the same Supabase project as the other ai_ tables.
-- Service role bypasses RLS.

create table if not exists ai_telegram_subscribers (
  chat_id bigint primary key,
  created_at timestamptz not null default now(),
  status text not null default 'active'
);

alter table ai_telegram_subscribers enable row level security;
