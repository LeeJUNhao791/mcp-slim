# Contributing

Open an issue describing the behavior, expected result, OS and Python version.
Remove secrets and personal paths from catalogs, configs and protocol logs.
Discuss new transport or policy features before implementing them; this project
intentionally keeps a small stdlib-only runtime.

Use Python 3.11 or newer. No dependencies need installing:

```sh
python -m unittest discover -s tests -v
python -m compileall -q mcp_slim server.py examples/demo_server.py
git diff --check
```

Add a failing regression test before a behavioral fix. Tests must work on
Windows, Linux and macOS without a real backend checkout, credentials or network.
For new backend compatibility claims, include the server revision/version,
initialization and pagination evidence, and a direct-versus-wrapped tool result.
Static source review alone is not an integration result. Never commit live
credentials, private commands, actual customer catalogs or raw local logs.
