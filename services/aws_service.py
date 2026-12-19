"""AWS cloud integration layer (Bedrock, DynamoDB, SNS, EventBridge) with honest local fallback."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from config import CONFIG, LOCAL_DB_PATH


def _init_local_db() -> None:
    LOCAL_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS journeys (
                journey_id TEXT PRIMARY KEY,
                created_at_utc TEXT NOT NULL,
                user_id TEXT NOT NULL DEFAULT 'guest',
                origin_station TEXT NOT NULL,
                hub_station TEXT NOT NULL,
                destination_station TEXT NOT NULL,
                risk_category TEXT NOT NULL,
                risk_score INTEGER NOT NULL,
                expected_delay_minutes INTEGER NOT NULL,
                safety_margin_minutes INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                persistence_backend TEXT NOT NULL
            )
            """
        )
        try:
            conn.execute("ALTER TABLE journeys ADD COLUMN user_id TEXT NOT NULL DEFAULT 'guest'")
        except sqlite3.OperationalError:
            pass
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id TEXT PRIMARY KEY,
                created_at_utc TEXT NOT NULL,
                severity TEXT NOT NULL,
                trigger_reason TEXT NOT NULL,
                message TEXT NOT NULL,
                delivery_mode TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _create_boto_session() -> boto3.Session:
    return boto3.Session(region_name=CONFIG.aws_region)


def get_aws_status(verify_live_sts: bool = False) -> dict[str, Any]:
    """
    Report honest AWS service readiness. Never claims a service is connected when unconfigured.
    """
    has_creds = CONFIG.has_aws_credentials
    identity_arn = None
    sts_error = None

    if has_creds and verify_live_sts:
        try:
            sts = _create_boto_session().client("sts")
            identity_arn = sts.get_caller_identity().get("Arn")
        except (BotoCoreError, ClientError, NoCredentialsError) as exc:
            sts_error = str(exc)

    return {
        "aws_region": CONFIG.aws_region,
        "credentials_configured": has_creds,
        "sts_verified": bool(identity_arn),
        "identity_arn": identity_arn,
        "sts_error": sts_error,
        "bedrock": {
            "model_id": CONFIG.bedrock_model_id,
            "mode": "READY_FOR_BEDROCK" if has_creds else "LOCAL_TOOL_GROUNDED_FALLBACK",
        },
        "dynamodb": {
            "journeys_table": CONFIG.dynamodb_journeys_table,
            "alerts_table": CONFIG.dynamodb_alerts_table,
            "mode": "AWS_DYNAMODB_IF_TABLE_EXISTS" if has_creds else "LOCAL_SQLITE_FALLBACK",
        },
        "sns": {
            "topic_configured": bool(CONFIG.sns_topic_arn),
            "mode": "AWS_SNS_LIVE" if (has_creds and CONFIG.sns_topic_arn) else "SIMULATED_ALERTS_ONLY",
        },
        "eventbridge": {
            "bus_name": CONFIG.eventbridge_bus_name,
            "mode": "AWS_EVENTBRIDGE_READY" if has_creds else "SIMULATED_EVENTS_ONLY",
        },
    }


