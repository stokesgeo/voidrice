"""agents-md: the owner's instructions for every harness, ~/.agents/AGENTS.md,
in each new Hermes session's system prompt. Hermes reads AGENTS.md only per
project; a plugin's system prompt section is its documented way to add standing
guidance. vertrice-hermes-setup links this folder into ~/.hermes/plugins and
enables it."""
from pathlib import Path

LIMIT = 4000  # Hermes's cap on one plugin section; a longer section is dropped


def agents_md(_info):
    try:
        text = (Path.home() / '.agents/AGENTS.md').read_text().strip()
    except OSError:
        return ''
    if len(text) > LIMIT:
        cut = '\n\n(Cut here: read ~/.agents/AGENTS.md for the rest.)'
        text = text[:LIMIT - len(cut)] + cut
    return text


def register(ctx):
    ctx.register_system_prompt_section('agents-md', agents_md, max_chars=LIMIT)
