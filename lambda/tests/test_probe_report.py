from src.saipos_account.cashiers import probe_report_ok, public_probe_report


def test_probe_ok_false_when_all_no_token():
    report = [{"ok": False, "error": "no_token"} for _ in range(4)]
    assert probe_report_ok(report) is False


def test_probe_ok_false_when_only_two_tested():
    report = [
        {"ok": True},
        {"ok": True},
        {"ok": False, "error": "no_token"},
        {"ok": False, "error": "no_token"},
    ]
    assert probe_report_ok(report, expected_stores=4) is False


def test_probe_ok_false_when_one_403():
    report = [
        {"ok": True, "store": "barra"},
        {"ok": False, "status": 403, "store": "botafogo"},
        {"ok": True, "store": "tijuca"},
        {"ok": True, "store": "leblon"},
    ]
    assert probe_report_ok(report) is False


def test_probe_ok_true_when_four_ok():
    report = [{"ok": True, "store": s} for s in ("barra", "botafogo", "tijuca", "leblon")]
    assert probe_report_ok(report) is True


def test_public_probe_strips_hint():
    report = [{"ok": False, "hint": "secret body"}]
    assert "hint" not in public_probe_report(report)[0]