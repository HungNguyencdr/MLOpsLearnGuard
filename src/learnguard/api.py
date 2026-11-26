from __future__ import annotations

import hmac
import inspect
import json
import os
import sqlite3
import statistics
import time
from functools import wraps
from uuid import uuid4

from dotenv import load_dotenv
from flask import Flask, Response, g, jsonify, request, stream_with_context

from .advisor import (
    configured_assistant_provider,
    configured_assistant_stream_provider,
    configured_provider,
    generate_brief,
)
from .contracts import CUTOFF_DAY, AdvisorReview, CaseDecision
from .db import (
    audit,
    connect,
    create_assistant_thread,
    get_assistant_thread,
    get_brief,
    get_prediction,
    init_db,
    insert_assistant_feedback,
    insert_assistant_message,
    insert_brief,
    list_assistant_messages,
    list_assistant_threads,
    list_cohorts,
    list_predictions,
    list_predictions_summary,
    oidc_subject_is_active,
    oidc_subject_status,
    set_oidc_subject_active,
    utc_now,
)
from .oidc import InvalidAccessToken, verify_access_token

ASSISTANT_HISTORY_LIMIT = 6


class MalformedJSON(ValueError):
    pass


def _wait_for_database(path: str, timeout: float = 60.0, delay: float = 2.0) -> None:
    """Retry the startup schema check while PostgreSQL is still coming up.

    Docker restarts containers in arbitrary order, so the API can start before the
    database host resolves. Without this the container crash-loops and Compose
    reports it as unhealthy even though it recovers a minute later.
    """
    from sqlalchemy.exc import OperationalError

    deadline = time.monotonic() + timeout
    while True:
        try:
            init_db(path)
            return
        except OperationalError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(delay)


