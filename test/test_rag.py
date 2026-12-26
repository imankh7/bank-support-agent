from bank_agent import answer, rag


def test_fresh_collection_drops_old_chunks(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = rag.get_collection()
    old.upsert(ids=["page-9"], documents=["stale chunk"], embeddings=[[0.1] * 4])
    assert rag.get_collection().count() == 1
    assert rag.get_collection(fresh=True).count() == 0


def test_short_handoff_skips_search():
    assert answer.needs_search("escalate", "agent") is False
    assert answer.needs_search("escalate", "I want to complain about a fee") is True
    assert answer.needs_search("direct", "hello there my friend") is False
    assert answer.needs_search("retrieve", "TFSA") is True
