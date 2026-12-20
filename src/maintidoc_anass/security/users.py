"""Utilisateurs, mots de passe haches (argon2) et roles -> groupes d'acces.

Les groupes d'acces ne viennent JAMAIS de la requete : ils sont deduits du
role de l'utilisateur authentifie (voir groups_for).
"""
from __future__ import annotations

import argparse
import getpass
import os
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from maintidoc_anass.security import audit_log

ROLE_GROUPS: dict[str, list[str]] = {
    "technicien": ["technicien"],
    "responsable": ["technicien", "responsable"],
}
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
MIN_PASSWORD = 10
MAX_PASSWORD = 128
MAX_FAILED = 5
LOCK_SECONDS = 300

_ph = PasswordHasher()
_dummy_hash: str | None = None


@dataclass(frozen=True)
class User:
    username: str
    role: str

    @property
    def groups(self) -> list[str]:
        return groups_for(self.role)


def db_path() -> Path:
    return Path(os.environ.get("MAINTIDOC_USERS_DB", "data/users.db"))


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute(
        """CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('technicien','responsable')),
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until REAL NOT NULL DEFAULT 0,
            created_at REAL NOT NULL
        )"""
    )
    return con


def groups_for(role: str) -> list[str]:
    if role not in ROLE_GROUPS:
        raise PermissionError(f"Role inconnu : {role!r}")
    return list(ROLE_GROUPS[role])


def _norm(username: str) -> str:
    return (username or "").strip().lower()


def _check_password(password: str) -> None:
    if not isinstance(password, str) or not (MIN_PASSWORD <= len(password) <= MAX_PASSWORD):
        raise ValueError(f"Mot de passe : entre {MIN_PASSWORD} et {MAX_PASSWORD} caracteres.")


def _verify(hash_: str, password: str) -> bool:
    try:
        return _ph.verify(hash_, password)
    except (VerificationError, InvalidHashError):
        return False


def create_user(username: str, password: str, role: str) -> User:
    username = _norm(username)
    if not USERNAME_RE.match(username):
        raise ValueError("Nom d'utilisateur : 3 a 32 caracteres (a-z, 0-9, _ . -).")
    if role not in ROLE_GROUPS:
        raise ValueError(f"Role invalide. Valeurs : {sorted(ROLE_GROUPS)}")
    _check_password(password)
    try:
        with closing(_connect()) as con, con:
            con.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?,?,?)",
                (username, _ph.hash(password), role, time.time()),
            )
    except sqlite3.IntegrityError:
        raise ValueError("Cet utilisateur existe deja.") from None
    return User(username, role)


def set_password(username: str, password: str) -> None:
    username = _norm(username)
    _check_password(password)
    with closing(_connect()) as con, con:
        cur = con.execute(
            "UPDATE users SET password_hash=?, failed_attempts=0, locked_until=0 WHERE username=?",
            (_ph.hash(password), username),
        )
        if cur.rowcount == 0:
            raise ValueError("Utilisateur inconnu.")


def get_user(username: str) -> User | None:
    """Relit le role en base (source de verite cote serveur)."""
    with closing(_connect()) as con:
        row = con.execute("SELECT username, role FROM users WHERE username=?", (_norm(username),)).fetchone()
    return User(row["username"], row["role"]) if row else None


def authenticate(username: str, password: str) -> User | None:
    """Renvoie l'utilisateur ou None. Ne dit jamais pourquoi (anti-enumeration)."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _ph.hash("mot-de-passe-factice-pour-timing")
    username = _norm(username)
    password = password if isinstance(password, str) else ""
    password = password[:MAX_PASSWORD]
    now = time.time()
    with closing(_connect()) as con, con:
        row = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if row is None or row["locked_until"] > now:
            _verify(_dummy_hash, password)  # meme duree de calcul
            audit_log.event("connexion_refusee", user=username, reason="inconnu_ou_verrouille")
            return None
        if not _verify(row["password_hash"], password):
            fails = row["failed_attempts"] + 1
            locked_until = 0.0
            if fails >= MAX_FAILED:
                fails, locked_until = 0, now + LOCK_SECONDS
                audit_log.event("compte_verrouille", user=username)
            con.execute(
                "UPDATE users SET failed_attempts=?, locked_until=? WHERE username=?",
                (fails, locked_until, username),
            )
            audit_log.event("connexion_refusee", user=username, reason="mot_de_passe")
            return None
        new_hash = row["password_hash"]
        if _ph.check_needs_rehash(new_hash):
            new_hash = _ph.hash(password)
        con.execute(
            "UPDATE users SET failed_attempts=0, locked_until=0, password_hash=? WHERE username=?",
            (new_hash, username),
        )
        audit_log.event("connexion_reussie", user=username)
        return User(row["username"], row["role"])


def list_users() -> list[tuple[str, str]]:
    with closing(_connect()) as con:
        return [(r["username"], r["role"]) for r in con.execute("SELECT username, role FROM users ORDER BY username")]


def _cli() -> None:
    p = argparse.ArgumentParser(description="Gestion des utilisateurs MaintiDoc")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("username")
    c.add_argument("--role", required=True, choices=sorted(ROLE_GROUPS))
    s = sub.add_parser("passwd")
    s.add_argument("username")
    sub.add_parser("list")
    args = p.parse_args()

    if args.cmd == "list":
        for name, role in list_users():
            print(f"{name:20s} {role}")
        return
    pw = getpass.getpass("Mot de passe : ")
    if pw != getpass.getpass("Confirmer : "):
        raise SystemExit("Les mots de passe different.")
    if args.cmd == "create":
        u = create_user(args.username, pw, args.role)
        print(f"Utilisateur cree : {u.username} ({u.role}) -> groupes {u.groups}")
    else:
        set_password(args.username, pw)
        print("Mot de passe mis a jour.")


if __name__ == "__main__":
    _cli()