"""Demo authentication and UI SSO (CAS 2.0) integration for Rak-it! Pacil (Member 3)."""

from __future__ import annotations

import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Iterable

from models import User, normalize_name, normalize_npm

SSO_CAS_BASE_URL = os.environ.get("SSO_CAS_BASE_URL", "https://sso.ui.ac.id/cas2/")
CAS_NAMESPACE = {"cas": "http://www.yale.edu/tp/cas"}

SSO_DIRECTORY: dict[str, dict] = {
    "jonathan.tan": {
        "name": "Jonathan Christopher Tan",
        "npm": "2306214509",
        "username": "jonathan.tan",
        "role": "asdos",
        "roles": ["mahasiswa", "asdos"],
        "title": "Mahasiswa & Asdos DDP 1, DDP 2 & SDA",
        "assignedClasses": ["ddp1-g", "ddp2-c", "sda-reg"],
    },
    "nadia.khairunnisa": {
        "name": "Nadia Khairunnisa",
        "npm": "2306215567",
        "username": "nadia.khairunnisa",
        "role": "asdos",
        "roles": ["mahasiswa", "asdos"],
        "title": "Mahasiswa & Asdos Basdat, OS & Jarkom",
        "assignedClasses": ["basdat-a", "os-a", "jarkom-a"],
    },
    "alya.zahra24": {
        "name": "Alya Zahra Ramadhani",
        "npm": "2406351891",
        "username": "alya.zahra24",
        "role": "mahasiswa",
        "roles": ["mahasiswa"],
        "title": "Mahasiswa Ilmu Komputer 2024",
        "assignedClasses": [],
    },
    "muhammad.rafli24": {
        "name": "Muhammad Rafli Alfarizi",
        "npm": "2406351204",
        "username": "muhammad.rafli24",
        "role": "mahasiswa",
        "roles": ["mahasiswa"],
        "title": "Mahasiswa Sistem Informasi 2024",
        "assignedClasses": [],
    },
}

# TA authorization registry recognized by (normalized Name, normalized NPM)
TA_IDENTITY_REGISTRY: dict[tuple[str, str], dict] = {
    (normalize_name("Jonathan Christopher Tan"), normalize_npm("2306214509")): {
        "assignedClasses": ["ddp1-g", "ddp2-c", "sda-reg"],
        "taTitle": "Asdos DDP 1, DDP 2 & SDA",
    },
    (normalize_name("Nadia Khairunnisa"), normalize_npm("2306215567")): {
        "assignedClasses": ["basdat-a", "os-a", "jarkom-a"],
        "taTitle": "Asdos Basdat, OS & Jarkom",
    },
}

# TA authorization lists (checked for both demo and real SSO UI logins)
TA_USERNAME_WHITELIST: set[str] = {"jonathan.tan", "nadia.khairunnisa"}
TA_NPM_WHITELIST: set[str] = {"2306214509", "2306215567"}

DEFAULT_ALL_CLASSES = ["ddp1-g", "ddp2-c", "sda-reg", "basdat-a", "os-a", "jarkom-a"]


def lookup_ta_identity(name: str, npm: str) -> dict | None:
    """Look up a TA registration entry by exact normalized (name, NPM)."""
    key = (normalize_name(name), normalize_npm(npm))
    if not key[0] or not key[1]:
        return None
    return TA_IDENTITY_REGISTRY.get(key)


def resolve_user_roles(
    name: str,
    npm: str,
    username: str = "",
    base_role: str = "",
    peran_user: str = "",
    student_identities: set[tuple[str, str]] | None = None,
) -> tuple[list[str], dict | None]:
    """Resolve integrated roles (mahasiswa, asdos, or both) using name & NPM recognition."""
    norm_name = normalize_name(name)
    norm_npm = normalize_npm(npm)
    clean_username = username.strip().lower()
    clean_peran = peran_user.strip().lower()
    clean_base = base_role.strip().lower()

    ta_entry = lookup_ta_identity(name, npm)

    has_asdos = bool(
        ta_entry is not None
        or (clean_username and clean_username in TA_USERNAME_WHITELIST)
        or (norm_npm and norm_npm in TA_NPM_WHITELIST)
        or clean_base == "asdos"
        or clean_peran in {"staff", "dosen", "asdos"}
    )

    in_student_records = bool(
        student_identities
        and norm_name
        and norm_npm
        and (norm_name, norm_npm) in student_identities
    )
    has_student_npm = len(norm_npm) == 10 and norm_npm.isdigit() and clean_peran not in {"staff", "dosen"}

    has_mahasiswa = bool(
        in_student_records
        or clean_peran == "mahasiswa"
        or clean_base == "mahasiswa"
        or has_student_npm
    )

    roles: list[str] = []
    if has_mahasiswa:
        roles.append("mahasiswa")
    if has_asdos:
        roles.append("asdos")
    if not roles:
        roles.append("mahasiswa")

    return roles, ta_entry


