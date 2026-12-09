"""Flask web application & REST API for Rak-it! Pacil (Member 4)."""

from __future__ import annotations

import io
import os
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

from auth import (
    authenticate_demo,
    build_cas_login_url,
    is_real_sso_enabled,
    sync_user_roles,
    validate_cas_ticket,
)
from models import (
    Notification,
    compute_stats,
    get_all_cubby_ids,
    is_asdos,
    suggest_emptiest_cubby,
)
from notifications import NotificationService
from scele import (
    DEFAULT_SCELE_BASE_URL,
    SceleError,
    get_course_students,
    get_site_info,
    get_user_courses,
    mint_token,
    normalize_base_url,
    slugify_class_id,
)
from storage import RackStore

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "rak-it-pacil-ddp1-kelompok13-dev")

store = RackStore()
notifier = NotificationService(store)


def _resolve_session_user(user: dict | None) -> dict | None:
    """Keep active session user's integrated roles (mahasiswa + asdos) synced by Name & NPM."""
    if not user:
        return None
    synced = sync_user_roles(
        user,
        all_class_ids=store.class_rosters.keys(),
        student_identities=store.get_student_identities(),
    )
    if synced and session.get("user") is not None and synced != session.get("user"):
        session["user"] = synced
        session.modified = True
    return synced


def build_state_payload(user: dict | None) -> dict:
    """Assemble full frontend state JSON for the active session user."""
    user = _resolve_session_user(user)
    if user and is_asdos(user):
        assigned = list(user.get("assignedClasses") or [])
        for cid, roster in store.class_rosters.items():
            if roster.get("source") in {"scele", "csv"} and cid not in assigned:
                assigned.append(cid)
        class_rosters = store.get_class_rosters(assigned)
    else:
        class_rosters = {}

    return {
        "user": user,
        "envelopes": store.envelopes,
        "quizzes": store.quizzes,
        "myQuizzes": store.get_personal_quizzes_for_user(user),
        "notifications": store.get_personal_notifications_for_user(user),
        "sentNotifications": store.get_sent_notifications_for_user(user),
        "locationReports": store.get_location_reports_for_user(user),
        "classRosters": class_rosters,
        "suggestedCubby": suggest_emptiest_cubby(store.envelopes, store.quizzes),
        "stats": compute_stats(store.envelopes, store.quizzes),
        "realSsoEnabled": is_real_sso_enabled(),
        "sceleConnected": bool(session.get("scele_token")),
        "sceleUser": session.get("scele_user"),
        "sceleBaseUrl": session.get("scele_base_url", DEFAULT_SCELE_BASE_URL),
    }


def _assign_class_to_session_ta(user: dict, class_id: str) -> None:
    assigned = list(user.get("assignedClasses") or [])
    if class_id not in assigned:
        assigned.append(class_id)
        user["assignedClasses"] = assigned
        session["user"] = user
        session.modified = True


def _require_user() -> tuple[dict | None, tuple | None]:
    user = _resolve_session_user(session.get("user"))
    if not user:
        return None, (jsonify({"error": "Silakan login SSO UI terlebih dahulu."}), 401)
    return user, None


def _require_asdos() -> tuple[dict | None, tuple | None]:
    user, err = _require_user()
    if err:
        return None, err
    if not is_asdos(user):
        return None, (jsonify({"error": "Hanya akun SSO Asdos yang dapat menaruh berkas ke rak."}), 403)
    return user, None


def _has_server_qr() -> bool:
    """Return True when the optional qrcode[pil] package is available on the server."""
    try:
        import qrcode  # noqa: F401
        from PIL import Image  # noqa: F401
        return True
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    """Render the main Rak-it! Pacil application shell."""
    return render_template(
        "index.html",
        initial_cubby=None,
        initial_envelope=None,
        real_sso_enabled=is_real_sso_enabled(),
    )


@app.get("/slot/<cubby_id>")
def slot_page(cubby_id: str):
    """Deep link used by compartment QR stickers and shared links (e.g. /slot/C2)."""
    normalized = cubby_id.strip().upper()
    if normalized not in get_all_cubby_ids():
        return redirect(url_for("index"))

    envelope_id = request.args.get("envelope", "").strip() or None
    return render_template(
        "index.html",
        initial_cubby=normalized,
        initial_envelope=envelope_id,
        real_sso_enabled=is_real_sso_enabled(),
    )


