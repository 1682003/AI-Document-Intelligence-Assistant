from app.services.vector_service import (
    _rank_chunks,
    _is_relevant,
    tokenize
)


def test_tokenize_removes_common_stop_words():
    tokens = tokenize("Where did I work as a Python developer?")

    assert "where" not in tokens
    assert "did" not in tokens
    assert "python" in tokens
    assert "developer" in tokens


def test_skills_section_gets_priority_for_programming_language_query():
    query = "Which programming languages do I know?"

    chunks = [
        {
            "text": "Solved coding problems using algorithms.",
            "metadata": {"section": "PROBLEM SOLVING & DATA STRUCTURES"},
            "distance": 1.15
        },
        {
            "text": "Frameworks: FastAPI. Libraries: Pandas and NumPy.",
            "metadata": {"section": "SKILLS"},
            "distance": 1.01
        }
    ]

    ranked = _rank_chunks(query, chunks)

    assert ranked[0]["metadata"]["section"] == "SKILLS"


def test_work_experience_section_gets_priority_for_internship_query():
    query = "Where did I work as a Data Scientist Intern?"

    chunks = [
        {
            "text": "Software Engineer with Python skills.",
            "metadata": {"section": "SUMMARY"},
            "distance": 1.30
        },
        {
            "text": "Data Scientist Intern at Example Technologies.",
            "metadata": {"section": "WORK EXPERIENCE"},
            "distance": 0.99
        }
    ]

    ranked = _rank_chunks(query, chunks)

    assert ranked[0]["metadata"]["section"] == "WORK EXPERIENCE"
    assert _is_relevant(ranked[0])


def test_irrelevant_salary_chunks_are_filtered():
    query = "What was my monthly salary during my internship?"

    chunks = [
        {
            "text": "Data Scientist Intern at Example Technologies.",
            "metadata": {"section": "WORK EXPERIENCE"},
            "distance": 1.50
        },
        {
            "text": "Software Engineer with strong Python foundations.",
            "metadata": {"section": "SUMMARY"},
            "distance": 1.63
        }
    ]

    ranked = _rank_chunks(query, chunks)

    assert not any(_is_relevant(item) for item in ranked)


def test_relevant_chunk_with_multiple_keyword_matches_is_kept():
    query = "Where did I work as a Data Scientist Intern?"

    chunks = [
        {
            "text": "Data Scientist Intern at IT technology Indore.",
            "metadata": {"section": "WORK EXPERIENCE"},
            "distance": 0.99
        }
    ]

    ranked = _rank_chunks(query, chunks)

    assert len(ranked) == 1
    assert ranked[0]["keyword_score"] >= 2
    assert _is_relevant(ranked[0])


def test_semantically_close_chunk_can_be_kept_without_keyword_overlap():
    chunks = [
        {
            "text": "Relevant content expressed using different words.",
            "metadata": {"section": "SUMMARY"},
            "distance": 0.90
        }
    ]

    ranked = _rank_chunks("Explain this document", chunks)

    assert _is_relevant(ranked[0])


def test_distant_chunk_without_keyword_overlap_is_rejected():
    chunks = [
        {
            "text": "Unrelated content about another topic.",
            "metadata": {"section": "SUMMARY"},
            "distance": 1.60
        }
    ]

    ranked = _rank_chunks("What is the monthly salary?", chunks)

    assert not _is_relevant(ranked[0])