def sync_user_roles(
    user: dict | None,
    all_class_ids: Iterable[str] | None = None,
    student_identities: set[tuple[str, str]] | None = None,
) -> dict | None:
    """Ensure an existing session user dict has up-to-date integrated roles & TA classes."""
    if not user:
        return None

    updated = dict(user)
    name = str(updated.get("name", ""))
    npm = str(updated.get("npm", ""))
    username = str(updated.get("username", ""))
    base_role = str(updated.get("role", ""))

    roles, ta_entry = resolve_user_roles(
        name=name,
        npm=npm,
        username=username,
        base_role=base_role,
        student_identities=student_identities,
    )

    updated["roles"] = roles
    updated["isDualRole"] = "mahasiswa" in roles and "asdos" in roles
    updated["role"] = "asdos" if "asdos" in roles else roles[0]

    if "asdos" in roles:
        assigned = list(updated.get("assignedClasses") or [])
        if not assigned:
            if ta_entry and ta_entry.get("assignedClasses"):
                assigned = list(ta_entry["assignedClasses"])
            elif all_class_ids:
                assigned = list(all_class_ids)
            else:
                assigned = list(DEFAULT_ALL_CLASSES)
        updated["assignedClasses"] = assigned
    else:
        updated.setdefault("assignedClasses", [])

    return updated


def is_real_sso_enabled() -> bool:
    """Return True when real SSO UI CAS login is explicitly enabled via env var."""
    return os.environ.get("ENABLE_REAL_SSO", "").strip().lower() in {"1", "true", "yes"}


def _format_display_name(username: str) -> str:
    parts = [
        "".join(ch for ch in part if not ch.isdigit())
        for part in username.split(".")
    ]
    words = [part.capitalize() for part in parts if part]
    return " ".join(words) if words else username


def authenticate_demo(
    raw_username: str,
    all_class_ids: Iterable[str] | None = None,
    student_identities: set[tuple[str, str]] | None = None,
    name_override: str = "",
    npm_override: str = "",
) -> dict | None:
    """Authenticate a local demo user with integrated mahasiswa + asdos recognition."""
    cleaned = raw_username.strip().lower().replace("@ui.ac.id", "")
    if not cleaned:
        return None

    available_classes = list(all_class_ids) if all_class_ids else list(DEFAULT_ALL_CLASSES)

    if cleaned in SSO_DIRECTORY:
        entry = dict(SSO_DIRECTORY[cleaned])
        name = name_override.strip() or entry["name"]
        npm = npm_override.strip() or entry["npm"]
        roles, ta_entry = resolve_user_roles(
            name=name,
            npm=npm,
            username=cleaned,
            base_role=entry.get("role", "mahasiswa"),
            student_identities=student_identities,
        )
        assigned = list(entry.get("assignedClasses") or [])
        if "asdos" in roles and not assigned:
            assigned = list(ta_entry["assignedClasses"]) if ta_entry else available_classes
        return User(
            name=name,
            npm=npm,
            username=cleaned,
            role="asdos" if "asdos" in roles else roles[0],
            roles=roles,
            title=entry["title"],
            assigned_classes=assigned if "asdos" in roles else [],
        ).to_dict()

    display_name = name_override.strip() or _format_display_name(cleaned)
    hint_asdos = "asdos" in cleaned or cleaned in TA_USERNAME_WHITELIST
    npm = npm_override.strip() or ("2306219901" if hint_asdos else "2406358821")
    roles, ta_entry = resolve_user_roles(
        name=display_name,
        npm=npm,
        username=cleaned,
        base_role="asdos" if hint_asdos else "mahasiswa",
        student_identities=student_identities,
    )

    is_ta = "asdos" in roles
    is_dual = is_ta and "mahasiswa" in roles
    if is_dual:
        title = f"Mahasiswa & {ta_entry['taTitle']}" if ta_entry else "Mahasiswa & Asisten Dosen Fasilkom"
    elif is_ta:
        title = ta_entry["taTitle"] if ta_entry else "Asisten Dosen Fasilkom"
    else:
        title = "Mahasiswa Fasilkom"

    assigned_classes = (
        list(ta_entry["assignedClasses"])
        if (is_ta and ta_entry and ta_entry.get("assignedClasses"))
        else (available_classes if is_ta else [])
    )

    return User(
        name=display_name,
        npm=npm,
        username=cleaned,
        role="asdos" if is_ta else "mahasiswa",
        roles=roles,
        title=title,
        assigned_classes=assigned_classes,
    ).to_dict()


