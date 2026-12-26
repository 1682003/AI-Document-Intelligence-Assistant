-- DocuMind cloud vector retrieval.
-- Apply after 001_initial_schema.sql in the Supabase SQL Editor.
-- The RPC runs as the caller (SECURITY INVOKER), so existing RLS policies
-- continue to enforce per-user access. No service-role key is needed.

create index if not exists document_chunks_embedding_hnsw_idx
    on public.document_chunks
    using hnsw (embedding extensions.vector_cosine_ops)
    where embedding is not null;

create or replace function public.match_document_chunks(
    p_query_embedding extensions.vector(768),
    p_match_count integer default 5,
    p_filter_document_id uuid default null
)
returns table (
    chunk_id bigint,
    document_id uuid,
    chunk_number integer,
    content text,
    section text,
    start_index integer,
    end_index integer,
    similarity double precision
)
language sql
stable
security invoker
set search_path = public, extensions
as $$
    select
        c.id as chunk_id,
        c.document_id,
        c.chunk_number,
        c.content,
        c.section,
        c.start_index,
        c.end_index,
        1 - (c.embedding <=> p_query_embedding) as similarity
    from public.document_chunks as c
    where c.user_id = (select auth.uid())
      and c.embedding is not null
      and p_query_embedding is not null
      and (
          p_filter_document_id is null
          or c.document_id = p_filter_document_id
      )
    order by c.embedding <=> p_query_embedding
    limit greatest(1, least(coalesce(p_match_count, 5), 20));
$$;

revoke all on function public.match_document_chunks(
    extensions.vector, integer, uuid
) from public, anon;

grant execute on function public.match_document_chunks(
    extensions.vector, integer, uuid
) to authenticated;

comment on function public.match_document_chunks(
    extensions.vector, integer, uuid
) is
'Returns cosine-similar chunks visible to the authenticated caller; RLS and user_id filtering remain enforced.';
