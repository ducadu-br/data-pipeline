import inspect

from src.ingest.ingest_job import main
from src.utils.event_bool import event_bool


def test_ingest_job_default_excludes_cashiers():
    # Assinatura default — horário de vendas não puxa caixa até include_cashiers explícito (R9).
    sig = inspect.signature(main)
    assert sig.parameters["include_cashiers"].default is False


def test_event_bool_parses_string_false():
    assert event_bool("false") is False
    assert event_bool("FALSE") is False
    assert event_bool("0") is False
    assert event_bool(True) is True
    assert event_bool("true") is True