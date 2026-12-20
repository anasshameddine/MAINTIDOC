"""Auto-test de l'authentification, sur une base jetable."""
import os
from pathlib import Path

TEST_DB = Path("data/test_users.db")
TEST_DB.unlink(missing_ok=True)
os.environ["MAINTIDOC_USERS_DB"] = str(TEST_DB)

from maintidoc_anass.security import users  # noqa: E402

results: list[tuple[str, bool]] = []


def check(name: str, ok: bool) -> None:
    results.append((name, ok))
    print(("OK   " if ok else "ECHEC"), name)


def raises(fn, exc) -> bool:
    try:
        fn()
    except exc:
        return True
    return False


users.create_user("Marc", "motdepasse-solide-1", "technicien")
users.create_user("sara", "autre-mot-de-passe-2", "responsable")

check("connexion valide (nom normalise)", users.authenticate("MARC ", "motdepasse-solide-1") is not None)
check("mauvais mot de passe refuse", users.authenticate("marc", "faux-faux-faux") is None)
check("utilisateur inconnu refuse", users.authenticate("fantome", "motdepasse-solide-1") is None)
check("technicien -> ['technicien']", users.authenticate("marc", "motdepasse-solide-1").groups == ["technicien"])
check("responsable voit aussi 'responsable'", "responsable" in users.authenticate("sara", "autre-mot-de-passe-2").groups)
check("role inconnu -> PermissionError", raises(lambda: users.groups_for("admin"), PermissionError))
check("role invalide refuse", raises(lambda: users.create_user("bob", "motdepasse-solide-3", "admin"), ValueError))
check("mot de passe trop court refuse", raises(lambda: users.create_user("bob", "court", "technicien"), ValueError))
check("doublon refuse", raises(lambda: users.create_user("marc", "motdepasse-solide-1", "technicien"), ValueError))
check("nom invalide refuse", raises(lambda: users.create_user("a b;--", "motdepasse-solide-4", "technicien"), ValueError))

stored = users._connect().execute("SELECT password_hash FROM users WHERE username='marc'").fetchone()[0]
check("mot de passe jamais en clair (argon2)", stored.startswith("$argon2") and "motdepasse" not in stored)

for _ in range(users.MAX_FAILED):
    users.authenticate("sara", "faux-faux-faux")
check("compte verrouille apres 5 echecs (meme bon mot de passe)", users.authenticate("sara", "autre-mot-de-passe-2") is None)

users.set_password("sara", "nouveau-mot-de-passe-5")
check("changement de mot de passe leve le verrou", users.authenticate("sara", "nouveau-mot-de-passe-5") is not None)

ok = sum(r[1] for r in results)
print(f"\n{ok}/{len(results)} tests reussis")
raise SystemExit(0 if ok == len(results) else 1)