def build_cas_login_url(service_url: str) -> str:
    """Build the UI SSO CAS 2.0 login redirect URL."""
    base = SSO_CAS_BASE_URL.rstrip("/") + "/login"
    return f"{base}?{urllib.parse.urlencode({'service': service_url})}"


def build_cas_logout_url(service_url: str) -> str:
    """Build the UI SSO CAS 2.0 logout redirect URL."""
    base = SSO_CAS_BASE_URL.rstrip("/") + "/logout"
    return f"{base}?{urllib.parse.urlencode({'url': service_url})}"


def _parse_cas_xml(
    xml_payload: str,
    all_class_ids: Iterable[str] | None = None,
    student_identities: set[tuple[str, str]] | None = None,
) -> dict | None:
    """Parse a CAS 2.0 serviceValidate XML response into a normalized User dict."""
    try:
        root = ET.fromstring(xml_payload)
    except ET.ParseError:
        return None

    success = root.find("cas:authenticationSuccess", CAS_NAMESPACE)
    if success is None:
        return None

    username_el = success.find("cas:user", CAS_NAMESPACE)
    if username_el is None or not (username_el.text or "").strip():
        return None

    username = username_el.text.strip().lower()
    attrs = success.find("cas:attributes", CAS_NAMESPACE)

    def _attr(tag: str, default: str = "") -> str:
        if attrs is None:
            return default
        el = attrs.find(f"cas:{tag}", CAS_NAMESPACE)
        return el.text.strip() if el is not None and el.text else default

    # TODO: Verify exact CAS attribute names & kd_org faculty/prodi mappings against
    # upperclassmen's SSO UI reference repo (commonly: nama, npm, kd_org, peran_user).
    nama = _attr("nama", _format_display_name(username))
    npm = _attr("npm", "")
    kd_org = _attr("kd_org", "")
    peran_user = _attr("peran_user", "mahasiswa").lower()

    known_entry = SSO_DIRECTORY.get(username)
    resolved_npm = npm or (known_entry["npm"] if known_entry else "0000000000")

    roles, ta_entry = resolve_user_roles(
        name=nama,
        npm=resolved_npm,
        username=username,
        peran_user=peran_user,
        student_identities=student_identities,
    )

    is_ta = "asdos" in roles
    is_dual = is_ta and "mahasiswa" in roles
    primary_role = "asdos" if is_ta else roles[0]

    if is_ta:
        if ta_entry and ta_entry.get("assignedClasses"):
            assigned_classes = list(ta_entry["assignedClasses"])
        elif known_entry and known_entry.get("assignedClasses"):
            assigned_classes = list(known_entry["assignedClasses"])
        elif all_class_ids:
            assigned_classes = list(all_class_ids)
        else:
            assigned_classes = list(DEFAULT_ALL_CLASSES)
    else:
        assigned_classes = []

    title_suffix = f" ({kd_org})" if kd_org else ""
    if is_dual:
        title = f"Mahasiswa & Asisten Dosen Fasilkom{title_suffix}"
    elif is_ta:
        title = f"Asisten Dosen Fasilkom{title_suffix}"
    else:
        title = f"Mahasiswa UI{title_suffix}"

    return User(
        name=nama,
        npm=resolved_npm,
        username=username,
        role=primary_role,
        roles=roles,
        title=title,
        assigned_classes=assigned_classes,
    ).to_dict()


def validate_cas_ticket(
    ticket: str,
    service_url: str,
    all_class_ids: Iterable[str] | None = None,
    student_identities: set[tuple[str, str]] | None = None,
    timeout_seconds: float = 8.0,
) -> dict | None:
    """Validate a CAS 2.0 ticket with sso.ui.ac.id and return the authenticated user dict."""
    if not ticket:
        return None

    validate_base = SSO_CAS_BASE_URL.rstrip("/") + "/serviceValidate"
    query = urllib.parse.urlencode({"ticket": ticket, "service": service_url})
    url = f"{validate_base}?{query}"

    try:
        with urllib.request.urlopen(url, timeout=timeout_seconds) as resp:
            xml_payload = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None

    return _parse_cas_xml(
        xml_payload,
        all_class_ids=all_class_ids,
        student_identities=student_identities,
    )