@app.get("/qr")
def qr_print_page():
    """Printable QR sticker & shareable direct link sheet for cubbies A1-E3."""
    requested_cubby = request.args.get("cubby", "").strip().upper()
    all_ids = get_all_cubby_ids()
    target_ids = [requested_cubby] if requested_cubby in all_ids else all_ids
    cubbies = [
        {
            "cubby": cid,
            "url": url_for("slot_page", cubby_id=cid, _external=True),
        }
        for cid in target_ids
    ]
    return render_template(
        "qr_print.html",
        cubbies=cubbies,
        has_server_qr=_has_server_qr(),
        filtered_cubby=requested_cubby if requested_cubby in all_ids else None,
    )


@app.get("/api/qr/<cubby_id>.png")
def api_qr_png(cubby_id: str):
    """Generate a PNG QR code pointing directly to /slot/<cubby_id>."""
    normalized = cubby_id.strip().upper()
    if normalized not in get_all_cubby_ids():
        return jsonify({"error": f"Loker '{normalized}' tidak valid."}), 404

    try:
        import qrcode
    except ImportError:
        return jsonify({"error": "Paket qrcode[pil] belum terpasang di server."}), 501

    envelope_id = request.args.get("envelope", "").strip()
    target_url = (
        url_for("slot_page", cubby_id=normalized, envelope=envelope_id, _external=True)
        if envelope_id
        else url_for("slot_page", cubby_id=normalized, _external=True)
    )
    img = qrcode.make(target_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), mimetype="image/png")


# ---------------------------------------------------------------------------
# UI SSO (CAS 2.0) Routes
# ---------------------------------------------------------------------------
@app.get("/auth/sso/login")
def sso_login():
    """Redirect browser to sso.ui.ac.id/cas2/login for real UI SSO authentication."""
    callback_url = url_for("sso_callback", _external=True)
    return redirect(build_cas_login_url(callback_url))


@app.get("/auth/sso/callback")
def sso_callback():
    """Validate CAS ticket returned by sso.ui.ac.id and start Flask session."""
    ticket = request.args.get("ticket", "").strip()
    callback_url = url_for("sso_callback", _external=True)
    user = validate_cas_ticket(
        ticket,
        callback_url,
        all_class_ids=store.class_rosters.keys(),
        student_identities=store.get_student_identities(),
    )
    if user:
        session["user"] = user
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# JSON REST API Routes
# ---------------------------------------------------------------------------
@app.get("/api/state")
def api_state():
    """Return current rack inventory, user session, rosters, and notifications."""
    return jsonify(build_state_payload(session.get("user")))


@app.post("/api/auth/login")
def api_auth_login():
    """Authenticate via local demo SSO account."""
    data = request.get_json(silent=True) or {}
    raw_username = str(data.get("username", "")).strip()
    name_override = str(data.get("name", "")).strip()
    npm_override = str(data.get("npm", "")).strip()
    user = authenticate_demo(
        raw_username,
        all_class_ids=store.class_rosters.keys(),
        student_identities=store.get_student_identities(),
        name_override=name_override,
        npm_override=npm_override,
    )
    if not user:
        return jsonify({"error": "Username SSO UI wajib diisi."}), 400

    session["user"] = user
    return jsonify(build_state_payload(user))


@app.post("/api/auth/logout")
def api_auth_logout():
    """Clear current user and SCELE session."""
    session.pop("user", None)
    session.pop("scele_token", None)
    session.pop("scele_user", None)
    session.pop("scele_base_url", None)
    return jsonify(build_state_payload(None))


