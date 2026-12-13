# Linux Hardware Q&A Assistant

## Run
1. Install Ollama (https://ollama.com/download), then `ollama pull qwen2.5:3b`
2. `python3 assistant.py` (no pip packages needed)
3. For RAM slot details: `sudo -v` then `python3 assistant.py --sudo`

Tests: `python3 -m unittest`

## Design
Question -> local LLM picks a tool -> Python runs a fixed read-only command ->
output parsed to JSON -> LLM writes the answer.

- **Safety:** allow-listed commands, no shell, LLM arguments are ignored.
- **Permissions:** the app runs as a normal user; only dmidecode uses sudo, opt-in.
- **Accuracy:** structured data, slot totals computed in Python, errors are passed
  to the model so it can say "I don't know"; each answer shows which tools ran.
- **Portability:** missing tools return a clear message instead of crashing.
- **Privacy:** local model; hardware data stays on the machine.

## Limitations
- The prompt reduces hallucination but cannot guarantee it.
- Small models may pick the wrong tool.
- Firmware may report a wrong RAM maximum; VMs and WSL show virtual hardware.
- Chat history grows without limit.