def create_app(config: dict | None = None) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config.update(
        DB_PATH=os.getenv("LEARNGUARD_DATABASE_URL") or os.getenv("LEARNGUARD_DB", "learnguard.db"),
        AUTH_MODE=os.getenv("LEARNGUARD_AUTH_MODE", "token"),
        ENVIRONMENT=os.getenv("LEARNGUARD_ENV", "production"),
        ADMIN_TOKEN=os.getenv("LEARNGUARD_ADMIN_TOKEN"),
        ADVISOR_TOKEN=os.getenv("LEARNGUARD_ADVISOR_TOKEN"),
        OIDC_ISSUER=os.getenv("LEARNGUARD_OIDC_ISSUER"),
        OIDC_AUDIENCE=os.getenv("LEARNGUARD_OIDC_AUDIENCE"),
        OIDC_JWKS_URL=os.getenv("LEARNGUARD_OIDC_JWKS_URL"),
        OIDC_ROLES_CLAIM=os.getenv("LEARNGUARD_OIDC_ROLES_CLAIM", "roles"),
        OIDC_ADVISOR_ROLE=os.getenv("LEARNGUARD_OIDC_ADVISOR_ROLE", "advisor"),
        OIDC_ADMIN_ROLE=os.getenv("LEARNGUARD_OIDC_ADMIN_ROLE", "admin"),
    )
    if config:
        app.config.update(config)
    auth_mode = app.config["AUTH_MODE"]
    if auth_mode not in {"token", "oidc"}:
        raise RuntimeError("LEARNGUARD_AUTH_MODE must be token or oidc")
    if (
        auth_mode == "token"
        and not app.config.get("TESTING")
        and app.config["ENVIRONMENT"] not in {"local", "development", "test"}
    ):
        raise RuntimeError("shared bearer tokens are allowed only in local/development")
    if auth_mode == "oidc" and not all(
        app.config.get(key) for key in ("OIDC_ISSUER", "OIDC_AUDIENCE", "OIDC_JWKS_URL")
    ):
        raise RuntimeError("OIDC issuer, audience and JWKS URL are required")
    if auth_mode == "token" and not app.config.get("TESTING"):
        admin_token = app.config.get("ADMIN_TOKEN")
        advisor_token = app.config.get("ADVISOR_TOKEN")
        valid_tokens = all(
            isinstance(token, str) and len(token) >= 32 for token in (admin_token, advisor_token)
        )
        if not valid_tokens:
            raise RuntimeError(
                "Set unique LEARNGUARD_ADMIN_TOKEN and LEARNGUARD_ADVISOR_TOKEN values "
                "of at least 32 characters"
            )
        if hmac.compare_digest(admin_token, advisor_token):
            raise RuntimeError("Admin and advisor tokens must be different")
    _wait_for_database(app.config["DB_PATH"])

    @app.before_request
    def identify():
        g.started_at = time.perf_counter()
        supplied_request_id = request.headers.get("X-Request-ID", "")
        valid_request_id = 1 <= len(supplied_request_id) <= 128 and all(
            char.isalnum() or char in "-_" for char in supplied_request_id
        )
        g.request_id = supplied_request_id if valid_request_id else uuid4().hex
        g.auth_status = "anonymous"
        authorization = request.headers.get("Authorization", "")
        scheme, separator, token = authorization.partition(" ")
        token = token.strip() if separator and scheme.lower() == "bearer" else ""
        g.actor_id, g.actor_role = "anonymous", "anonymous"
        if not token:
            if (
                app.config.get("ENVIRONMENT") in {"local", "development"}
                and not app.config.get("TESTING")
                and app.config.get("AUTH_MODE") == "token"
            ):
                g.actor_id, g.actor_role = "shared-advisor-credential", "advisor"
            return
        if app.config["AUTH_MODE"] == "token":
            if hmac.compare_digest(token, app.config["ADMIN_TOKEN"] or ""):
                g.actor_id, g.actor_role = "shared-admin-credential", "admin"
            elif hmac.compare_digest(token, app.config["ADVISOR_TOKEN"] or "") or (
                app.config.get("ENVIRONMENT") in {"local", "development"}
                and not app.config.get("TESTING")
            ):
                g.actor_id, g.actor_role = "shared-advisor-credential", "advisor"
            return
        try:
            principal = verify_access_token(
                token,
                issuer=app.config["OIDC_ISSUER"],
                audience=app.config["OIDC_AUDIENCE"],
                jwks_url=app.config["OIDC_JWKS_URL"],
                roles_claim=app.config["OIDC_ROLES_CLAIM"],
                advisor_role=app.config["OIDC_ADVISOR_ROLE"],
                admin_role=app.config["OIDC_ADMIN_ROLE"],
            )
        except InvalidAccessToken:
            return
        with connect(app.config["DB_PATH"]) as db:
            if not oidc_subject_is_active(db, principal.subject):
                g.auth_status = "inactive"
                return
        g.actor_id = principal.subject
        g.actor_role = principal.role or "authenticated"

    @app.after_request
    def request_header(response):
        response.headers["X-Request-ID"] = g.request_id
        if response.status_code >= 400 and response.is_json:
            body = response.get_json(silent=True)
            if isinstance(body, dict):
                body.setdefault("request_id", g.request_id)
                response.set_data(json.dumps(body))
                response.mimetype = "application/json"
        app.logger.info(
            json.dumps(
                {
                    "request_id": g.request_id,
                    "component": "api",
                    "endpoint": request.endpoint,
                    "method": request.method,
                    "status": response.status_code,
                    "actor_role": g.actor_role,
                    "latency_ms": round((time.perf_counter() - g.started_at) * 1000),
                }
            )
        )
        return response

    def roles(*allowed):
        def decorate(function):
            @wraps(function)
            def wrapped(*args, **kwargs):
                if g.actor_role == "anonymous":
                    if g.auth_status == "inactive":
                        return jsonify(error="account_disabled", request_id=g.request_id), 403
                    return jsonify(error="authentication_required", request_id=g.request_id), 401
                if g.actor_role not in allowed:
                    return jsonify(error="forbidden", request_id=g.request_id), 403
                return function(*args, **kwargs)

            return wrapped

        return decorate

    def payload():
        if not request.is_json:
            raise MalformedJSON("Content-Type must be application/json")
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise MalformedJSON("JSON object required")
        return body

    def required(body: dict, *keys: str):
        missing = [key for key in keys if key not in body]
        if missing:
            raise ValueError(f"missing fields: {', '.join(missing)}")

    def only_fields(body: dict, *keys: str):
        unknown = sorted(set(body) - set(keys))
        if unknown:
            raise ValueError(f"unknown fields: {', '.join(unknown)}")

    def thread_access_denied(thread: dict):
        """Resource-level authorization: advisors may only touch their own threads.

        Admin access is role-based by design; every other actor must own the thread
        recorded at creation time. Returns a response tuple when access is denied.
        """
        if g.actor_role == "admin" or thread.get("actor_id") == g.actor_id:
            return None
        return jsonify(error="forbidden", request_id=g.request_id), 403

    @app.errorhandler(ValueError)
    def invalid(error):
        return jsonify(error="invalid_request", detail=str(error), request_id=g.request_id), 422

    app.register_error_handler(TypeError, invalid)

    @app.errorhandler(MalformedJSON)
    def malformed(error):
        return jsonify(error="malformed_json", detail=str(error), request_id=g.request_id), 400

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(error="not_found", request_id=g.request_id), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify(error="method_not_allowed", request_id=g.request_id), 405

    @app.errorhandler(sqlite3.Error)
    def database_error(_error):
        # Database drivers may include SQL fragments or values in exceptions.
        app.logger.error("database_error request_id=%s", g.request_id)
        return jsonify(error="database_unavailable", request_id=g.request_id), 503

    @app.get("/live")
    def live():
        return jsonify(status="ok")

    @app.get("/health")
    @app.get("/ready")
    def readiness():
        try:
            with connect(app.config["DB_PATH"]) as db:
                db.execute("SELECT 1 FROM risk_predictions LIMIT 1").fetchone()
        except sqlite3.Error:
            return jsonify(status="unavailable"), 503
        return jsonify(status="ok")

    @app.get("/api/v1/cohorts")
    @roles("advisor", "admin")
    def cohorts():
        with connect(app.config["DB_PATH"]) as db:
            items = list_cohorts(db)
        return jsonify(items=items, count=len(items))

    @app.get("/api/v1/auth/whoami")
    @roles("advisor", "admin")
    def whoami():
        return jsonify(subject=g.actor_id, role=g.actor_role)

    @app.put("/api/v1/admin/oidc-users/<subject>")
    @roles("admin")
    def update_oidc_user(subject):
        body = payload()
        only_fields(body, "active")
        required(body, "active")
        if not isinstance(body["active"], bool):
            raise TypeError("active must be a boolean")
        if not subject or len(subject) > 255:
            raise ValueError("invalid OIDC subject")
        with connect(app.config["DB_PATH"]) as db:
            previous = oidc_subject_status(db, subject)
            set_oidc_subject_active(db, subject, body["active"])
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="oidc_user_status.updated",
                entity_type="oidc_user",
                entity_id=subject,
                request_id=g.request_id,
                previous_status="active"
                if previous is True
                else "inactive"
                if previous is False
                else "unprovisioned",
                new_status="active" if body["active"] else "inactive",
            )
        return jsonify(subject=subject, active=body["active"]), 200

    @app.get("/api/v1/cohorts/<cohort_id>/predictions")
    @roles("advisor", "admin")
    def cohort_predictions(cohort_id):
        with connect(app.config["DB_PATH"]) as db:
            items = list_predictions(db, cohort_id)
        return jsonify(items=items, count=len(items))

    @app.get("/api/v1/cohorts/<cohort_id>/predictions/summary")
    @roles("advisor", "admin")
    def cohort_predictions_summary(cohort_id):
        try:
            page = int(request.args.get("page", "1"))
            page_size = int(request.args.get("page_size", "20"))
        except ValueError:
            return jsonify(
                error="invalid_parameter",
                detail="page/page_size must be integers",
                request_id=g.request_id,
            ), 422
        raw_risk_only = request.args.get("risk_only", "false").lower()
        if raw_risk_only not in {"true", "false", "1", "0", "yes", "no"}:
            return jsonify(
                error="invalid_parameter", detail="invalid risk_only", request_id=g.request_id
            ), 422
        risk_only = raw_risk_only in ("true", "1", "yes")
        search = request.args.get("search", None, type=str)
        status = request.args.get("status", None, type=str)
        sort_by = request.args.get("sort_by", "risk_score", type=str)
        sort_dir = request.args.get("sort_dir", "desc", type=str)
        try:
            with connect(app.config["DB_PATH"]) as db:
                result = list_predictions_summary(
                    db,
                    cohort_id=cohort_id,
                    page=page,
                    page_size=page_size,
                    risk_only=risk_only,
                    search=search,
                    status=status,
                    sort_by=sort_by,
                    sort_dir=sort_dir,
                )
            return jsonify(result)
        except ValueError as err:
            return jsonify(error="invalid_parameter", detail=str(err)), 422

    @app.get("/api/v1/risk-predictions/<prediction_id>")
    @roles("advisor", "admin")
    def prediction_detail(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            record = get_prediction(db, prediction_id)
        return (jsonify(record), 200) if record else (jsonify(error="not_found"), 404)

    @app.get("/api/v1/risk-predictions/<prediction_id>/evidence")
    @roles("advisor", "admin")
    def evidence(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            record = get_prediction(db, prediction_id)
        if not record:
            return jsonify(error="not_found"), 404

        enriched = []
        for factor in record.get("risk_factors", []):
            feature = factor.get("feature", "")
            shap = factor.get("shap_value", 0.0)
            if feature.startswith("vle_"):
                source_table = "studentVle + vle"
                window = "Ngày 0 đến ngày 27"
                agg = "Tổng hợp tương tác VLE trong 28 ngày đầu"
                unit = (
                    "lượt"
                    if "clicks" in feature or "click_" in feature
                    else ("ngày" if "days" in feature else "tài nguyên")
                )
                warning = None
            elif feature.startswith("assess_"):
                source_table = "studentAssessment + assessments"
                window = "Bài nộp ngày 0 đến ngày 27"
                agg = "Điểm và hạn nộp bài tập có date_submitted <= 27"
                unit = (
                    "điểm" if "score" in feature else ("bài" if "count" in feature else "ngày trễ")
                )
                warning = "OULAD không ghi nhận ngày công bố điểm; điểm này có thể công bố sau ngày 27 (nguy cơ temporal leakage)."
            elif feature == "date_registration":
                source_table = "studentRegistration"
                window = "Trước hoặc đầu kỳ học"
                agg = "Ngày đăng ký so với ngày khai giảng kỳ học"
                unit = "ngày"
                warning = None
            else:
                source_table = "studentInfo"
                window = "Hồ sơ nhập học ban đầu"
                agg = "Thông tin nhân khẩu học và học vấn"
                unit = (
                    "tín chỉ"
                    if feature == "studied_credits"
                    else ("lần" if feature == "num_of_prev_attempts" else "")
                )
                warning = None

            enriched.append(
                {
                    "evidence_id": factor.get("evidence_id"),
                    "feature": feature,
                    "observed_value": factor.get("observed_value"),
                    "shap_value": shap,
                    "risk_direction": "increases_risk" if shap > 0 else "decreases_risk",
                    "source_table": source_table,
                    "observation_window": window,
                    "aggregation": agg,
                    "unit": unit,
                    "temporal_leakage_warning": warning,
                    "source_refs": factor.get("source_refs", []),
                }
            )

        return jsonify(
            prediction_id=prediction_id,
            cutoff_day=record.get("cutoff_day", CUTOFF_DAY),
            items=enriched,
            count=len(enriched),
        )

    @app.post("/api/v1/risk-predictions/<prediction_id>/advisor-briefs")
    @roles("advisor", "admin")
    def make_brief(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            prediction = get_prediction(db, prediction_id)
            if not prediction:
                return jsonify(error="not_found"), 404
            existing = get_brief(db, prediction_id)
            if existing:
                return jsonify(existing), 200
            if prediction["status"] != "READY":
                raise ValueError("cannot generate brief from abstained/failed prediction")
        # Do not hold a SQLite transaction or write lock during provider latency.
        brief = generate_brief(prediction, configured_provider())
        try:
            with connect(app.config["DB_PATH"]) as db:
                existing = get_brief(db, prediction_id)
                if existing:
                    return jsonify(existing), 200
                insert_brief(
                    db, brief, g.request_id, g.actor_id, g.actor_role, prediction["model_version"]
                )
        except sqlite3.IntegrityError:
            # A concurrent request may have won the unique prediction_id race.
            with connect(app.config["DB_PATH"]) as db:
                existing = get_brief(db, prediction_id)
            if existing:
                return jsonify(existing), 200
            raise
        return jsonify(brief.to_dict()), 201

    @app.get("/api/v1/risk-predictions/<prediction_id>/advisor-briefs")
    @roles("advisor", "admin")
    def read_brief(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            brief = get_brief(db, prediction_id)
        return (jsonify(brief), 200) if brief else (jsonify(error="not_found"), 404)

    @app.post("/api/v1/advisor-briefs/<brief_id>/reviews")
    @roles("advisor", "admin")
    def review_brief(brief_id):
        body = payload()
        only_fields(body, "base_version", "decision", "reason", "edited_text")
        required(body, "base_version", "decision")
        if isinstance(body["base_version"], bool) or not isinstance(body["base_version"], int):
            raise TypeError("base_version must be an integer")
        review = AdvisorReview(
            brief_id=brief_id,
            base_version=body["base_version"],
            decision=body["decision"],
            actor_id=g.actor_id,
            reason=body.get("reason", ""),
            edited_text=body.get("edited_text"),
        )
        if not review.reason.strip():
            raise ValueError("reason required")
        with connect(app.config["DB_PATH"]) as db:
            row = db.execute(
                "SELECT * FROM advisor_briefs WHERE brief_id=?", (brief_id,)
            ).fetchone()
            if not row:
                return jsonify(error="not_found"), 404
            if row["version"] != review.base_version:
                return jsonify(error="stale_version", current_version=row["version"]), 409
            previous = db.execute(
                "SELECT decision FROM advisor_reviews WHERE brief_id=? ORDER BY created_at DESC, review_id DESC LIMIT 1",
                (brief_id,),
            ).fetchone()
            if previous and previous[0] in {"approve", "reject"}:
                return jsonify(error="review_already_final"), 409
            updated = db.execute(
                "UPDATE advisor_briefs SET version=? WHERE brief_id=? AND version=?",
                (review.base_version + 1, brief_id, review.base_version),
            )
            if updated.rowcount != 1:
                current = db.execute(
                    "SELECT version FROM advisor_briefs WHERE brief_id=?", (brief_id,)
                ).fetchone()
                return jsonify(error="stale_version", current_version=current[0]), 409
            review_id = f"review-{uuid4().hex[:20]}"
            db.execute(
                "INSERT INTO advisor_reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    review_id,
                    brief_id,
                    review.base_version,
                    review.decision,
                    review.actor_id,
                    review.reason,
                    review.edited_text,
                    utc_now(),
                ),
            )
            brief = json.loads(row["payload_json"])
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="brief.reviewed",
                entity_type="advisor_brief",
                entity_id=brief_id,
                request_id=g.request_id,
                previous_status="pending" if not previous else previous[0],
                new_status=review.decision,
                prompt_version=brief["prompt_version"],
                guidelines_version=brief.get("guidelines_version"),
            )
        return jsonify(
            review_id=review_id, decision=review.decision, version=review.base_version + 1
        ), 201

    @app.post("/api/v1/risk-predictions/<prediction_id>/case-decisions")
    @roles("advisor", "admin")
    def case_decision(prediction_id):
        body = payload()
        only_fields(body, "disposition", "reason", "action_owner", "follow_up_day")
        required(body, "disposition", "reason")
        decision = CaseDecision(
            prediction_id=prediction_id,
            disposition=body["disposition"],
            actor_id=g.actor_id,
            reason=body["reason"],
            action_owner=body.get("action_owner"),
            follow_up_day=body.get("follow_up_day"),
        )
        with connect(app.config["DB_PATH"]) as db:
            prediction = get_prediction(db, prediction_id)
            if not prediction:
                return jsonify(error="not_found"), 404
            previous = db.execute(
                "SELECT disposition FROM case_decisions WHERE prediction_id=? ORDER BY created_at DESC LIMIT 1",
                (prediction_id,),
            ).fetchone()
            decision_id = f"case-{uuid4().hex[:20]}"
            db.execute(
                "INSERT INTO case_decisions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    decision_id,
                    prediction_id,
                    decision.disposition,
                    decision.actor_id,
                    decision.reason,
                    decision.action_owner,
                    decision.follow_up_day,
                    utc_now(),
                ),
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="case.decided",
                entity_type="risk_prediction",
                entity_id=prediction_id,
                request_id=g.request_id,
                previous_status=previous[0] if previous else "unreviewed",
                new_status=decision.disposition,
                model_version=prediction["model_version"],
            )
        return jsonify(decision_id=decision_id, disposition=decision.disposition), 201

    @app.get("/api/v1/risk-predictions/<prediction_id>/case-decisions")
    @roles("advisor", "admin")
    def case_decisions(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            if not get_prediction(db, prediction_id):
                return jsonify(error="not_found"), 404
            rows = db.execute(
                "SELECT * FROM case_decisions WHERE prediction_id=? ORDER BY created_at DESC",
                (prediction_id,),
            ).fetchall()
        return jsonify(items=[dict(row) for row in rows])

    @app.post("/api/v1/case-decisions/<decision_id>/interventions")
    @roles("advisor", "admin")
    def create_intervention(decision_id):
        body = payload()
        only_fields(body, "action", "owner")
        required(body, "action", "owner")
        if not isinstance(body["action"], str) or not isinstance(body["owner"], str):
            raise TypeError("action and owner must be strings")
        action = body["action"].strip()
        owner = body["owner"].strip()
        if not action or not owner:
            raise ValueError("action and owner required")
        with connect(app.config["DB_PATH"]) as db:
            decision = db.execute(
                "SELECT * FROM case_decisions WHERE decision_id=?", (decision_id,)
            ).fetchone()
            if not decision:
                return jsonify(error="not_found"), 404
            if decision["disposition"] != "intervene":
                raise ValueError("intervention requires an intervene decision")
            intervention_id = f"int-{uuid4().hex[:20]}"
            db.execute(
                "INSERT INTO interventions VALUES (?, ?, ?, ?, ?, ?)",
                (intervention_id, decision_id, action, "planned", owner, utc_now()),
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="intervention.created",
                entity_type="intervention",
                entity_id=intervention_id,
                request_id=g.request_id,
                new_status="planned",
            )
        return jsonify(intervention_id=intervention_id, status="planned"), 201

    @app.get("/api/v1/risk-predictions/<prediction_id>/interventions")
    @roles("advisor", "admin")
    def list_interventions(prediction_id):
        with connect(app.config["DB_PATH"]) as db:
            if not get_prediction(db, prediction_id):
                return jsonify(error="not_found"), 404
            rows = db.execute(
                "SELECT i.* FROM interventions i JOIN case_decisions c ON i.decision_id=c.decision_id "
                "WHERE c.prediction_id=? ORDER BY i.created_at DESC",
                (prediction_id,),
            ).fetchall()
            items = []
            for row in rows:
                item = dict(row)
                follow_ups = db.execute(
                    "SELECT * FROM follow_ups WHERE intervention_id=? ORDER BY created_at DESC",
                    (item["intervention_id"],),
                ).fetchall()
                item["follow_ups"] = [dict(follow_up) for follow_up in follow_ups]
                items.append(item)
        return jsonify(items=items)

    @app.post("/api/v1/interventions/<intervention_id>/follow-ups")
    @roles("advisor", "admin")
    def create_follow_up(intervention_id):
        body = payload()
        only_fields(body, "note")
        required(body, "note")
        if not isinstance(body["note"], str):
            raise TypeError("note must be a string")
        note = body["note"].strip()
        if not note:
            raise ValueError("note required")
        with connect(app.config["DB_PATH"]) as db:
            if not db.execute(
                "SELECT 1 FROM interventions WHERE intervention_id=?", (intervention_id,)
            ).fetchone():
                return jsonify(error="not_found"), 404
            follow_up_id = f"follow-{uuid4().hex[:20]}"
            db.execute(
                "INSERT INTO follow_ups VALUES (?, ?, ?, ?)",
                (follow_up_id, intervention_id, note, utc_now()),
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="follow_up.created",
                entity_type="follow_up",
                entity_id=follow_up_id,
                request_id=g.request_id,
                new_status="recorded",
            )
        return jsonify(follow_up_id=follow_up_id), 201

    @app.get("/api/v1/audit-events")
    @roles("admin")
    def events():
        with connect(app.config["DB_PATH"]) as db:
            try:
                limit = int(request.args.get("limit", "100"))
                offset = int(request.args.get("offset", "0"))
            except ValueError:
                return jsonify(
                    error="invalid_parameter",
                    detail="limit/offset must be integers",
                    request_id=g.request_id,
                ), 422
            if not 1 <= limit <= 200 or offset < 0:
                return jsonify(
                    error="invalid_parameter",
                    detail="limit must be 1..200 and offset >= 0",
                    request_id=g.request_id,
                ), 422
            rows = db.execute(
                "SELECT * FROM audit_events ORDER BY timestamp DESC, event_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return jsonify(items=[dict(row) for row in rows], limit=limit, offset=offset)

    @app.get("/api/v1/metrics")
    @roles("admin")
    def metrics():
        with connect(app.config["DB_PATH"]) as db:
            predictions = dict(
                db.execute(
                    "SELECT status, COUNT(*) FROM risk_predictions GROUP BY status"
                ).fetchall()
            )
            briefs = dict(
                db.execute("SELECT status, COUNT(*) FROM advisor_briefs GROUP BY status").fetchall()
            )
            reviews = dict(
                db.execute(
                    "SELECT decision, COUNT(*) FROM advisor_reviews GROUP BY decision"
                ).fetchall()
            )
            payloads = [
                json.loads(row[0])
                for row in db.execute("SELECT payload_json FROM advisor_briefs").fetchall()
            ]
        latency = sorted(
            item["latency_ms"] for item in payloads if item.get("latency_ms") is not None
        )
        return jsonify(
            predictions=predictions,
            briefs=briefs,
            reviews=reviews,
            brief_fallback_rate=briefs.get("BRIEF_FALLBACK", 0) / len(payloads)
            if payloads
            else None,
            brief_latency_ms_p50=statistics.median(latency) if latency else None,
            brief_latency_ms_p95=latency[max(0, int(len(latency) * 0.95) - 1)] if latency else None,
        )

    def _student_prediction(
        db,
        student_id: str,
        module_code: str | None,
        presentation_code: str | None,
    ) -> dict | None:
        """Return this student's own usable prediction, or None.

        Rows are matched against the exact identity known for the thread: student id
        plus module/presentation when the thread carries them. Another student's
        prediction is never substituted or used to fill gaps.
        """
        rows = db.execute(
            "SELECT r.payload_json AS payload_json, pr.created_at AS run_created_at "
            "FROM risk_predictions r "
            "LEFT JOIN prediction_runs pr ON pr.run_id = r.run_id "
            "WHERE json_extract(r.payload_json, '$.student_key.id_student') = ? "
            "AND r.status = 'READY'",
            (student_id,),
        ).fetchall()
        matches: list[tuple[str, str, dict]] = []
        for row in rows:
            try:
                payload = json.loads(row["payload_json"])
            except (json.JSONDecodeError, TypeError):
                continue
            if not isinstance(payload, dict) or payload.get("risk_score") is None:
                continue
            key = payload.get("student_key")
            if not isinstance(key, dict):
                continue
            if str(key.get("id_student")) != str(student_id):
                continue
            if module_code and str(key.get("code_module")) != str(module_code):
                continue
            if presentation_code and str(key.get("code_presentation")) != str(presentation_code):
                continue
            matches.append(
                (row["run_created_at"] or "", str(payload.get("prediction_id") or ""), payload)
            )
        if not matches:
            return None
        matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return matches[0][2]

    def _chat_history(
        db, thread_id: str, exclude_message_id: str | None = None
    ) -> list[dict[str, str]]:
        """Newest persisted turns of this thread only, oldest first, capped at the limit.

        The caller's current message is excluded so a turn never appears twice in the
        prompt, and only messages already stored in ``assistant_messages`` are sent.
        """
        items = list_assistant_messages(db, thread_id)
        history = []
        for message in items:
            if message["message_id"] == exclude_message_id:
                continue
            # A reserved-but-unfilled reply is not a turn the model should replay.
            if message.get("validation_status") == "pending":
                continue
            content = (message.get("content") or "").strip()
            if message["sender_role"] not in ("user", "assistant") or not content:
                continue
            history.append({"role": message["sender_role"], "content": content})
        return history[-ASSISTANT_HISTORY_LIMIT:]

    def _history_prompt_block(chat_history: list[dict[str, str]]) -> str:
        """Render prior turns as prompt context without touching the prompt engine."""
        if not chat_history:
            return ""
        lines = [f"=== LỊCH SỬ HỘI THOẠI (cũ → mới, tối đa {ASSISTANT_HISTORY_LIMIT} tin nhắn) ==="]
        for message in chat_history:
            speaker = "Cố vấn" if message["role"] == "user" else "Trợ lý"
            lines.append(f"{speaker}: {message['content']}")
        lines.append("=== HẾT LỊCH SỬ ===")
        return "\n".join(lines) + "\n\n"

    def _provider_with_history(provider, chat_history: list[dict[str, str]]):
        """Hand prior turns to the provider; system prompt and guardrails stay unchanged."""
        if provider is None or not chat_history:
            return provider
        prefix = _history_prompt_block(chat_history)

        def grounded(system_prompt: str, user_prompt: str) -> str:
            return provider(system_prompt, prefix + user_prompt)

        grounded.model = getattr(provider, "model", None)
        return grounded

    def _execute_assistant_turn(context, user_prompt, provider, chat_history):
        """Run one assistant turn, preferring the prompt engine's native history input.

        The prompt engine belongs to the LLM track. While its signature stays
        ``(context, user_query, provider)`` the prior turns travel inside the provider
        prompt via ``_provider_with_history``; as soon as it accepts ``chat_history``
        the turns are handed over natively and the engine decides how to render them.
        Either way its system prompt, citation validator and guardrails stay untouched.
        """
        from . import assistant_context

        parameters = inspect.signature(assistant_context.execute_assistant_turn).parameters
        if "chat_history" in parameters:
            return assistant_context.execute_assistant_turn(
                context, user_prompt, provider, chat_history=chat_history
            )
        return assistant_context.execute_assistant_turn(
            context, user_prompt, _provider_with_history(provider, chat_history)
        )

    def _sse(event: str, payload: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    def _persist_assistant_reply(
        *,
        message_id: str,
        thread_id: str,
        content: str,
        citations: list[str],
        generation_method: str,
        provider_model: str,
        latency_ms: int,
        validation_status: str,
        actor_id: str,
        actor_role: str,
        request_id: str,
    ) -> None:
        """Phase B: fill the reserved reply and audit it in one transaction."""
        citations_json = json.dumps(citations, ensure_ascii=False)
        with connect(app.config["DB_PATH"]) as db:
            updated = db.execute(
                "UPDATE assistant_messages SET content=?, citations_json=?, generation_method=?, "
                "provider_model=?, latency_ms=?, validation_status=? "
                "WHERE message_id=? AND thread_id=?",
                (
                    content,
                    citations_json,
                    generation_method,
                    provider_model,
                    latency_ms,
                    validation_status,
                    message_id,
                    thread_id,
                ),
            )
            if updated.rowcount != 1:
                raise sqlite3.DatabaseError("assistant reply placeholder is missing")
            audit(
                db,
                actor_id=actor_id,
                actor_role=actor_role,
                action="assistant_response",
                entity_type="assistant_message",
                entity_id=message_id,
                request_id=request_id,
                model_version=provider_model,
            )

    def _clean_tag_stream(chunks):
        """Forward chunks immediately while stripping [evidence:...] tags.

        Only a trailing partial tag is held back (a few characters), so tokens are
        still sent as they arrive instead of waiting for the full response.
        """
        from . import assistant_context

        pattern = assistant_context.EVIDENCE_TAG_PATTERN
        buffer = ""
        for chunk in chunks:
            buffer += str(chunk)
            flush_to = len(buffer)
            start = buffer.rfind("[")
            if start != -1 and len(buffer) - start < 48:
                flush_to = start
            head, buffer = buffer[:flush_to], buffer[flush_to:]
            head = pattern.sub("", head)
            if head:
                yield head
        if buffer:
            cleaned = pattern.sub("", buffer)
            if cleaned:
                yield cleaned

    def _assistant_stream_context(pred_data):
        if not pred_data:
            return None
        try:
            from . import assistant_context

            return assistant_context.build_student_assistant_context(pred_data)
        except (ImportError, AttributeError, KeyError, TypeError, ValueError, OSError):
            return None

    def _assistant_stream(thread, user_content, pred_data, chat_history):
        """Real provider stream when the adapter supports it; None means no stream."""
        if not pred_data:
            return None
        try:
            from . import assistant_context

            stream_provider = _provider_with_history(
                configured_assistant_stream_provider(), chat_history or []
            )
            if stream_provider is None:
                return None
            context = assistant_context.build_student_assistant_context(pred_data)
            system_prompt = assistant_context.build_assistant_system_prompt()
            user_prompt = assistant_context.build_assistant_user_prompt(context, user_content)
            return _clean_tag_stream(stream_provider(system_prompt, user_prompt))
        except (ImportError, AttributeError, KeyError, TypeError, ValueError, OSError):
            return None

    def _stream_validation_status(context, text: str) -> str:
        if context is None:
            return "passed"
        try:
            from . import assistant_context

            valid, _problems = assistant_context.validate_assistant_response(
                text, set(context.get("valid_evidence", {}))
            )
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            return "passed"
        return "passed" if valid else "failed_validation"

    def _stream_assistant_response(
        *,
        thread,
        user_content,
        pred_data,
        chat_history,
        message_id,
        thread_id,
        actor_id,
        actor_role,
        request_id,
    ):
        """True SSE: forward each provider chunk as it arrives, persist once at the end."""
        model = getattr(configured_assistant_stream_provider(), "model", None)
        chunks = _assistant_stream(thread, user_content, pred_data, chat_history)
        context = _assistant_stream_context(pred_data)

        def event_stream():
            started = time.perf_counter()
            text_parts: list[str] = []
            citations: list[str] = []
            generation_method = "llm"
            provider_model = model or "learnguard-assistant-rules"
            validation_status = "passed"
            saved = False

            def persist(status: str) -> None:
                nonlocal saved
                saved = True
                _persist_assistant_reply(
                    message_id=message_id,
                    thread_id=thread_id,
                    content="".join(text_parts),
                    citations=citations,
                    generation_method=generation_method,
                    provider_model=provider_model,
                    latency_ms=max(1, round((time.perf_counter() - started) * 1000)),
                    validation_status=status,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    request_id=request_id,
                )

            yield _sse(
                "metadata",
                {"message_id": message_id, "model": provider_model, "status": "generating"},
            )

            stream = chunks
            try:
                if stream is None:
                    # Adapter has no real stream: one honest chunk, never a fake split.
                    (
                        content,
                        citations,
                        generation_method,
                        provider_model,
                        validation_status,
                    ) = _generate_assistant_reply(thread, user_content, pred_data, chat_history)
                    text_parts.append(content)
                    yield _sse("token", {"delta": content})
                else:
                    for delta in stream:
                        text_parts.append(delta)
                        yield _sse("token", {"delta": delta})
                    validation_status = _stream_validation_status(context, "".join(text_parts))
                    if validation_status != "passed":
                        yield _sse(
                            "error",
                            {
                                "code": "validation_failed",
                                "message": "Phản hồi bị guardrails đánh dấu để cố vấn xem xét.",
                            },
                        )
                    citations = sorted((context or {}).get("valid_evidence", {}))[:3]

                persist(validation_status)
            except GeneratorExit:
                close = getattr(stream, "close", None)
                if callable(close):
                    close()
                if text_parts and not saved:
                    try:
                        persist("interrupted")
                    except sqlite3.Error:
                        app.logger.exception(
                            "failed to persist interrupted reply request_id=%s", request_id
                        )
                raise
            except Exception:
                app.logger.exception("assistant stream failed request_id=%s", request_id)
                if not text_parts:
                    text_parts.append(
                        "Hệ thống chưa tạo được phân tích cho lượt hỏi này. "
                        "Cố vấn vui lòng thử lại, hoặc xem trực tiếp hồ sơ sinh viên "
                        "ở màn hình rủi ro."
                    )
                generation_method = "rule_template"
                provider_model = "learnguard-assistant-rules"
                validation_status = "generation_failed"
                try:
                    persist("generation_failed")
                except sqlite3.Error:
                    app.logger.exception("failed to persist failed reply request_id=%s", request_id)
                yield _sse(
                    "error",
                    {
                        "code": "generation_failed",
                        "message": "Không tạo được phản hồi hoàn chỉnh; vui lòng thử lại.",
                    },
                )
                yield _sse(
                    "done",
                    {
                        "message_id": message_id,
                        "latency_ms": max(1, round((time.perf_counter() - started) * 1000)),
                        "generation_method": generation_method,
                        "status": "failed",
                    },
                )
                return

            yield _sse("citations", {"citations": citations})
            yield _sse(
                "done",
                {
                    "message_id": message_id,
                    "latency_ms": max(1, round((time.perf_counter() - started) * 1000)),
                    "generation_method": generation_method,
                    "status": "completed",
                    "validation_status": validation_status,
                },
            )

        return Response(
            stream_with_context(event_stream()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    def _thread_student_id(thread: dict) -> str | None:
        student_id = thread.get("student_id")
        if not student_id and thread.get("thread_id", "").startswith("thread-"):
            candidate = thread["thread_id"].replace("thread-", "")
            if candidate.isdigit():
                student_id = candidate
        return student_id

    def _thread_prediction(db, thread: dict) -> dict | None:
        """Resolve this thread's own prediction once, before any LLM call."""
        student_id = _thread_student_id(thread)
        if not student_id:
            return None
        return _student_prediction(
            db,
            student_id,
            thread.get("module_code"),
            thread.get("presentation_code"),
        )

    def _generate_assistant_reply(
        thread: dict,
        user_prompt: str,
        pred_data: dict | None,
        chat_history: list[dict[str, str]] | None = None,
    ) -> tuple[str, list[str], str, str, str]:
        """Build a reply grounded in this thread's own prediction and prior turns.

        Database-free on purpose: every read happens before the call, so no
        transaction or row lock is held while a provider is slow or unreachable.
        """
        student_id = _thread_student_id(thread)

        # Prefer multi-provider LLM path when prediction context is available.
        if pred_data:
            try:
                from . import assistant_context

                ctx = assistant_context.build_student_assistant_context(pred_data)
                provider = configured_assistant_provider()
                result = _execute_assistant_turn(ctx, user_prompt, provider, chat_history or [])
                model_name = getattr(provider, "model", None) if provider else None
                return (
                    result["content"],
                    result.get("citations", []),
                    result.get("generation_method", "rule_template"),
                    model_name or "learnguard-assistant-rules",
                    result.get("validation_status", "passed"),
                )
            except (ImportError, AttributeError, KeyError, TypeError, ValueError, OSError):
                pass

        # No prediction context: still try LLM with a minimal system prompt if configured.
        provider = _provider_with_history(configured_assistant_provider(), chat_history or [])
        if provider is not None and not pred_data and not student_id:
            try:
                system = (
                    "Bạn là LearnGuard AI Copilot hỗ trợ cố vấn học tập. "
                    "Không bịa số liệu. Nếu thiếu hồ sơ sinh viên, yêu cầu chọn sinh viên cụ thể."
                )
                content = provider(system, user_prompt)
                model_name = getattr(provider, "model", None) or "llm"
                return content, [], "llm", model_name, "passed"
            except (OSError, TimeoutError, ValueError, KeyError, TypeError) as exc:
                app.logger.warning(
                    "assistant fallback triggered without prediction context: %s", exc
                )

        if pred_data:
            try:
                from . import assistant_context

                ctx = assistant_context.build_student_assistant_context(pred_data)
                res = assistant_context.generate_assistant_fallback(ctx, user_prompt)
                return (
                    res["content"],
                    res.get("citations", []),
                    res.get("generation_method", "rule_template"),
                    "learnguard-assistant-rules",
                    res.get("validation_status", "passed_fallback"),
                )
            except (ImportError, AttributeError, KeyError, TypeError, ValueError):
                pass

        if student_id:
            # No usable prediction for this exact identity: explain the gap, never guess.
            content = (
                f"Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.\n\n"
                "Cố vấn nên liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế."
            )
            return content, [], "rule_template", "learnguard-assistant-rules", "no_prediction"

        content = (
            f'LearnGuard AI Copilot ghi nhận câu hỏi: "{user_prompt}".\n\n'
            "Để nhận phân tích tình hình học tập và bằng chứng chi tiết, "
            "vui lòng chọn một sinh viên cụ thể từ danh sách theo dõi."
        )
        return content, [], "rule_template", "learnguard-assistant-rules", "passed_fallback"

    @app.post("/api/v1/assistant/threads")
    @roles("advisor", "admin")
    def create_thread():
        body = payload()
        student_id = body.get("student_id")
        module_code = body.get("module_code")
        presentation_code = body.get("presentation_code")
        title = body.get("title")

        if not title:
            if student_id:
                title = f"Tra cứu rủi ro SV {student_id}"
                if module_code and presentation_code:
                    title += f" · {module_code} {presentation_code}"
            else:
                title = "Phiên hỏi đáp cố vấn"

        thread_id = f"th-{uuid4().hex[:12]}"
        with connect(app.config["DB_PATH"]) as db:
            thread = create_assistant_thread(
                db,
                thread_id=thread_id,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                student_id=student_id,
                module_code=module_code,
                presentation_code=presentation_code,
                title=title,
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="assistant_thread.created",
                entity_type="assistant_thread",
                entity_id=thread_id,
                request_id=g.request_id,
                new_status="ACTIVE",
            )
        return jsonify(
            thread_id=thread["thread_id"],
            title=thread["title"],
            student_id=thread["student_id"],
            created_at=thread["created_at"],
        ), 201

    @app.get("/api/v1/assistant/threads")
    @roles("advisor", "admin")
    def get_threads():
        actor_id_filter = None
        if g.actor_role != "admin":
            actor_id_filter = g.actor_id
        else:
            actor_id_filter = request.args.get("actor_id")

        with connect(app.config["DB_PATH"]) as db:
            items = list_assistant_threads(db, actor_id=actor_id_filter)
        return jsonify(items=items, count=len(items))

    @app.get("/api/v1/assistant/threads/<thread_id>/messages")
    @roles("advisor", "admin")
    def get_thread_messages(thread_id):
        with connect(app.config["DB_PATH"]) as db:
            thread = get_assistant_thread(db, thread_id)
            if not thread:
                return jsonify(error="not_found", request_id=g.request_id), 404
            denied = thread_access_denied(thread)
            if denied:
                return denied
            items = list_assistant_messages(db, thread_id)
        return jsonify(thread_id=thread_id, items=items, count=len(items))

    @app.post("/api/v1/assistant/threads/<thread_id>/messages")
    @roles("advisor", "admin")
    def send_thread_message(thread_id):
        body = payload()
        required(body, "content")
        user_content = str(body["content"]).strip()
        if not user_content:
            raise ValueError("content required")

        with connect(app.config["DB_PATH"]) as db:
            thread = get_assistant_thread(db, thread_id)
            ctx = body.get("context") if isinstance(body.get("context"), dict) else {}
            if thread:
                # Authorize before writing a message, auditing or invoking the LLM.
                denied = thread_access_denied(thread)
                if denied:
                    return denied
            if not thread:
                create_assistant_thread(
                    db,
                    thread_id=thread_id,
                    student_id=ctx.get("student_id"),
                    module_code=ctx.get("module_code"),
                    presentation_code=ctx.get("presentation_code"),
                    title=f"Hội thoại {thread_id}",
                    actor_id=g.actor_id,
                )
                thread = get_assistant_thread(db, thread_id)
            elif not thread.get("student_id") and ctx.get("student_id"):
                # Persist the identity so later turns match the same module/presentation.
                thread["student_id"] = ctx.get("student_id")
                thread["module_code"] = ctx.get("module_code")
                thread["presentation_code"] = ctx.get("presentation_code")
                db.execute(
                    "UPDATE assistant_threads SET student_id=?, module_code=?, presentation_code=? "
                    "WHERE thread_id=?",
                    (
                        thread["student_id"],
                        thread["module_code"],
                        thread["presentation_code"],
                        thread_id,
                    ),
                )
            if not thread:
                return jsonify(error="not_found", request_id=g.request_id), 404

            user_msg_id = f"msg-{uuid4().hex[:12]}"
            insert_assistant_message(
                db,
                message_id=user_msg_id,
                thread_id=thread_id,
                sender_role="user",
                content=user_content,
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="assistant_query",
                entity_type="assistant_message",
                entity_id=user_msg_id,
                request_id=g.request_id,
            )

            # Persist first, then replay only what is stored (current turn excluded).
            chat_history = _chat_history(db, thread_id, exclude_message_id=user_msg_id)
            pred_data = _thread_prediction(db, thread)

            # Reserve the reply inside phase A so a turn is never half-written.
            assistant_msg_id = f"msg-{uuid4().hex[:12]}"
            pending = insert_assistant_message(
                db,
                message_id=assistant_msg_id,
                thread_id=thread_id,
                sender_role="assistant",
                content="",
                validation_status="pending",
            )
            actor_id = g.actor_id
            actor_role = g.actor_role
            req_id = g.request_id
        # Phase A committed and its connection closed: no lock and no transaction
        # stay open while the provider is slow, unreachable or being streamed.
        is_stream = (
            body.get("stream") is True
            or request.args.get("stream", "").lower() in ("true", "1")
            or "text/event-stream" in request.headers.get("Accept", "")
        )
        if is_stream:
            return _stream_assistant_response(
                thread=thread,
                user_content=user_content,
                pred_data=pred_data,
                chat_history=chat_history,
                message_id=assistant_msg_id,
                thread_id=thread_id,
                actor_id=actor_id,
                actor_role=actor_role,
                request_id=req_id,
            )

        started = time.perf_counter()
        try:
            (
                content,
                citations,
                gen_method,
                provider_model,
                val_status,
            ) = _generate_assistant_reply(thread, user_content, pred_data, chat_history)
        except Exception:  # the reserved turn always gets a safe reply
            app.logger.exception("assistant generation failed request_id=%s", req_id)
            content = (
                "Hệ thống chưa tạo được phân tích cho lượt hỏi này. "
                "Cố vấn vui lòng thử lại, hoặc xem trực tiếp hồ sơ sinh viên ở màn hình rủi ro."
            )
            citations, gen_method = [], "rule_template"
            provider_model, val_status = "learnguard-assistant-rules", "generation_failed"
        latency_ms = max(1, round((time.perf_counter() - started) * 1000))
        citations_json = json.dumps(citations, ensure_ascii=False)

        # Phase B: fill the reserved row and audit it atomically. If either write
        # fails the phase rolls back as a whole; phase A stays committed by design.
        _persist_assistant_reply(
            message_id=assistant_msg_id,
            thread_id=thread_id,
            content=content,
            citations=citations,
            generation_method=gen_method,
            provider_model=provider_model,
            latency_ms=latency_ms,
            validation_status=val_status,
            actor_id=actor_id,
            actor_role=actor_role,
            request_id=req_id,
        )

        message = dict(pending) | {
            "content": content,
            "citations": citations,
            "citations_json": citations_json,
            "generation_method": gen_method,
            "provider_model": provider_model,
            "latency_ms": latency_ms,
            "validation_status": val_status,
        }

        return jsonify(message), 200

    @app.post("/api/v1/assistant/messages/<message_id>/feedback")
    @roles("advisor", "admin")
    def create_message_feedback(message_id):
        body = payload()
        required(body, "rating")
        rating = str(body["rating"]).strip()
        if rating not in {"THUMBS_UP", "THUMBS_DOWN"}:
            raise ValueError("rating must be THUMBS_UP or THUMBS_DOWN")

        category = body.get("category")
        comment = body.get("comment")
        feedback_id = f"fb-{uuid4().hex[:12]}"

        with connect(app.config["DB_PATH"]) as db:
            msg = db.execute(
                "SELECT t.actor_id AS actor_id FROM assistant_messages m "
                "JOIN assistant_threads t ON t.thread_id = m.thread_id "
                "WHERE m.message_id = ?",
                (message_id,),
            ).fetchone()
            if not msg:
                return jsonify(error="not_found", request_id=g.request_id), 404
            denied = thread_access_denied({"actor_id": msg["actor_id"]})
            if denied:
                return denied

            insert_assistant_feedback(
                db,
                feedback_id=feedback_id,
                message_id=message_id,
                actor_id=g.actor_id,
                rating=rating,
                category=category,
                comment=comment,
            )
            audit(
                db,
                actor_id=g.actor_id,
                actor_role=g.actor_role,
                action="assistant_feedback",
                entity_type="assistant_feedback",
                entity_id=feedback_id,
                request_id=g.request_id,
                new_status=rating,
            )
        return jsonify(status="recorded", feedback_id=feedback_id), 200

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(
        host=os.getenv("LEARNGUARD_HOST", "127.0.0.1"),
        port=int(os.getenv("LEARNGUARD_PORT", "5000")),
    )


if __name__ == "__main__":
    app = create_app()
    app.run(
        host=os.getenv("LEARNGUARD_HOST", "127.0.0.1"),
        port=int(os.getenv("LEARNGUARD_PORT", "5000")),
    )
