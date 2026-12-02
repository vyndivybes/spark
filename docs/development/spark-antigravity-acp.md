# Antigravity ACP in SPARK

SPARK ships an explicit command-line client for the installed Antigravity agent. It reuses the Google sign-in already available to agy. The command uses the included Antigravity quota, with a session setting that disables credit overages.

Run these commands from the SPARK repository in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\backend\spark_antigravity_acp.py --check
.\.venv\Scripts\python.exe .\backend\spark_antigravity_acp.py --prompt "Summarize the reliability risks of a local inference evidence journal."
```

Check opens an authenticated ACP v1 session without asking for a model response. Prompt opens a fresh session, selects Gemini 4 Hydrogen in plan mode with low thinking, and returns one text answer. Press Ctrl+C to stop the command. Each call has a 90-second deadline.

The client starts the installed agy executable with a sandbox and a temporary workspace. It supplies no SPARK files or MCP servers, declines ACP permission requests, and rejects agent requests for client-side tools. Prompt text goes to Antigravity. Use text you intend to share with that service.

The desktop voice provider and learned routing stay on their existing entry points. This client is invoked explicitly from the terminal.

Each prompt starts with an empty session. Include the actual question and any context in the quoted argument. PowerShell requires the full Python command for both options.

For questions about Ollama model monitoring, opt in to sending the relevant SPARK source excerpts with the prompt:

```powershell
.\.venv\Scripts\python.exe .\backend\spark_antigravity_acp.py --context ollama-monitoring --prompt "What evidence is needed to verify that SPARK detects an Ollama model revision change after restart?"
```

This preset sends selected functions for receipt storage, inventory, model monitoring, and provider health. The default prompt-only mode attaches no code.
