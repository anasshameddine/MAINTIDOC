"""Lance l'interface web ET le bot Telegram dans le meme processus (un seul acces a Qdrant)."""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

from maintidoc_anass.interface import app as web
from maintidoc_anass.interface import telegram_bot as telegram


def main() -> None:
    launch_kwargs = {"theme": web.THEME, "css": web.CSS} if web.THEME_IN_LAUNCH else {}
    web.demo.launch(
        server_name="127.0.0.1",
        auth=web.check_login,
        auth_message="MaintiDoc · connexion requise",
        prevent_thread_lock=True,  # l'interface tourne en arriere-plan
        **launch_kwargs,
    )
    telegram.main()  # bloque jusqu'a Ctrl+C


if __name__ == "__main__":
    main()