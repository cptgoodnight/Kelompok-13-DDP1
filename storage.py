"""JSON persistence, SCELE class rosters, and rack CRUD queries for Rak-it! Pacil (Member 2)."""

from __future__ import annotations

import copy
import csv
import io
import json
import time
from datetime import datetime
from pathlib import Path

from models import (
    ClassRoster,
    Envelope,
    LocationReport,
    QuizRecord,
    Student,
    get_all_cubby_ids,
    is_asdos,
    normalize_name,
    normalize_npm,
)

DATA_DIR = Path(__file__).parent / "data"
DATA_FILE = DATA_DIR / "store.json"

INITIAL_CLASS_ROSTERS: dict[str, dict] = {
    "ddp1-g": {
        "id": "ddp1-g",
        "course": "DDP 1",
        "className": "Kelas G",
        "label": "DDP 1 — Kelas G",
        "students": [
            {"npm": "2406351891", "name": "Alya Zahra Ramadhani", "username": "alya.zahra24"},
            {"npm": "2406351204", "name": "Muhammad Rafli Alfarizi", "username": "muhammad.rafli24"},
            {"npm": "2406351990", "name": "Kevin Wijaya Kusuma", "username": "kevin.wijaya24"},
            {"npm": "2406352011", "name": "Fadhil Rahman Hakim", "username": "fadhil.rahman24"},
            {"npm": "2406352088", "name": "Siti Nurhaliza Putri", "username": "siti.nurhaliza24"},
            {"npm": "2406351442", "name": "Bagas Kara Pratama", "username": "bagas.kara24"},
            {"npm": "2406357001", "name": "Syifa Aulia Rahma", "username": "syifa.aulia24"},
            {"npm": "2406357002", "name": "Bima Sakti Putra", "username": "bima.sakti24"},
        ],
    },
    "ddp2-c": {
        "id": "ddp2-c",
        "course": "DDP 2",
        "className": "Kelas C",
        "label": "DDP 2 — Kelas C",
        "students": [
            {"npm": "2406353112", "name": "Farhan Syahputra", "username": "farhan.syahputra24"},
            {"npm": "2406353199", "name": "Mutiara Salsabila", "username": "mutiara.salsabila24"},
            {"npm": "2406357003", "name": "Clarissa Jasmine Putri", "username": "clarissa.jasmine24"},
            {"npm": "2406357004", "name": "Muhammad Alif Ramadhan", "username": "muhammad.alif24"},
            {"npm": "2406354110", "name": "Raka Aditya Nugraha", "username": "raka.aditya24"},
            {"npm": "2406354221", "name": "Salsabila Khairunnisa", "username": "salsabila.k24"},
        ],
    },
    "sda-reg": {
        "id": "sda-reg",
        "course": "SDA",
        "className": "Kelas Reguler",
        "label": "SDA — Kelas Reguler",
        "students": [
            {"npm": "2306214812", "name": "Rizky Maulana Akbar", "username": "rizky.maulana23"},
            {"npm": "2306215110", "name": "Clarissa Aurelia Wijaya", "username": "clarissa.aurelia23"},
            {"npm": "2306215334", "name": "Daniel Sebastian Lim", "username": "daniel.sebastian23"},
            {"npm": "2306214901", "name": "Anisa Fitriani", "username": "anisa.fitriani23"},
            {"npm": "2306214777", "name": "Hendra Gunawan", "username": "hendra.gunawan23"},
            {"npm": "2306217102", "name": "Andika Pratama", "username": "andika.pratama23"},
        ],
    },
    "basdat-a": {
        "id": "basdat-a",
        "course": "Basdat",
        "className": "Kelas A",
        "label": "Basdat — Kelas A",
        "students": [
            {"npm": "2306216001", "name": "Galih Permana", "username": "galih.permana23"},
            {"npm": "2306216044", "name": "Tiara Andini Putri", "username": "tiara.andini23"},
            {"npm": "2306216123", "name": "Shafira Azzahra", "username": "shafira.azzahra23"},
            {"npm": "2306218105", "name": "Reyhan Zulfikar", "username": "reyhan.zulfikar23"},
            {"npm": "2306218502", "name": "Naufal Hakim", "username": "naufal.hakim23"},
        ],
    },
    "os-a": {
        "id": "os-a",
        "course": "OS",
        "className": "Kelas A",
        "label": "OS — Kelas A",
        "students": [
            {"npm": "2206081234", "name": "Daffa Alifiansyah", "username": "daffa.alif22"},
            {"npm": "2206081567", "name": "Putri Amalia Kartika", "username": "putri.amalia22"},
            {"npm": "2206081902", "name": "Bagas Prakoso", "username": "bagas.prakoso22"},
            {"npm": "2206082115", "name": "Rania Salsabila", "username": "rania.salsabila22"},
        ],
    },
    "jarkom-a": {
        "id": "jarkom-a",
        "course": "Jarkom",
        "className": "Kelas A",
        "label": "Jarkom — Kelas A",
        "students": [
            {"npm": "2206081902", "name": "Bagas Prakoso", "username": "bagas.prakoso22"},
            {"npm": "2206081234", "name": "Daffa Alifiansyah", "username": "daffa.alif22"},
            {"npm": "2206082301", "name": "Fajar Nugroho", "username": "fajar.nugroho22"},
            {"npm": "2206082450", "name": "Nadine Larasati", "username": "nadine.larasati22"},
        ],
    },
}

