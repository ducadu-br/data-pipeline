import json
import os
import boto3
from datetime import datetime, date, time, timedelta, timezone

from src.ingest.ingest_job import main
from src.ingest_guard import validate_neon_target
from src.utils.event_bool import event_bool


def _parse_event(event: dict) -> tuple[datetime, datetime, bool, list[str] | None]:
    today: date = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)
    lookback_days = int(event.get("lookback_days") or 2)

    raw_start = event.get("start_date")
    raw_end = event.get("end_date")
    incremental: bool = event.get("incremental", False)
    stores: list[str] | None = event.get("stores") or None  # ex: ["botafogo", "barra"]

    try:
        start_date = datetime.combine(
            datetime.strptime(raw_start, "%Y-%m-%d").date() if raw_start else yesterday - timedelta(days=lookback_days - 1),
            time.min,
            tzinfo=timezone.utc,
        )
        end_date = datetime.combine(
            datetime.strptime(raw_end, "%Y-%m-%d").date() if raw_end else yesterday,
            time.max,
            tzinfo=timezone.utc,
        )
    except ValueError as e:
        raise ValueError(f"Formato de data inválido: {e}. Use YYYY-MM-DD.") from e

    if start_date > end_date:
        raise ValueError(f"start_date ({raw_start}) não pode ser maior que end_date ({raw_end})")

    return start_date, end_date, incremental, stores


def _schedule_retry(event: dict, function_arn: str, delay_minutes: int = 60) -> None:
    scheduler_role_arn = os.getenv("SCHEDULER_ROLE_ARN")
    if not scheduler_role_arn:
        print("[WARN] SCHEDULER_ROLE_ARN não definida — retry não agendado")
        return

    fire_at = datetime.now(timezone.utc) + timedelta(minutes=delay_minutes)
    schedule_name = f"ingest-retry-{fire_at.strftime('%Y%m%dT%H%M%S')}"

    try:
        boto3.client("scheduler", region_name="sa-east-1").create_schedule(
            Name=schedule_name,
            ScheduleExpression=f"at({fire_at.strftime('%Y-%m-%dT%H:%M:%S')})",
            ScheduleExpressionTimezone="UTC",
            FlexibleTimeWindow={"Mode": "OFF"},
            Target={
                "Arn": function_arn,
                "RoleArn": scheduler_role_arn,
                "Input": json.dumps(event),
            },
            ActionAfterCompletion="DELETE",
        )
        print(f"[RETRY-SCHEDULED] Retry agendado para {fire_at.strftime('%Y-%m-%dT%H:%M:%S')} UTC — {schedule_name}")
    except Exception as e:
        print(f"[WARN] Falha ao agendar retry: {e}")


def _emit_cashiers_error_metric(erros: int) -> None:
    if erros <= 0:
        return
    try:
        boto3.client("cloudwatch", region_name="sa-east-1").put_metric_data(
            Namespace="Ducadu/IngestSaipos",
            MetricData=[
                {
                    "MetricName": "CashiersIngestErrors",
                    "Value": float(erros),
                    "Unit": "Count",
                }
            ],
        )
    except Exception as e:
        print(f"[WARN] métrica CashiersIngestErrors: {e}")


def lambda_handler(event: dict, context) -> dict:
    validate_neon_target()
    print(f"[EVENT] {json.dumps(event)}")

    if event.get("action") == "probe_cashiers":
        from src.saipos_account.cashiers import probe_cashiers_auth, probe_report_ok, public_probe_report

        report = probe_cashiers_auth()
        ok_all = probe_report_ok(report)
        public = public_probe_report(report)
        print(f"[PROBE-CASHIERS] ok={ok_all} stores={len(public)}")
        return {
            "statusCode": 200 if ok_all else 502,
            "body": json.dumps({"probe": "cashiers", "ok": ok_all, "stores": public}),
        }

    if event.get("action") == "ingest_cashiers":
        try:
            start_date, end_date, _, stores = _parse_event(event)
        except ValueError as e:
            return {"statusCode": 400, "body": json.dumps({"error": str(e)})}
        from src.ingest.cashiers import main as ingest_cashiers

        result = ingest_cashiers(
            opened_from=start_date.date(),
            opened_to=end_date.date(),
            stores=stores,
        )
        if result is None:
            return {"statusCode": 400, "body": json.dumps({"error": "SAIPOS_CONTA_ID/PWD ausentes"})}
        n_erros = len(result.erros)
        ok = n_erros == 0
        if n_erros:
            _emit_cashiers_error_metric(n_erros)
            retry_event = {
                "action": "ingest_cashiers",
                "lookback_days": event.get("lookback_days") or 8,
            }
            if event.get("stores"):
                retry_event["stores"] = event["stores"]
            if context and getattr(context, "invoked_function_arn", None):
                _schedule_retry(retry_event, context.invoked_function_arn)
        return {
            "statusCode": 200 if ok else 502,
            "body": json.dumps(
                {
                    "action": "ingest_cashiers",
                    "ok": ok,
                    "caixas": len(result.caixas),
                    "movs": len(result.movs),
                    "erros": n_erros,
                }
            ),
        }

    try:
        start_date, end_date, incremental, stores = _parse_event(event)
    except ValueError as e:
        print(f"[ERROR] Parâmetro inválido: {e}")
        return {"statusCode": 400, "body": json.dumps({"error": str(e)})}

    include_cashiers = event_bool(event.get("include_cashiers"), default=False)
    print(
        f"[CONFIG] start={start_date.date()} end={end_date.date()} incremental={incremental} "
        f"stores={stores or 'all'} include_cashiers={include_cashiers}"
    )

    try:
        main(
            start_date=start_date,
            end_date=end_date,
            incremental=incremental,
            stores=stores,
            include_cashiers=include_cashiers,
        )
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Ingestion completed",
                "start_date": str(start_date.date()),
                "end_date": str(end_date.date()),
                "incremental": incremental,
                "stores": stores or "all",
            }),
        }

    except Exception as e:
        print(f"[ERROR] Falha na ingestão: {e}")

        retry_event = {
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "incremental": incremental,
            **({"stores": stores} if stores else {}),
        }
        _schedule_retry(retry_event, context.invoked_function_arn)

        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
