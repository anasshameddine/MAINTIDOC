"""Lance tout dans UN seul processus (Qdrant local) : interface web, serveur d'appel, bots Telegram et Discord.

MAINTIDOC_HOST : adresse d'ecoute du site. 127.0.0.1 par defaut (ce PC seulement) ;
0.0.0.0 dans le conteneur Docker, ou la publication du port decide qui peut entrer.
"""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import os
import signal
import threading

from maintidoc_anass.interface import app as web
from maintidoc_anass.interface import call_server
from maintidoc_anass.interface import discord_bot
from maintidoc_anass.interface import telegram_bot

HOST = os.environ.get("MAINTIDOC_HOST", "127.0.0.1")


def wait_for_stop() -> None:
    """Garde le site ouvert sans bot Telegram, jusqu'a Ctrl+C ou `docker stop`."""
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    try:
        while not stop.wait(1):
            pass
    except KeyboardInterrupt:
        pass


def main() -> None:
    launch_kwargs = {"theme": web.THEME, "css": web.CSS} if web.THEME_IN_LAUNCH else {}
    web.demo.launch(server_name=HOST, auth=web.check_login,
                    prevent_thread_lock=True, **launch_kwargs)
    call_server.start_in_thread()
    discord_bot.start_in_thread()
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_OWNER_ID"):
        telegram_bot.main()  # bloquant : Ctrl+C arrete tout
    else:
        print("Bot Telegram non lancé : TELEGRAM_BOT_TOKEN et TELEGRAM_OWNER_ID requis dans .env")
        wait_for_stop()


if __name__ == "__main__":
    main()
