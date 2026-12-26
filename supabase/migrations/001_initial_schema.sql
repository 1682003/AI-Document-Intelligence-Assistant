-- DocuMind cloud schema: Supabase Auth + PostgreSQL + pgvector + private Storage.
-- Embeddings use 768 dimensions; configure the embedding provider to return 768 dimensions.
-- Apply this migration in the Supabase SQL Editor or with the Supabase CLI.

create extension if not exists vector with schema extensions;

create table if not exists public.documents (
    id uuid primary key,
    user_id uuid not null references auth.users(id) on delete cascade,
    original_filename text not null,
    storage_path text not null unique,
    file_size_bytes bigint not null check (file_size_bytes > 0),
    mime_type text not null default 'application/pdf',
    status text not null default 'uploaded'
        check (status in ('uploaded', 'processing', 'indexed', 'failed')),
    total_pages integer,
    total_chunks integer not null default 0,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists documents_user_created_idx
    on public.documents (user_id, created_at desc);

create table if not exists public.document_chunks (
    id bigserial primary key,
    document_id uuid not null references public.documents(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    chunk_number integer not null check (chunk_number >= 0),
    content text not null,
    section text,
    start_index integer,
    end_index integer,
    embedding extensions.vector(768),
    created_at timestamptz not null default now(),
    unique (document_id, chunk_number)
);

create index if not exists document_chunks_document_idx
    on public.document_chunks (document_id, chunk_number);

create index if not exists document_chunks_user_idx
    on public.document_chunks (user_id);

create table if not exists public.conversation_sessions (
    id uuid primary key,
    user_id uuid not null references auth.users(id) on delete cascade,
    document_id uuid not null references public.documents(id) on delete cascade,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists conversation_sessions_user_document_idx
    on public.conversation_sessions (user_id, document_id);

create table if not exists public.conversation_messages (
    id bigserial primary key,
    session_id uuid not null references public.conversation_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    document_id uuid not null references public.documents(id) on delete cascade,
    role text not null check (role in ('user', 'assistant')),
    content text not null,
    created_at timestamptz not null default now()
);

create index if not exists conversation_messages_session_idx
    on public.conversation_messages (session_id, document_id, id);

alter table public.documents enable row level security;
alter table public.document_chunks enable row level security;
alter table public.conversation_sessions enable row level security;
alter table public.conversation_messages enable row level security;

drop policy if exists "Users manage their own documents" on public.documents;
create policy "Users manage their own documents"
    on public.documents for all
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

drop policy if exists "Users manage their own chunks" on public.document_chunks;
create policy "Users manage their own chunks"
    on public.document_chunks for all
    using (auth.uid() = user_id)
    with check (
        auth.uid() = user_id
        and exists (
            select 1 from public.documents d
            where d.id = document_id and d.user_id = auth.uid()
        )
    );

drop policy if exists "Users manage their own sessions" on public.conversation_sessions;
create policy "Users manage their own sessions"
    on public.conversation_sessions for all
    using (auth.uid() = user_id)
    with check (
        auth.uid() = user_id
        and exists (
            select 1 from public.documents d
            where d.id = document_id and d.user_id = auth.uid()
        )
    );

drop policy if exists "Users manage their own messages" on public.conversation_messages;
create policy "Users manage their own messages"
    on public.conversation_messages for all
    using (auth.uid() = user_id)
    with check (
        auth.uid() = user_id
        and exists (
            select 1 from public.documents d
            where d.id = document_id and d.user_id = auth.uid()
        )
        and exists (
            select 1 from public.conversation_sessions s
            where s.id = session_id and s.user_id = auth.uid()
        )
    );

-- Private bucket. Object paths must begin with the authenticated user's UUID.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('documents', 'documents', false, 10485760, array['application/pdf'])
on conflict (id) do update
set public = false,
    file_size_limit = 10485760,
    allowed_mime_types = array['application/pdf'];

drop policy if exists "Users read their own PDF objects" on storage.objects;
create policy "Users read their own PDF objects"
    on storage.objects for select
    using (
        bucket_id = 'documents'
        and (storage.foldername(name))[1] = auth.uid()::text
    );

drop policy if exists "Users upload their own PDF objects" on storage.objects;
create policy "Users upload their own PDF objects"
    on storage.objects for insert
    with check (
        bucket_id = 'documents'
        and (storage.foldername(name))[1] = auth.uid()::text
    );

drop policy if exists "Users delete their own PDF objects" on storage.objects;
create policy "Users delete their own PDF objects"
    on storage.objects for delete
    using (
        bucket_id = 'documents'
        and (storage.foldername(name))[1] = auth.uid()::text
    );

-- Supabase API roles need SQL privileges in addition to the RLS policies above.
-- RLS continues to restrict every row to the authenticated user's own data.
grant usage on schema public to authenticated;
grant select, insert, update, delete
    on table public.documents,
              public.document_chunks,
              public.conversation_sessions,
              public.conversation_messages
    to authenticated;
grant usage, select on all sequences in schema public to authenticated;