def save_journey_record(
    journey_payload: dict[str, Any],
    assessment_payload: dict[str, Any],
    *,
    user_id: str = "guest",
    use_aws: bool = True,
) -> dict[str, Any]:
    """Persist a journey assessment to Amazon DynamoDB (if configured) and local SQLite."""
    _init_local_db()
    journey_id = str(uuid.uuid4())[:12]
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    combined = {
        "journey_id": journey_id,
        "created_at_utc": created_at,
        "user_id": user_id,
        "journey": journey_payload,
        "assessment": assessment_payload,
    }

    backend = "LOCAL_SQLITE_FALLBACK"
    aws_error = None

    if use_aws and CONFIG.has_aws_credentials:
        try:
            ddb = _create_boto_session().resource("dynamodb")
            table = ddb.Table(CONFIG.dynamodb_journeys_table)
            table.put_item(
                Item={
                    "journey_id": journey_id,
                    "created_at_utc": created_at,
                    "user_id": user_id,
                    "origin_station": journey_payload.get("origin_station", ""),
                    "hub_station": journey_payload.get("hub_station", ""),
                    "destination_station": journey_payload.get("destination_station", ""),
                    "risk_category": assessment_payload.get("risk_category", ""),
                    "risk_score": int(assessment_payload.get("risk_score", 0)),
                    "expected_delay_minutes": int(assessment_payload.get("expected_delay_minutes", 0)),
                    "safety_margin_minutes": int(assessment_payload.get("safety_margin_minutes", 0)),
                    "payload_json": json.dumps(combined),
                }
            )
            backend = "AWS_DYNAMODB"
        except (BotoCoreError, ClientError, NoCredentialsError) as exc:
            aws_error = str(exc)

    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO journeys (
                journey_id, created_at_utc, user_id, origin_station, hub_station, destination_station,
                risk_category, risk_score, expected_delay_minutes, safety_margin_minutes,
                payload_json, persistence_backend
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                journey_id,
                created_at,
                user_id,
                journey_payload.get("origin_station", ""),
                journey_payload.get("hub_station", ""),
                journey_payload.get("destination_station", ""),
                assessment_payload.get("risk_category", ""),
                int(assessment_payload.get("risk_score", 0)),
                int(assessment_payload.get("expected_delay_minutes", 0)),
                int(assessment_payload.get("safety_margin_minutes", 0)),
                json.dumps(combined),
                backend,
            ),
        )
        conn.commit()

    return {
        "journey_id": journey_id,
        "created_at_utc": created_at,
        "user_id": user_id,
        "persistence_backend": backend,
        "aws_error": aws_error,
    }


