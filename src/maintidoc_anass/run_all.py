"""Lance tout dans UN seul processus (Qdrant local) : interface web, serveur d'appel, bots Telegram et Discord."""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

from maintidoc_anass.interface import app as web
from maintidoc_anass.interface import call_server
from maintidoc_anass.interface import discord_bot
from maintidoc_anass.interface import telegram_bot


def main() -> None:
    launch_kwargs = {"theme": web.THEME, "css": web.CSS} if web.THEME_IN_LAUNCH else {}
    web.demo.launch(server_name="127.0.0.1", auth=web.check_login,
                    prevent_thread_lock=True, **launch_kwargs)
    call_server.start_in_thread()
    discord_bot.start_in_thread()
    telegram_bot.main()  # bloquant : Ctrl+C arrete tout


if __name__ == "__main__":
    main()