-- PhotoWalk AI: Supabase (Postgres) schema with Row Level Security.
-- Mirrors backend/database/local_store.py. Not connected yet: the demo runs on SQLite.
-- Differences from the demo: Supabase Auth replaces users/password_hash, and user ids are uuids.
-- The FastAPI backend should use the service-role key; RLS protects direct client access.

create table public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    name text not null,
    created_at timestamptz not null default now()
);

create table public.user_preferences (
    user_id uuid primary key references public.profiles(id) on delete cascade,
    preferences jsonb not null,
    onboarding_completed boolean not null default false,
    updated_at timestamptz not null default now()
);

create table public.photography_styles (
    id bigint generated always as identity primary key,
    style_name text not null unique,
    description text not null
);

create table public.events (
    id bigint generated always as identity primary key,
    organizer_id uuid references public.profiles(id) on delete set null,
    organizer_name text not null,
    title text not null,
    description text not null,
    city text not null,
    exact_location text not null,
    latitude double precision,
    longitude double precision,
    event_date date not null,
    start_time time not null,
    end_time time not null,
    photography_style text not null references public.photography_styles(style_name),
    experience_level text not null check (experience_level in ('Beginner', 'Intermediate', 'Advanced', 'Professional')),
    max_participants integer not null check (max_participants > 0),
    registration_fee integer not null default 0 check (registration_fee >= 0),
    equipment_recommendations text not null default '',
    image_url text,
    event_status text not null default 'pending_approval'
        check (event_status in ('pending_approval', 'published', 'rejected', 'cancelled')),
    is_synthetic boolean not null default false,
    created_at timestamptz not null default now(),
    check (end_time > start_time)
);
create index idx_events_city_date on public.events (city, event_date);
create index idx_events_status on public.events (event_status);

create table public.registrations (
    id bigint generated always as identity primary key,
    event_id bigint not null references public.events(id) on delete cascade,
    user_id uuid not null references public.profiles(id) on delete cascade,
    booking_status text not null default 'confirmed' check (booking_status in ('confirmed', 'waitlisted', 'cancelled')),
    payment_status text not null default 'not_required' check (payment_status in ('not_required', 'demo_pending', 'demo_paid')),
    amount integer not null default 0,
    registered_at timestamptz not null default now(),
    unique (event_id, user_id)
);

create table public.agent_logs (
    id bigint generated always as identity primary key,
    user_id uuid references public.profiles(id) on delete set null,
    agent_name text not null,
    task text not null,
    input_summary text not null,
    output_summary text not null,
    execution_status text not null check (execution_status in ('success', 'error')),
    created_at timestamptz not null default now()
);

-- Row Level Security
alter table public.profiles enable row level security;
alter table public.user_preferences enable row level security;
alter table public.photography_styles enable row level security;
alter table public.events enable row level security;
alter table public.registrations enable row level security;
alter table public.agent_logs enable row level security;

create policy "own profile" on public.profiles for all using (id = auth.uid()) with check (id = auth.uid());
create policy "own preferences" on public.user_preferences for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "styles are public" on public.photography_styles for select using (true);

create policy "published events are public" on public.events for select using (event_status = 'published' or organizer_id = auth.uid());
create policy "organizers create own events" on public.events for insert with check (organizer_id = auth.uid());
create policy "organizers edit own events" on public.events for update using (organizer_id = auth.uid()) with check (organizer_id = auth.uid());

create policy "own registrations" on public.registrations for select using (user_id = auth.uid());
-- Inserts and cancellations go through the backend (service role) so capacity, waitlist and
-- duplicate checks stay in one transactional place.

-- agent_logs has no client policy on purpose: only the backend service role reads and writes it.

insert into public.photography_styles (style_name, description) values
    ('Street', 'Candid life, light and people in public spaces.'),
    ('Nature', 'Gardens, lakes, birds and quiet natural scenes.'),
    ('Portrait', 'People, expression and natural-light portraits.'),
    ('Architecture', 'Lines, structure and heritage buildings.'),
    ('Travel', 'Places, culture and storytelling on the move.'),
    ('Night', 'Long exposure, city lights and low-light technique.'),
    ('Wildlife', 'Birds and animals in their habitat.'),
    ('Landscape', 'Wide scenes, sunrise and sunset light.')
on conflict do nothing;