def list_journey_records(
    limit: int = 25,
    *,
    user_id: str | None = None,
    use_aws: bool = True,
) -> list[dict[str, Any]]:
    """List saved journey assessments from Amazon DynamoDB when configured, with local SQLite fallback."""
    if use_aws and CONFIG.has_aws_credentials:
        try:
            ddb = _create_boto_session().resource("dynamodb")
            table = ddb.Table(CONFIG.dynamodb_journeys_table)
            items = table.scan(Limit=limit).get("Items", [])
            if items:
                normalized = []
                for it in items:
                    item_uid = it.get("user_id", "guest")
                    if user_id and item_uid != user_id:
                        continue
                    normalized.append(
                        {
                            "journey_id": it.get("journey_id", ""),
                            "created_at_utc": it.get("created_at_utc", ""),
                            "user_id": item_uid,
                            "origin_station": it.get("origin_station", ""),
                            "hub_station": it.get("hub_station", ""),
                            "destination_station": it.get("destination_station", ""),
                            "risk_category": it.get("risk_category", ""),
                            "risk_score": int(it.get("risk_score", 0)),
                            "expected_delay_minutes": int(it.get("expected_delay_minutes", 0)),
                            "safety_margin_minutes": int(it.get("safety_margin_minutes", 0)),
                            "persistence_backend": "AWS_DYNAMODB",
                            "payload_json": it.get("payload_json", "{}"),
                        }
                    )
                normalized.sort(key=lambda x: x["created_at_utc"], reverse=True)
                return normalized[:limit]
        except (BotoCoreError, ClientError, NoCredentialsError):
            pass

    _init_local_db()
    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if user_id:
            rows = conn.execute(
                """
                SELECT journey_id, created_at_utc, user_id, origin_station, hub_station, destination_station,
                       risk_category, risk_score, expected_delay_minutes, safety_margin_minutes,
                       persistence_backend, payload_json
                FROM journeys
                WHERE user_id = ?
                ORDER BY created_at_utc DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT journey_id, created_at_utc, user_id, origin_station, hub_station, destination_station,
                       risk_category, risk_score, expected_delay_minutes, safety_margin_minutes,
                       persistence_backend, payload_json
                FROM journeys
                ORDER BY created_at_utc DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def publish_sns_alert(
    *,
    subject: str,
    message: str,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    """Publish alert to Amazon SNS when configured; otherwise record as clearly simulated."""
    if CONFIG.has_aws_credentials and CONFIG.sns_topic_arn:
        try:
            sns = _create_boto_session().client("sns")
            resp = sns.publish(
                TopicArn=CONFIG.sns_topic_arn,
                Subject=subject[:100],
                Message=message,
                MessageAttributes={
                    "RiskCategory": {
                        "DataType": "String",
                        "StringValue": str(metadata.get("risk_category", "UNKNOWN")),
                    }
                },
            )
            return {
                "delivered_to_aws": True,
                "delivery_mode": "AWS_SNS_DELIVERED",
                "message_id": resp.get("MessageId"),
                "error": None,
            }
        except (BotoCoreError, ClientError, NoCredentialsError) as exc:
            return {
                "delivered_to_aws": False,
                "delivery_mode": "SIMULATED_LOCAL_ALERT",
                "message_id": None,
                "error": f"SNS publish failed ({exc}); recorded locally as simulated alert.",
            }

    return {
        "delivered_to_aws": False,
        "delivery_mode": "SIMULATED_LOCAL_ALERT",
        "message_id": None,
        "error": "SNS_TOPIC_ARN or AWS credentials not configured; alert simulated locally.",
    }


def emit_eventbridge_risk_event(detail: dict[str, Any]) -> dict[str, Any]:
    """Emit a FogGuardRiskEvaluated event to Amazon EventBridge when AWS credentials exist."""
    if CONFIG.has_aws_credentials:
        try:
            events = _create_boto_session().client("events")
            resp = events.put_events(
                Entries=[
                    {
                        "Source": "fogguard.ai.connections",
                        "DetailType": "ConnectionRiskEvaluated",
                        "Detail": json.dumps(detail),
                        "EventBusName": CONFIG.eventbridge_bus_name,
                    }
                ]
            )
            failed = resp.get("FailedEntryCount", 0)
            return {
                "sent": failed == 0,
                "mode": "AWS_EVENTBRIDGE_LIVE" if failed == 0 else "AWS_EVENTBRIDGE_PARTIAL_ERROR",
                "response": resp,
            }
        except (BotoCoreError, ClientError, NoCredentialsError) as exc:
            return {
                "sent": False,
                "mode": "SIMULATED_EVENTBRIDGE_EVENT",
                "error": str(exc),
            }

    return {
        "sent": False,
        "mode": "SIMULATED_EVENTBRIDGE_EVENT",
        "error": "AWS credentials not configured.",
    }


def save_alert_record(
    *,
    severity: str,
    trigger_reason: str,
    message: str,
    delivery_mode: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Persist an alert to DynamoDB (if configured) and local SQLite."""
    _init_local_db()
    alert_id = f"ALT-{str(uuid.uuid4())[:8].upper()}"
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if CONFIG.has_aws_credentials:
        try:
            ddb = _create_boto_session().resource("dynamodb")
            table = ddb.Table(CONFIG.dynamodb_alerts_table)
            table.put_item(
                Item={
                    "alert_id": alert_id,
                    "created_at_utc": created_at,
                    "severity": severity,
                    "trigger_reason": trigger_reason,
                    "message": message,
                    "delivery_mode": delivery_mode,
                    "payload_json": json.dumps(payload),
                }
            )
        except (BotoCoreError, ClientError, NoCredentialsError):
            pass

    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO alerts (alert_id, created_at_utc, severity, trigger_reason, message, delivery_mode, payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (alert_id, created_at, severity, trigger_reason, message, delivery_mode, json.dumps(payload)),
        )
        conn.commit()

    return {
        "alert_id": alert_id,
        "created_at_utc": created_at,
        "severity": severity,
        "trigger_reason": trigger_reason,
        "message": message,
        "delivery_mode": delivery_mode,
    }


def list_alert_records(limit: int = 30, *, use_aws: bool = True) -> list[dict[str, Any]]:
    """List persisted passenger alerts from DynamoDB when configured, with local SQLite fallback."""
    if use_aws and CONFIG.has_aws_credentials:
        try:
            ddb = _create_boto_session().resource("dynamodb")
            table = ddb.Table(CONFIG.dynamodb_alerts_table)
            items = table.scan(Limit=limit).get("Items", [])
            if items:
                normalized = [
                    {
                        "alert_id": it.get("alert_id", ""),
                        "created_at_utc": it.get("created_at_utc", ""),
                        "severity": it.get("severity", ""),
                        "trigger_reason": it.get("trigger_reason", ""),
                        "message": it.get("message", ""),
                        "delivery_mode": it.get("delivery_mode", ""),
                        "payload_json": it.get("payload_json", "{}"),
                    }
                    for it in items
                ]
                normalized.sort(key=lambda x: x["created_at_utc"], reverse=True)
                return normalized[:limit]
        except (BotoCoreError, ClientError, NoCredentialsError):
            pass

    _init_local_db()
    with sqlite3.connect(LOCAL_DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT alert_id, created_at_utc, severity, trigger_reason, message, delivery_mode, payload_json
            FROM alerts
            ORDER BY created_at_utc DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
