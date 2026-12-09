from src.saipos_account.cashiers import probe_report_ok


def test_probe_ok_false_when_all_no_token():
    report = [{"ok": False, "error": "no_token"} for _ in range(4)]
    assert probe_report_ok(report) is False


def test_probe_ok_false_when_one_403():
    report = [
        {"ok": True, "store": "barra"},
        {"ok": False, "status": 403, "store": "botafogo"},
    ]
    assert probe_report_ok(report) is False


def test_probe_ok_true_when_all_tested_ok():
    report = [
        {"ok": True},
        {"ok": True, "error": "no_token"},
    ]
    assert probe_report_ok(report) is True