@app.post("/api/envelopes")
def api_create_envelope():
    """Place a new envelope batch for checked students and dispatch notifications."""
    user, err = _require_asdos()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    class_id = str(data.get("classId", "")).strip()
    quiz_name = str(data.get("quizName", "")).strip()
    cubby = str(data.get("cubby", "")).strip().upper()
    folder_type = str(data.get("folderType", "Amplop Cokelat")).strip() or "Amplop Cokelat"
    selected_npms = data.get("selectedNpms") or []
    notify_enabled = bool(data.get("notifyEnabled", True))
    channels = data.get("channels") or ["Inbox Web"]

    if cubby not in get_all_cubby_ids():
        return jsonify({"error": f"Loker '{cubby}' tidak valid (pilih A1-E3)."}), 400
    if not quiz_name:
        return jsonify({"error": "Nama kuis / penilaian wajib diisi."}), 400

    try:
        envelope, created_quizzes, skipped_count, roster = store.create_envelope_batch(
            ta_user=user,
            class_id=class_id,
            quiz_name=quiz_name,
            cubby=cubby,
            folder_type=folder_type,
            selected_npms=selected_npms,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if notify_enabled:
        notif_items = [
            Notification(
                id=f"notif-{quiz['id'][2:]}",
                recipient_npm=quiz["npm"],
                recipient_name=quiz["studentName"],
                sender_name=user["name"],
                cubby=cubby,
                envelope_id=envelope["id"],
                quiz_id=quiz["id"],
                course=roster["course"],
                class_name=roster["className"],
                quiz_title=quiz_name,
                channels=list(channels) if channels else ["Inbox Web"],
                date_added=envelope["dateAdded"],
                read=False,
            ).to_dict()
            for quiz in created_quizzes
        ]
        notifier.dispatch(notif_items, channels)

    return jsonify(
        {
            "envelope": envelope,
            "addedCount": len(created_quizzes),
            "skippedCount": skipped_count,
            "state": build_state_payload(user),
        }
    ), 201


@app.post("/api/loose")
def api_create_loose():
    """Place a single loose quiz sheet and optionally notify the student."""
    user, err = _require_asdos()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    class_id = str(data.get("classId", "")).strip()
    selected_npm = str(data.get("selectedNpm", "")).strip()
    manual_name = str(data.get("manualName", "")).strip()
    manual_npm = str(data.get("manualNpm", "")).strip()
    quiz_title = str(data.get("quizTitle", "")).strip()
    cubby = str(data.get("cubby", "")).strip().upper()
    notify_enabled = bool(data.get("notifyEnabled", True))
    channels = data.get("channels") or ["Inbox Web", "Email @ui.ac.id"]

    if cubby not in get_all_cubby_ids():
        return jsonify({"error": f"Loker '{cubby}' tidak valid (pilih A1-E3)."}), 400
    if not quiz_title:
        return jsonify({"error": "Judul kuis wajib diisi."}), 400

    try:
        quiz, roster = store.create_loose_quiz(
            ta_user=user,
            class_id=class_id,
            selected_npm=selected_npm,
            manual_name=manual_name,
            manual_npm=manual_npm,
            quiz_title=quiz_title,
            cubby=cubby,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if notify_enabled:
        notif = Notification(
            id=f"notif-{quiz['id'][2:]}",
            recipient_npm=quiz["npm"],
            recipient_name=quiz["studentName"],
            sender_name=user["name"],
            cubby=cubby,
            envelope_id=None,
            quiz_id=quiz["id"],
            course=quiz["course"],
            class_name=roster["className"] if roster else "",
            quiz_title=quiz_title,
            channels=list(channels),
            date_added=quiz["dateAdded"],
            read=False,
        ).to_dict()
        notifier.dispatch([notif], channels)

    return jsonify({"quiz": quiz, "state": build_state_payload(user)}), 201


@app.post("/api/quizzes/<quiz_id>/pickup")
def api_pickup_quiz(quiz_id: str):
    """Record a student picking up a graded quiz sheet."""
    user, err = _require_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    verifier = str(data.get("verifier", "")).strip() or f"{user['npm']} ({user['name']})"

    updated = store.mark_quiz_picked_up(quiz_id, verifier)
    if not updated:
        return jsonify({"error": "Data kuis tidak ditemukan."}), 404

    return jsonify({"quiz": updated, "state": build_state_payload(user)})


@app.post("/api/notifications/<notif_id>/read")
def api_mark_notification_read(notif_id: str):
    """Mark one notification as read."""
    user, err = _require_user()
    if err:
        return err

    if not store.mark_notification_read(notif_id):
        return jsonify({"error": "Notifikasi tidak ditemukan."}), 404

    return jsonify({"state": build_state_payload(user)})


@app.post("/api/notifications/read-all")
def api_mark_all_notifications_read():
    """Mark all notifications addressed to the logged-in student as read."""
    user, err = _require_user()
    if err:
        return err

    store.mark_all_read_for_npm(user.get("npm", ""))
    return jsonify({"state": build_state_payload(user)})


@app.post("/api/reset")
def api_reset():
    """Reset the JSON store back to initial demo seed data."""
    store.reset()
    return jsonify({"state": build_state_payload(session.get("user"))})


# ---------------------------------------------------------------------------
# SCELE (Moodle Web Services) & CSV Roster Sync Routes (TA Only)
# ---------------------------------------------------------------------------
@app.post("/api/scele/connect")
def api_scele_connect():
    """Connect TA session to SCELE via username/password or an existing wstoken."""
    user, err = _require_asdos()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    raw_token = str(data.get("token", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    base_url = str(data.get("baseUrl", "")).strip() or DEFAULT_SCELE_BASE_URL

    try:
        normalized_url = normalize_base_url(base_url)
        token = raw_token or mint_token(username, password, base_url=normalized_url)
        scele_user = get_site_info(token, base_url=normalized_url)
        courses = get_user_courses(token, scele_user["userid"], base_url=normalized_url)
    except SceleError as exc:
        return jsonify({"error": str(exc)}), 400

    # Keep only the session token, never persist the user's password
    session["scele_token"] = token
    session["scele_user"] = scele_user
    session["scele_base_url"] = normalized_url

    return jsonify(
        {
            "sceleUser": scele_user,
            "courses": courses,
            "state": build_state_payload(user),
        }
    )


@app.get("/api/scele/courses")
def api_scele_courses():
    """Fetch courses for the currently connected SCELE session."""
    _, err = _require_asdos()
    if err:
        return err

    token = session.get("scele_token")
    scele_user = session.get("scele_user") or {}
    base_url = session.get("scele_base_url", DEFAULT_SCELE_BASE_URL)
    if not token or not scele_user.get("userid"):
        return jsonify({"error": "Belum terhubung ke SCELE. Silakan login SCELE terlebih dahulu."}), 400

    try:
        courses = get_user_courses(token, int(scele_user["userid"]), base_url=base_url)
    except SceleError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"sceleUser": scele_user, "courses": courses})


@app.get("/api/scele/courses/<int:course_id>/students")
def api_scele_course_students(course_id: int):
    """Preview enrolled students and Moodle groups for a SCELE course."""
    _, err = _require_asdos()
    if err:
        return err

    token = session.get("scele_token")
    base_url = session.get("scele_base_url", DEFAULT_SCELE_BASE_URL)
    if not token:
        return jsonify({"error": "Belum terhubung ke SCELE. Silakan login SCELE terlebih dahulu."}), 400

    only_students = request.args.get("only_students", "1") != "0"
    try:
        students, groups = get_course_students(
            token,
            course_id,
            base_url=base_url,
            only_students=only_students,
        )
    except SceleError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"courseId": course_id, "students": students, "groups": groups})


