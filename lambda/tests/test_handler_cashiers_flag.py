from src.ingest import ingest_job


def test_ingest_job_default_excludes_cashiers():
    # Assinatura default — horário de vendas não puxa caixa até include_cashiers explícito (R9).
    import inspect

    sig = inspect.signature(ingest_job.main)
    assert sig.parameters["include_cashiers"].default is False