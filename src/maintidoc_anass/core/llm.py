import ollama

DEFAULT_MODEL = "qwen2.5:3b"

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "citations": {"type": "array", "items": {"type": "string"}},
        "answer": {"type": "string"},
    },
    "required": ["citations", "answer"],
}


def chat(messages: list[dict], model: str = DEFAULT_MODEL, schema: dict | None = None,
         temperature: float = 0.0, num_ctx: int = 4096) -> str:
    response = ollama.chat(
        model=model,
        messages=messages,
        format=schema,
        options={"temperature": temperature, "num_ctx": num_ctx},
    )
    return response.message.content


def unload(model: str) -> None:
    """Libere la VRAM (utile avant de charger un autre modele)."""
    ollama.generate(model=model, prompt="", keep_alive=0)
