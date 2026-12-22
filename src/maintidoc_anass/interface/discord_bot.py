"""Bot Discord de MaintiDoc : messages prives du proprietaire uniquement."""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import asyncio
import logging
import os
import threading
import uuid

import discord
from langgraph.types import Command

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.interface.i18n import UI, WELCOME
from maintidoc_anass.interface.telegram_bot import EQUIPMENT_ANSWERS, decorate
from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.security import audit_log, users

log = logging.getLogger("maintidoc.discord")

MAX_MESSAGE = 1900  # limite Discord : 2000 caracteres


class MaintiBot(discord.Client):
    def __init__(self, owner_id: int, owner_user: str):
        # le contenu des messages prives est lisible sans intention privilegiee
        super().__init__(intents=discord.Intents.default())
        self.owner_id = owner_id
        self.owner_user = owner_user
        self.graph = graph_module.build_graph()
        self.lock = asyncio.Lock()  # un seul calcul a la fois
        self.session = {"thread": None, "pending": None, "lang": "fr"}

    async def on_ready(self) -> None:
        print(f"Bot Discord connecté : {self.user}. Écrivez-lui en message privé.")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or not isinstance(message.channel, discord.DMChannel):
            return
        if message.author.id != self.owner_id:
            audit_log.event("discord_refuse", user=f"dc{message.author.id}")
            await message.channel.send(UI["fr"]["denied"])
            return
        text = message.content.strip()
        if not text:
            await message.channel.send("Pour le moment, je lis seulement le texte. / Text only for now.")
            return
        if text.lower() in {"!start", "!help"}:
            await message.channel.send(WELCOME.replace("/new", "!new"))
            return
        if text.lower() == "!new":
            self.session = {"thread": None, "pending": None, "lang": "fr"}
            await message.channel.send(UI["fr"]["new_conv"])
            return

        user = users.get_user(self.owner_user)  # droits relus en base a chaque message
        if user is None:
            await message.channel.send(UI["fr"]["denied"])
            return
        async with self.lock:
            audit_log.event("question", user=user.username, count=len(text))
            if self.session["pending"]:  # reponse a une clarification ou a une validation
                payload = Command(resume=text)
            else:
                self.session.update(thread=uuid.uuid4().hex, lang=detect_lang(text))
                payload = {"question": text, "groups": user.groups, "image_path": None,
                           "user": user.username}
            await self.advance(message.channel, payload)

    async def advance(self, channel, payload) -> None:
        """Fait avancer le graphe et envoie le resultat. Appele avec self.lock pris."""
        config = {"configurable": {"thread_id": self.session["thread"]}}
        async with channel.typing():
            result = await asyncio.to_thread(graph_module.safe_invoke, self.graph, payload, config)
        t = UI[self.session["lang"]]
        view = None
        if "__interrupt__" in result:
            info = result["__interrupt__"][0].value
            self.session["pending"] = info["type"]
            if info["type"] == "clarification":
                text = "🤔 " + info["question"]
                view = self.buttons([(t["tg_san"], "SAN-LAB-2000"), (t["tg_ups"], "UPS-LAB-3000")])
            else:
                d = info["ticket"]
                text = (
                    f"🎫 {t['draft_title']} · {d['equipment_id']}\n\n"
                    f"{t['title']} : {d['title']}\n\n{t['description']} : {d['description']}\n\n"
                    f"{t['sources']} : {' ; '.join(d['sources']) or '-'}\n\n"
                    f"{t['validate_q']}"
                )
                view = self.buttons([(t["btn_yes"], "oui"), (t["btn_no"], "non")])
        else:
            self.session["pending"] = None
            text = decorate(result["final_answer"])
        chunks = [text[i:i + MAX_MESSAGE] for i in range(0, len(text), MAX_MESSAGE)] or ["-"]
        for chunk in chunks[:-1]:
            await channel.send(chunk)
        if view:
            await channel.send(chunks[-1], view=view)
        else:
            await channel.send(chunks[-1])

    def buttons(self, choices: list[tuple[str, str]]) -> discord.ui.View:
        """Boutons lies a la question en cours : un ancien bouton n'a plus aucun effet."""
        view = discord.ui.View(timeout=600)
        thread = self.session["thread"]
        pending = self.session["pending"]
        for label, answer in choices:
            button = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary if answer not in EQUIPMENT_ANSWERS | {"oui"}
                else discord.ButtonStyle.primary,
            )

            async def callback(interaction: discord.Interaction, answer=answer):
                if interaction.user.id != self.owner_id:
                    return
                await interaction.response.edit_message(view=None)  # anti double-clic
                async with self.lock:
                    if self.session["thread"] != thread or self.session["pending"] != pending:
                        return
                    self.session["pending"] = None
                    await interaction.channel.send(f"➡️ {answer}")
                    await self.advance(interaction.channel, Command(resume=answer))

            button.callback = callback
            view.add_item(button)
        return view


def start_in_thread() -> bool:
    """Lance le bot a cote du reste. Renvoie False s'il n'est pas configure dans .env."""
    token = os.environ.get("DISCORD_BOT_TOKEN")
    owner = os.environ.get("DISCORD_OWNER_ID", "").strip()
    if not token or not owner.isdigit():
        print("Bot Discord non lancé : DISCORD_BOT_TOKEN et DISCORD_OWNER_ID requis dans .env")
        return False
    owner_user = os.environ.get("DISCORD_OWNER_USER", "anass")

    async def runner() -> None:
        async with MaintiBot(int(owner), owner_user) as bot:
            await bot.start(token)

    def target() -> None:
        try:
            asyncio.run(runner())
        except discord.LoginFailure:
            log.error("Bot Discord : token refusé. Vérifiez DISCORD_BOT_TOKEN.")
        except Exception:
            log.exception("Bot Discord arrêté")

    threading.Thread(target=target, name="discord-bot", daemon=True).start()
    return True