@app.post("/api/scele/import")
def api_scele_import():
    """Import a SCELE course (or selected Moodle group) into RackStore class rosters."""
    user, err = _require_asdos()
    if err:
        return err

    token = session.get("scele_token")
    base_url = session.get("scele_base_url", DEFAULT_SCELE_BASE_URL)
    if not token:
        return jsonify({"error": "Belum terhubung ke SCELE. Silakan login SCELE terlebih dahulu."}), 400

    data = request.get_json(silent=True) or {}
    try:
        course_id = int(data.get("courseId"))
    except (TypeError, ValueError):
        return jsonify({"error": "courseId SCELE tidak valid."}), 400

    course_name = str(data.get("courseName", "")).strip()
    class_name = str(data.get("className", "")).strip() or "SCELE"
    group_name = str(data.get("groupName", "")).strip()
    only_students = bool(data.get("onlyStudents", True))
    selected_npms = data.get("selectedNpms")

    if not course_name:
        return jsonify({"error": "Nama mata kuliah wajib diisi."}), 400

    try:
        students, _ = get_course_students(
            token,
            course_id,
            base_url=base_url,
            only_students=only_students,
        )
    except SceleError as exc:
        return jsonify({"error": str(exc)}), 400

    if group_name == "__has_group__":
        students = [s for s in students if s.get("groups")]
    elif group_name == "__no_group__":
        students = [s for s in students if not s.get("groups")]
    elif group_name:
        students = [s for s in students if group_name in (s.get("groups") or [])]

    if isinstance(selected_npms, list) and selected_npms:
        npm_set = {str(n).strip() for n in selected_npms}
        students = [s for s in students if s.get("npm") in npm_set]

    suffix = f"{course_id}-{group_name}" if group_name else str(course_id)
    class_id = slugify_class_id("scele", suffix)

    try:
        roster = store.upsert_class_roster(
            class_id=class_id,
            course=course_name,
            class_name=class_name,
            students=students,
            source="scele",
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    _assign_class_to_session_ta(user, class_id)
    return jsonify(
        {
            "roster": roster,
            "importedCount": len(roster["students"]),
            "state": build_state_payload(user),
        }
    ), 201


@app.post("/api/scele/import-csv")
def api_scele_import_csv():
    """Import a roster from an exported SCELE/EMAS CSV file or pasted CSV text."""
    user, err = _require_asdos()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    csv_text = str(data.get("csvText", "")).strip()
    course_name = str(data.get("courseName", "")).strip()
    class_name = str(data.get("className", "")).strip() or "Umum"

    if not course_name:
        return jsonify({"error": "Nama mata kuliah wajib diisi."}), 400
    if not csv_text:
        return jsonify({"error": "Isi CSV roster tidak boleh kosong."}), 400

    class_id = slugify_class_id("csv", f"{course_name}-{class_name}")
    try:
        roster = store.import_roster_from_csv(csv_text, class_id, course_name, class_name)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    _assign_class_to_session_ta(user, class_id)
    return jsonify(
        {
            "roster": roster,
            "importedCount": len(roster["students"]),
            "state": build_state_payload(user),
        }
    ), 201


@app.post("/api/scele/disconnect")
def api_scele_disconnect():
    """Clear the active SCELE token from the TA's Flask session."""
    user, err = _require_asdos()
    if err:
        return err

    session.pop("scele_token", None)
    session.pop("scele_user", None)
    session.pop("scele_base_url", None)
    return jsonify({"state": build_state_payload(user)})

# ---------------------------------------------------------------------------
# Misplaced File Location Reports (Submit: All Users | Review/Update: Asdos Only)
# ---------------------------------------------------------------------------
@app.post("/api/reports")
def api_create_location_report():
    """Allow any authenticated user to report a misplaced envelope/quiz for TA review."""
    user, err = _require_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    item_name = str(data.get("itemName", "")).strip()
    found_cubby = str(data.get("foundCubby", "")).strip().upper()
    suggested_cubby = str(data.get("suggestedCubby", "")).strip().upper()
    note = str(data.get("note", "")).strip()
    target_type = str(data.get("targetType", "manual")).strip()
    target_id = str(data.get("targetId", "")).strip() or None

    try:
        report = store.create_location_report(
            user=user,
            item_name=item_name,
            found_cubby=found_cubby,
            suggested_cubby=suggested_cubby,
            note=note,
            target_type=target_type,
            target_id=target_id,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"report": report, "state": build_state_payload(user)}), 201


@app.post("/api/reports/<report_id>/review")
def api_review_location_report(report_id: str):
    """Allow only SSO Asdos to approve (and update official location) or reject a report."""
    user, err = _require_asdos()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "")).strip().lower()
    approved_cubby = str(data.get("approvedCubby", "")).strip().upper() or None

    try:
        updated = store.review_location_report(
            report_id=report_id,
            ta_user=user,
            action=action,
            approved_cubby=approved_cubby,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not updated:
        return jsonify({"error": "Laporan lokasi tidak ditemukan."}), 404

    return jsonify({"report": updated, "state": build_state_payload(user)})

if __name__ == "__main__":
    app.run(debug=True, port=5000)
