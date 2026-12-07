## Checks

The patch has no tests of its own. Check each file you changed compiles:

    python3 -m py_compile FILE...

and read the code that calls what you changed. Do not install anything:
after you finish, the setup builds Hermes with your patch from scratch
(`uv sync --frozen`) and runs its check against a loopback provider.