INITIAL_ENVELOPES: list[dict] = [
    # Baris A (A1, A2, A3)
    {"id": "env-a1-1", "cubby": "A1", "course": "DDP 1", "label": "Amplop Cokelat - DDP 1 Kelas A (Kuis 1)", "folderType": "Amplop Cokelat", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "20 Nov, 14:20"},
    {"id": "env-a1-2", "cubby": "A1", "course": "DDP 1", "label": "Amplop Cokelat - DDP 1 Kelas B (Kuis 2)", "folderType": "Amplop Cokelat", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "21 Nov, 09:10"},
    {"id": "env-a2-1", "cubby": "A2", "course": "SDA", "label": "Amplop Cokelat - SDA Reguler (Kuis 1 AVL)", "folderType": "Amplop Cokelat Besar", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "19 Nov, 11:40"},
    {"id": "env-a2-2", "cubby": "A2", "course": "SDA", "label": "Amplop Cokelat - SDA KKI (Kuis 2 Graph)", "folderType": "Amplop Cokelat", "placedBy": "Nadia Khairunnisa (Asdos)", "dateAdded": "20 Nov, 16:00"},
    {"id": "env-a2-3", "cubby": "A2", "course": "SDA", "label": "Amplop Cokelat - SDA Susulan", "folderType": "Amplop Cokelat", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "21 Nov, 08:15"},
    {"id": "env-a3-1", "cubby": "A3", "course": "OS", "label": "Amplop Cokelat - Sistem Operasi (Kuis 2)", "folderType": "Amplop Cokelat", "placedBy": "Nadia Khairunnisa (Asdos)", "dateAdded": "21 Nov, 10:10"},
    {"id": "env-a3-2", "cubby": "A3", "course": "Jarkom", "label": "Amplop Cokelat - Jarkom Kelas A", "folderType": "Amplop Cokelat", "placedBy": "Nadia Khairunnisa (Asdos)", "dateAdded": "21 Nov, 10:30"},
    # Baris B (B1, B2, B3)
    {"id": "env-b1-1", "cubby": "B1", "course": "DDP 2", "label": "Map Kuning - DDP 2 Kelas C (Kuis 1)", "folderType": "Map Kuning", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "20 Nov, 13:00"},
    {"id": "env-b2-1", "cubby": "B2", "course": "Basdat", "label": "Amplop Cokelat - Basdat (ERD & SQL)", "folderType": "Amplop Cokelat", "placedBy": "Nadia Khairunnisa (Asdos)", "dateAdded": "20 Nov, 15:30"},
    {"id": "env-b3-1", "cubby": "B3", "course": "TBA", "label": "Amplop Cokelat - TBA (DFA & NFA)", "folderType": "Amplop Cokelat", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "21 Nov, 08:45"},
    # Baris C (C1, C2, C3)
    {"id": "env-c1-1", "cubby": "C1", "course": "Kalkulus 1", "label": "Amplop Cokelat - Kalkulus 1 Kelas B", "folderType": "Amplop Cokelat Besar", "placedBy": "Asdos Kalkulus", "dateAdded": "20 Nov, 09:15"},
    {"id": "env-c2-1", "cubby": "C2", "course": "Matdis 1", "label": "Amplop Cokelat - Matdis 1 (Logika)", "folderType": "Amplop Cokelat", "placedBy": "Asdos Matdis", "dateAdded": "19 Nov, 16:20"},
    {"id": "env-c3-1", "cubby": "C3", "course": "Alin", "label": "Amplop Cokelat - Aljabar Linear", "folderType": "Amplop Cokelat", "placedBy": "Asdos Alin", "dateAdded": "21 Nov, 08:30"},
    # Baris D (D2, D3)
    {"id": "env-d2-1", "cubby": "D2", "course": "Adpro", "label": "Amplop Cokelat - Pemrograman Lanjut", "folderType": "Amplop Cokelat", "placedBy": "Asdos Adpro", "dateAdded": "20 Nov, 11:00"},
    {"id": "env-d3-1", "cubby": "D3", "course": "Susulan", "label": "Amplop Cokelat - Lab & Susulan Gabungan", "folderType": "Amplop Cokelat", "placedBy": "Tim Asdos", "dateAdded": "21 Nov, 12:15"},
    # Baris E (E1, E3; E2 kosong)
    {"id": "env-e1-1", "cubby": "E1", "course": "DDP 1", "label": "Amplop Cokelat - Arsip Kuis Awal Semester", "folderType": "Amplop Cokelat Besar", "placedBy": "Jonathan Tan (Asdos)", "dateAdded": "15 Nov, 09:00"},
    {"id": "env-e3-1", "cubby": "E3", "course": "Kalkulus 1", "label": "Map Kuning - Kalkulus Kelas A", "folderType": "Map Kuning", "placedBy": "Asdos Kalkulus", "dateAdded": "18 Nov, 14:00"},
]

