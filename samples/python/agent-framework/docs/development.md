# Offline development and packaging

Install from this directory into its own virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[dev]"
.\.venv\Scripts\python.exe -I -m pytest --import-mode=importlib
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pyright
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m build
```

Non-editable installation keeps the installed app independent of the working
directory. Reinstall after source changes before running the isolated tests.
The tests inject synthetic credentials and mock responses; external DNS/socket
access and both model SDK HTTP transports are blocked. Windows asyncio's
loopback plumbing is allowed. No paid/live validation is required.

`build` creates a source distribution and then a wheel from it. Check the wheel:

```powershell
.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps .\dist\webiq_agent_standalone_sample-0.1.0-py3-none-any.whl
.\.venv\Scripts\python.exe -I -m webiq_agent_sample --offline
.\.venv\Scripts\python.exe -I -m pytest --import-mode=importlib
.\.venv\Scripts\python.exe -I -c "from importlib.util import find_spec; assert find_spec('agent_framework_webiq') is None"
```

The distribution includes only this sample and its single Auto tool.
Microsoft Agent Framework, its model provider, and `webiq` are ordinary published
dependencies. No unpublished integration distribution or adjacent checkout is
needed. Use this sample's own virtual environment to keep its dependencies
separate from other examples.
