"""Parse cashiers — paridade com extrair_saipos.js (sem rede)."""

from src.saipos_account.cashiers_parse import parse_cashier_row


def test_parse_cashier_retirada_reforco():
    c = {
        "id_store_cashier": 99,
        "opened_at": "2026-10-20T14:00:00.000Z",
        "closed_at": "2026-10-20T23:00:00.000Z",
        "open_notes": " obs ",
        "close_notes": "",
        "notes_revision": "",
        "user": {"full_name": "Maria"},
        "cashier_pay_types": [
            {"id_store_payment_type": 1, "cash_value": 100.0, "expected_value": 250.0},
        ],
        "cashiers_transactions": [
            {
                "id_store_cashier_transaction": 1,
                "created_at": "2026-10-20T14:00:00.000Z",
                "transaction_value": 200.0,
                "id_store_payment_type": 1,
            },
            {
                "id_store_cashier_transaction": 2,
                "created_at": "2026-10-20T16:00:00.000Z",
                "transaction_value": -30.0,
                "notes": "compra",
            },
            {
                "id_store_cashier_transaction": 3,
                "created_at": "2026-10-20T17:00:00.000Z",
                "transaction_value": 10.0,
                "notes": "troco",
            },
        ],
    }
    line, movs = parse_cashier_row(c, "BARRA", {})
    assert line[0] == "99"
    assert line[1] == "BARRA"
    assert line[4] == 200.0  # abertura
    assert line[6] == -30.0
    assert line[7] == 10.0
    assert line[8] == 100.0
    assert line[5] == 70.0  # vendas dinheiro: 250 - 200 - (-30) - 10
    assert len(movs) == 2
    assert movs[0][5] == "Retirada"
    assert movs[1][5] == "Reforço"