INITIAL_QUIZZES: list[dict] = [
    # Inside Envelope env-a1-1 (DDP 1 Kelas A in A1)
    {"id": "q-101", "envelopeId": "env-a1-1", "cubby": "A1", "studentName": "Alya Zahra Ramadhani", "npm": "2406351891", "course": "DDP 1", "quizTitle": "Kuis 1 - Percabangan & Loop", "status": "available", "dateAdded": "20 Nov, 14:20", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-102", "envelopeId": "env-a1-1", "cubby": "A1", "studentName": "Muhammad Rafli Alfarizi", "npm": "2406351204", "course": "DDP 1", "quizTitle": "Kuis 1 - Percabangan & Loop", "status": "available", "dateAdded": "20 Nov, 14:20", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-103", "envelopeId": "env-a1-1", "cubby": "A1", "studentName": "Kevin Wijaya Kusuma", "npm": "2406351990", "course": "DDP 1", "quizTitle": "Kuis 1 - Percabangan & Loop", "status": "picked_up", "dateAdded": "20 Nov, 14:20", "pickedUpBy": "Kevin (2406351990)", "pickedUpAt": "21 Nov, 09:30"},
    # Inside Envelope env-a1-2 (DDP 1 Kelas B in A1)
    {"id": "q-104", "envelopeId": "env-a1-2", "cubby": "A1", "studentName": "Fadhil Rahman Hakim", "npm": "2406352011", "course": "DDP 1", "quizTitle": "Kuis 2 - List & String", "status": "available", "dateAdded": "21 Nov, 09:10", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-105", "envelopeId": "env-a1-2", "cubby": "A1", "studentName": "Siti Nurhaliza Putri", "npm": "2406352088", "course": "DDP 1", "quizTitle": "Kuis 2 - List & String", "status": "available", "dateAdded": "21 Nov, 09:10", "pickedUpBy": None, "pickedUpAt": None},
    # Loose Paper in A1
    {"id": "q-106", "envelopeId": None, "cubby": "A1", "studentName": "Bagas Kara Pratama", "npm": "2406351442", "course": "DDP 1", "quizTitle": "Kuis 1 (Amplop Sobek)", "status": "available", "dateAdded": "20 Nov, 15:00", "pickedUpBy": None, "pickedUpAt": None},
    # Inside Envelope env-a2-1, env-a2-2, env-a2-3 (SDA in A2)
    {"id": "q-201", "envelopeId": "env-a2-1", "cubby": "A2", "studentName": "Jonathan Christopher Tan", "npm": "2306214509", "course": "SDA", "quizTitle": "Kuis 1 - AVL Tree & Heap", "status": "available", "dateAdded": "19 Nov, 11:40", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-202", "envelopeId": "env-a2-1", "cubby": "A2", "studentName": "Nadia Khairunnisa", "npm": "2306215567", "course": "SDA", "quizTitle": "Kuis 1 - AVL Tree & Heap", "status": "available", "dateAdded": "19 Nov, 11:40", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-203", "envelopeId": "env-a2-1", "cubby": "A2", "studentName": "Rizky Maulana Akbar", "npm": "2306214812", "course": "SDA", "quizTitle": "Kuis 1 - AVL Tree & Heap", "status": "available", "dateAdded": "19 Nov, 11:40", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-204", "envelopeId": "env-a2-2", "cubby": "A2", "studentName": "Clarissa Aurelia Wijaya", "npm": "2306215110", "course": "SDA", "quizTitle": "Kuis 2 - Shortest Path", "status": "available", "dateAdded": "20 Nov, 16:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-205", "envelopeId": "env-a2-2", "cubby": "A2", "studentName": "Daniel Sebastian Lim", "npm": "2306215334", "course": "SDA", "quizTitle": "Kuis 2 - Shortest Path", "status": "available", "dateAdded": "20 Nov, 16:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-206", "envelopeId": "env-a2-3", "cubby": "A2", "studentName": "Anisa Fitriani", "npm": "2306214901", "course": "SDA", "quizTitle": "Kuis Susulan SDA", "status": "available", "dateAdded": "21 Nov, 08:15", "pickedUpBy": None, "pickedUpAt": None},
    # Loose Paper in A2
    {"id": "q-207", "envelopeId": None, "cubby": "A2", "studentName": "Hendra Gunawan", "npm": "2306214777", "course": "SDA", "quizTitle": "Kuis 1 - Lembar Lepas", "status": "available", "dateAdded": "20 Nov, 10:15", "pickedUpBy": None, "pickedUpAt": None},
    # A3 (OS & Jarkom)
    {"id": "q-301", "envelopeId": "env-a3-1", "cubby": "A3", "studentName": "Daffa Alifiansyah", "npm": "2206081234", "course": "OS", "quizTitle": "Kuis 2 - Deadlock & Memory", "status": "available", "dateAdded": "21 Nov, 10:10", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-302", "envelopeId": "env-a3-1", "cubby": "A3", "studentName": "Putri Amalia Kartika", "npm": "2206081567", "course": "OS", "quizTitle": "Kuis 2 - Deadlock & Memory", "status": "available", "dateAdded": "21 Nov, 10:10", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-303", "envelopeId": "env-a3-2", "cubby": "A3", "studentName": "Bagas Prakoso", "npm": "2206081902", "course": "Jarkom", "quizTitle": "Kuis 1 - TCP/IP & Subnetting", "status": "available", "dateAdded": "21 Nov, 10:30", "pickedUpBy": None, "pickedUpAt": None},
    # B1 (DDP 2)
    {"id": "q-401", "envelopeId": "env-b1-1", "cubby": "B1", "studentName": "Farhan Syahputra", "npm": "2406353112", "course": "DDP 2", "quizTitle": "Kuis 1 - OOP & Inheritance", "status": "available", "dateAdded": "20 Nov, 13:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-402", "envelopeId": "env-b1-1", "cubby": "B1", "studentName": "Mutiara Salsabila", "npm": "2406353199", "course": "DDP 2", "quizTitle": "Kuis 1 - OOP & Inheritance", "status": "available", "dateAdded": "20 Nov, 13:00", "pickedUpBy": None, "pickedUpAt": None},
    # B2 (Loose papers stack + Basdat envelope)
    {"id": "q-501", "envelopeId": None, "cubby": "B2", "studentName": "Galih Permana", "npm": "2306216001", "course": "Basdat", "quizTitle": "Kuis 1 - Lembar Lepas", "status": "available", "dateAdded": "19 Nov, 14:10", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-502", "envelopeId": None, "cubby": "B2", "studentName": "Tiara Andini Putri", "npm": "2306216044", "course": "Basdat", "quizTitle": "Kuis 1 - Lembar Lepas", "status": "available", "dateAdded": "19 Nov, 14:10", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-503", "envelopeId": "env-b2-1", "cubby": "B2", "studentName": "Shafira Azzahra", "npm": "2306216123", "course": "Basdat", "quizTitle": "Kuis 2 - Relational Algebra", "status": "available", "dateAdded": "20 Nov, 15:30", "pickedUpBy": None, "pickedUpAt": None},
    # B3 (TBA)
    {"id": "q-601", "envelopeId": "env-b3-1", "cubby": "B3", "studentName": "Andika Pratama", "npm": "2306217102", "course": "TBA", "quizTitle": "Kuis 1 - Regular Expression", "status": "available", "dateAdded": "21 Nov, 08:45", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-602", "envelopeId": "env-b3-1", "cubby": "B3", "studentName": "Vina Panduwinata", "npm": "2306217188", "course": "TBA", "quizTitle": "Kuis 1 - Regular Expression", "status": "available", "dateAdded": "21 Nov, 08:45", "pickedUpBy": None, "pickedUpAt": None},
    # Baris C (C1, C2, C3)
    {"id": "q-701", "envelopeId": "env-c1-1", "cubby": "C1", "studentName": "Raka Aditya Nugraha", "npm": "2406354110", "course": "Kalkulus 1", "quizTitle": "Kuis 2 - Turunan & Limit", "status": "available", "dateAdded": "20 Nov, 09:15", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-702", "envelopeId": "env-c2-1", "cubby": "C2", "studentName": "Salsabila Khairunnisa", "npm": "2406354221", "course": "Matdis 1", "quizTitle": "Kuis 1 - Induksi Matematika", "status": "available", "dateAdded": "19 Nov, 16:20", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-703", "envelopeId": "env-c3-1", "cubby": "C3", "studentName": "Reyhan Zulfikar", "npm": "2306218105", "course": "Alin", "quizTitle": "Kuis 1 - Determinan & Matriks", "status": "available", "dateAdded": "21 Nov, 08:30", "pickedUpBy": None, "pickedUpAt": None},
    # Baris D (D1 loose papers only, D2, D3)
    {"id": "q-801", "envelopeId": None, "cubby": "D1", "studentName": "Ilham Saputra", "npm": "2406355101", "course": "Statprob", "quizTitle": "Kuis 1 - Kertas Lepas", "status": "available", "dateAdded": "20 Nov, 10:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-802", "envelopeId": "env-d2-1", "cubby": "D2", "studentName": "Naufal Hakim", "npm": "2306218502", "course": "Adpro", "quizTitle": "Kuis 1 - Concurrency", "status": "available", "dateAdded": "20 Nov, 11:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-803", "envelopeId": "env-d3-1", "cubby": "D3", "studentName": "Citra Kirana Dewi", "npm": "2306218990", "course": "Susulan", "quizTitle": "Kuis Susulan Lab", "status": "available", "dateAdded": "21 Nov, 12:15", "pickedUpBy": None, "pickedUpAt": None},
    # Baris E (E1, E3; E2 kosong)
    {"id": "q-901", "envelopeId": "env-e1-1", "cubby": "E1", "studentName": "Bintang Ramadhan", "npm": "2406350012", "course": "DDP 1", "quizTitle": "Kuis 0 - Pengenalan Python", "status": "available", "dateAdded": "15 Nov, 09:00", "pickedUpBy": None, "pickedUpAt": None},
    {"id": "q-902", "envelopeId": "env-e3-1", "cubby": "E3", "studentName": "Larasati Ayuningtyas", "npm": "2406350099", "course": "Kalkulus 1", "quizTitle": "Kuis 1 - Fungsi & Grafik", "status": "available", "dateAdded": "18 Nov, 14:00", "pickedUpBy": None, "pickedUpAt": None},
]

INITIAL_NOTIFICATIONS: list[dict] = [
    {
        "id": "notif-init-1",
        "recipientNpm": "2406351891",
        "recipientName": "Alya Zahra Ramadhani",
        "senderName": "Jonathan Christopher Tan",
        "cubby": "A1",
        "envelopeId": "env-a1-1",
        "quizId": "q-101",
        "course": "DDP 1",
        "className": "Kelas A",
        "quizTitle": "Kuis 1 - Percabangan & Loop",
        "channels": ["Inbox Web", "Email @ui.ac.id"],
        "dateAdded": "20 Nov, 14:20",
        "read": False,
    },
    {
        "id": "notif-init-2",
        "recipientNpm": "2306214509",
        "recipientName": "Jonathan Christopher Tan",
        "senderName": "Nadia Khairunnisa",
        "cubby": "A2",
        "envelopeId": "env-a2-1",
        "quizId": "q-201",
        "course": "SDA",
        "className": "Kelas Reguler",
        "quizTitle": "Kuis 1 - AVL Tree & Heap",
        "channels": ["Inbox Web", "Email @ui.ac.id"],
        "dateAdded": "19 Nov, 11:40",
        "read": False,
    },
]


def _format_now() -> str:
    return f"Hari ini, {datetime.now().strftime('%H:%M')}"


class RackStore:
    """File-backed JSON store managing envelopes, quiz sheets, rosters, and notifications."""

    def __init__(self, file_path: Path = DATA_FILE) -> None:
        self.file_path = Path(file_path)
        self.envelopes: list[dict] = []
        self.quizzes: list[dict] = []
        self.notifications: list[dict] = []
        self.location_reports: list[dict] = []
        self.class_rosters: dict[str, dict] = copy.deepcopy(INITIAL_CLASS_ROSTERS)
        self.load()

    def load(self) -> None:
        """Load state from JSON file or seed initial demo data on first run."""
        if self.file_path.exists():
            try:
                data = json.loads(self.file_path.read_text(encoding="utf-8"))
                loaded_envelopes = data.get("envelopes", copy.deepcopy(INITIAL_ENVELOPES))
                loaded_quizzes = data.get("quizzes", copy.deepcopy(INITIAL_QUIZZES))
                valid_cubbies = set(get_all_cubby_ids())
                has_legacy_cubby = any(
                    item.get("cubby") not in valid_cubbies
                    for item in (*loaded_envelopes, *loaded_quizzes)
                )
                if has_legacy_cubby:
                    self.reset()
                    return

                self.envelopes = loaded_envelopes
                self.quizzes = loaded_quizzes
                self.notifications = data.get("notifications", copy.deepcopy(INITIAL_NOTIFICATIONS))
                self.class_rosters = data.get("classRosters", copy.deepcopy(INITIAL_CLASS_ROSTERS))
                self.location_reports = data.get("locationReports", [])
                return
            except (json.JSONDecodeError, OSError):
                pass

        self.reset()

    def save(self) -> None:
        """Persist current store state to disk."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "envelopes": self.envelopes,
            "quizzes": self.quizzes,
            "notifications": self.notifications,
            "classRosters": self.class_rosters,
            "locationReports": self.location_reports,
        }
        self.file_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def reset(self) -> None:
        """Restore initial demo data and write it to disk."""
        self.envelopes = copy.deepcopy(INITIAL_ENVELOPES)
        self.quizzes = copy.deepcopy(INITIAL_QUIZZES)
        self.notifications = copy.deepcopy(INITIAL_NOTIFICATIONS)
        self.class_rosters = copy.deepcopy(INITIAL_CLASS_ROSTERS)
        self.location_reports = []
        self.save()

    def get_class_rosters(self, assigned_ids: list[str] | None = None) -> dict[str, dict]:
        """Return rosters filtered to a TA's assigned class IDs (or all if omitted)."""
        if not assigned_ids:
            return copy.deepcopy(self.class_rosters)
        return {
            cid: copy.deepcopy(self.class_rosters[cid])
            for cid in assigned_ids
            if cid in self.class_rosters
        }

    def create_envelope_batch(
        self,
        ta_user: dict,
        class_id: str,
        quiz_name: str,
        cubby: str,
        folder_type: str,
        selected_npms: list[str],
    ) -> tuple[dict, list[dict], int, dict]:
        """Create an envelope and quiz records only for checked students in the class."""
        roster = self.class_rosters.get(class_id)
        if not roster:
            raise ValueError(f"Kelas '{class_id}' tidak ditemukan.")

        selected_set = {str(npm).strip() for npm in selected_npms}
        checked_students = [s for s in roster["students"] if s["npm"] in selected_set]
        if not checked_students:
            raise ValueError("Pilih minimal 1 mahasiswa yang kuisnya sudah dinilai.")

        timestamp = _format_now()
        base_ms = int(time.time() * 1000)
        new_env_id = f"env-{base_ms}"
        full_label = f"{folder_type} - {roster['course']} {roster['className']} ({quiz_name})"

        envelope = Envelope(
            id=new_env_id,
            cubby=cubby,
            course=roster["course"],
            label=full_label,
            folder_type=folder_type,
            placed_by=f"{ta_user['name']} (Asdos)",
            date_added=timestamp,
        ).to_dict()

        created_quizzes: list[dict] = []
        for idx, student in enumerate(checked_students):
            quiz = QuizRecord(
                id=f"q-{base_ms}-{idx}",
                envelope_id=new_env_id,
                cubby=cubby,
                student_name=student["name"],
                npm=student["npm"],
                course=roster["course"],
                quiz_title=f"{quiz_name} ({roster['className']})",
                status="available",
                date_added=timestamp,
            ).to_dict()
            created_quizzes.append(quiz)

        # Preserve newest-first ordering from the frontend mockup
        for quiz in reversed(created_quizzes):
            self.quizzes.insert(0, quiz)
        self.envelopes.insert(0, envelope)
        self.save()

        skipped_count = len(roster["students"]) - len(checked_students)
        return envelope, created_quizzes, skipped_count, roster

    def create_loose_quiz(
        self,
        ta_user: dict,
        class_id: str,
        selected_npm: str,
        manual_name: str,
        manual_npm: str,
        quiz_title: str,
        cubby: str,
    ) -> tuple[dict, dict | None]:
        """Create a single loose quiz sheet (outside an envelope)."""
        roster = self.class_rosters.get(class_id)

        if selected_npm == "__manual__":
            student_name = manual_name.strip()
            student_npm = manual_npm.strip()
        elif roster:
            found = next((s for s in roster["students"] if s["npm"] == selected_npm), None)
            if not found:
                raise ValueError("Mahasiswa tidak ditemukan pada daftar kelas.")
            student_name = found["name"]
            student_npm = found["npm"]
        else:
            raise ValueError("Kelas atau mahasiswa belum dipilih.")

        if not student_name or not student_npm:
            raise ValueError("Nama dan NPM mahasiswa wajib diisi.")

        course = roster["course"] if roster else "Umum"
        timestamp = _format_now()
        base_ms = int(time.time() * 1000)

        quiz = QuizRecord(
            id=f"q-{base_ms}",
            envelope_id=None,
            cubby=cubby,
            student_name=student_name,
            npm=student_npm,
            course=course,
            quiz_title=f"{quiz_title} (Ditaruh {ta_user['name']})",
            status="available",
            date_added=timestamp,
        ).to_dict()

        self.quizzes.insert(0, quiz)
        self.save()
        return quiz, roster

    def mark_quiz_picked_up(self, quiz_id: str, verifier: str) -> dict | None:
        """Mark a quiz as picked up and clear any unread notification pointing to it."""
        target = next((q for q in self.quizzes if q["id"] == quiz_id), None)
        if not target:
            return None

        target["status"] = "picked_up"
        target["pickedUpBy"] = verifier.strip()
        target["pickedUpAt"] = _format_now()

        for notif in self.notifications:
            if notif.get("quizId") == quiz_id:
                notif["read"] = True

        self.save()
        return target

    def add_notifications(self, items: list[dict]) -> None:
        """Prepend new notifications and persist."""
        if not items:
            return
        for item in reversed(items):
            self.notifications.insert(0, item)
        self.save()

    def get_student_identities(self) -> set[tuple[str, str]]:
        """Return all known (normalized name, normalized NPM) student identities in the store."""
        identities: set[tuple[str, str]] = set()
        for roster in self.class_rosters.values():
            for student in roster.get("students") or []:
                name_key = normalize_name(student.get("name", ""))
                npm_key = normalize_npm(student.get("npm", ""))
                if name_key and npm_key:
                    identities.add((name_key, npm_key))
        for quiz in self.quizzes:
            name_key = normalize_name(quiz.get("studentName", ""))
            npm_key = normalize_npm(quiz.get("npm", ""))
            if name_key and npm_key:
                identities.add((name_key, npm_key))
        return identities

    def get_personal_quizzes_for_user(self, user: dict | None) -> list[dict]:
        """Return quiz sheets belonging to the active user (matched by NPM or Name+NPM)."""
        if not user:
            return []
        user_npm = normalize_npm(user.get("npm", ""))
        user_name = normalize_name(user.get("name", ""))
        if not user_npm and not user_name:
            return []

        matched: list[dict] = []
        for quiz in self.quizzes:
            q_npm = normalize_npm(quiz.get("npm", ""))
            q_name = normalize_name(quiz.get("studentName", ""))
            if user_npm and q_npm and q_npm == user_npm:
                matched.append(quiz)
            elif user_name and q_name and q_name == user_name and (not user_npm or not q_npm):
                matched.append(quiz)
        return matched

    def get_personal_notifications_for_user(self, user: dict | None) -> list[dict]:
        """Return only notifications addressed to this user's own NPM (for both students & TAs)."""
        if not user:
            return []
        user_npm = normalize_npm(user.get("npm", ""))
        return [
            n
            for n in self.notifications
            if normalize_npm(n.get("recipientNpm", "")) == user_npm
        ]

    def get_sent_notifications_for_user(self, user: dict | None) -> list[dict]:
        """Return notifications dispatched by the logged-in TA (separate TA history tab)."""
        if not user or not is_asdos(user):
            return []
        return [n for n in self.notifications if n.get("senderName") == user.get("name")]

    def get_notifications_for_user(self, user: dict | None) -> list[dict]:
        """Alias for personal notifications addressed to the active user."""
        return self.get_personal_notifications_for_user(user)

    def mark_notification_read(self, notif_id: str) -> bool:
        """Mark a single notification as read."""
        target = next((n for n in self.notifications if n["id"] == notif_id), None)
        if not target:
            return False
        target["read"] = True
        self.save()
        return True

    def mark_all_read_for_npm(self, npm: str) -> int:
        """Mark all notifications for a student NPM as read."""
        changed = 0
        for notif in self.notifications:
            if notif.get("recipientNpm") == npm and not notif.get("read"):
                notif["read"] = True
                changed += 1
        if changed:
            self.save()
        return changed

    def upsert_class_roster(
        self,
        class_id: str,
        course: str,
        class_name: str,
        students: list[dict],
        source: str = "manual",
    ) -> dict:
        """Create or update a class roster in the store and persist to disk."""
        clean_students = []
        for s in students:
            if not (s.get("npm") and s.get("name")):
                continue
            clean_groups = [str(g).strip() for g in (s.get("groups") or []) if str(g).strip()]
            clean_students.append(
                Student(
                    npm=str(s["npm"]).strip(),
                    name=str(s["name"]).strip(),
                    username=str(s.get("username", "")).strip(),
                    groups=clean_groups,
                ).to_dict()
            )
        if not clean_students:
            raise ValueError("Daftar mahasiswa kosong — tidak ada baris valid untuk diimpor.")

        all_groups = sorted({g for s in clean_students for g in (s.get("groups") or []) if g})
        roster = ClassRoster(
            id=class_id,
            course=course.strip(),
            class_name=class_name.strip(),
            label=f"{course.strip()} — {class_name.strip()}" if class_name.strip() else course.strip(),
            students=[Student(**s) for s in clean_students],
            groups=all_groups,
        ).to_dict()
        roster["source"] = source
        self.class_rosters[class_id] = roster
        self.save()
        return roster

    def import_roster_from_csv(
        self,
        csv_text: str,
        class_id: str,
        course: str,
        class_name: str,
    ) -> dict:
        """Parse an exported SCELE/EMAS CSV roster and register/update a class."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        students: list[dict] = []

        for row in reader:
            normalized = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            npm = (
                normalized.get("npm")
                or normalized.get("id number")
                or normalized.get("idnumber")
                or normalized.get("nim")
                or ""
            )
            name = (
                normalized.get("name")
                or normalized.get("nama")
                or normalized.get("full name")
                or normalized.get("fullname")
                or " ".join(
                    p for p in [normalized.get("first name", ""), normalized.get("last name", "")] if p
                ).strip()
            )
            username = normalized.get("username") or (
                (normalized.get("email address") or normalized.get("email") or "").split("@")[0]
            )
            if not username and name:
                username = ".".join(name.lower().split()[:2])

            raw_groups = normalized.get("groups") or normalized.get("group") or normalized.get("grup") or ""
            parsed_groups = [
                g.strip()
                for g in raw_groups.replace(";", ",").split(",")
                if g.strip()
            ]

            if npm and name:
                students.append({
                    "npm": npm,
                    "name": name,
                    "username": username,
                    "groups": parsed_groups,
                })

        return self.upsert_class_roster(
            class_id=class_id,
            course=course,
            class_name=class_name,
            students=students,
            source="csv",
        )
    def create_location_report(
        self,
        user: dict,
        item_name: str,
        found_cubby: str,
        suggested_cubby: str,
        note: str = "",
        target_type: str = "manual",
        target_id: str | None = None,
    ) -> dict:
        """Create a misplaced-file report submitted by any logged-in user for TA review."""
        valid_cubbies = set(get_all_cubby_ids())
        found = found_cubby.strip().upper()
        suggested = suggested_cubby.strip().upper()
        cleaned_name = item_name.strip()

        if not cleaned_name:
            raise ValueError("Nama berkas atau kuis wajib diisi.")
        if found not in valid_cubbies:
            raise ValueError(f"Lokasi ditemukan '{found}' tidak valid (pilih A1-E3).")
        if suggested not in valid_cubbies:
            raise ValueError(f"Usulan lokasi '{suggested}' tidak valid (pilih A1-E3).")

        report = LocationReport(
            id=f"rep-{int(time.time() * 1000)}",
            target_type=target_type if target_type in {"envelope", "quiz", "manual"} else "manual",
            target_id=target_id or None,
            item_name=cleaned_name,
            found_cubby=found,
            suggested_cubby=suggested,
            note=note.strip(),
            reporter_name=user.get("name", "Pengguna"),
            reporter_npm=user.get("npm", ""),
            status="pending",
            date_added=_format_now(),
        ).to_dict()

        self.location_reports.insert(0, report)
        self.save()
        return report

    def get_location_reports_for_user(self, user: dict | None) -> list[dict]:
        """Return all reports for Asdos, or only self-submitted reports for Mahasiswa."""
        if not user:
            return []
        if is_asdos(user):
            return copy.deepcopy(self.location_reports)
        user_npm = normalize_npm(user.get("npm", ""))
        return [
            copy.deepcopy(r)
            for r in self.location_reports
            if normalize_npm(r.get("reporterNpm", "")) == user_npm
        ]

    def review_location_report(
        self,
        report_id: str,
        ta_user: dict,
        action: str,
        approved_cubby: str | None = None,
    ) -> dict | None:
        """Approve (and officially update location) or reject a misplaced-file report (Asdos only)."""
        target = next((r for r in self.location_reports if r["id"] == report_id), None)
        if not target:
            return None

        act = action.strip().lower()
        if act not in {"approve", "reject"}:
            raise ValueError("Aksi tinjauan tidak valid.")

        if act == "approve":
            final_cubby = (approved_cubby or target.get("suggestedCubby") or "").strip().upper()
            if final_cubby not in get_all_cubby_ids():
                raise ValueError(f"Loker tujuan '{final_cubby}' tidak valid (pilih A1-E3).")

            # Perbarui lokasi resmi berkas jika terhubung ke amplop atau kertas lepas
            if target.get("targetType") == "envelope" and target.get("targetId"):
                for env in self.envelopes:
                    if env["id"] == target["targetId"]:
                        env["cubby"] = final_cubby
                for quiz in self.quizzes:
                    if quiz.get("envelopeId") == target["targetId"]:
                        quiz["cubby"] = final_cubby
            elif target.get("targetType") == "quiz" and target.get("targetId"):
                for quiz in self.quizzes:
                    if quiz["id"] == target["targetId"]:
                        quiz["cubby"] = final_cubby

            target["status"] = "approved"
            target["finalCubby"] = final_cubby
        else:
            target["status"] = "rejected"

        target["reviewedBy"] = ta_user.get("name", "Asdos")
        target["reviewedAt"] = _format_now()
        self.save()
        return target