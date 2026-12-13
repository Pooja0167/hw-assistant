"""CLI chat. The LLM (local, via Ollama) chooses tools; Python runs them."""
import json, os, sys, urllib.request
import tools

MODEL = os.environ.get("MODEL", "qwen2.5:3b")
URL = "http://localhost:11434/api/chat"
SYSTEM = """You answer questions about THIS laptop's hardware.
Rules:
- Always call a tool before stating any spec. Never guess.
- Use only values present in tool results.
- If a result has an error or a value is missing, say you don't know and explain why.
- For follow-ups like 'and the GPU?', use the chat history.
- If the question is not about this laptop's hardware, say you can't help with it.
Answer in short, plain language."""

SCHEMAS = [{"type": "function", "function": {
    "name": name, "description": desc,
    "parameters": {"type": "object", "properties": {}}}}
    for name, (_, desc) in tools.TOOLS.items()]

def ask_llm(messages):
    body = {"model": MODEL, "messages": messages, "tools": SCHEMAS,
            "stream": False, "options": {"temperature": 0}}
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["message"]

def answer(history, question, llm=ask_llm):
    history.append({"role": "user", "content": question})
    used = []
    for _ in range(4):  # limit, so it can never loop forever
        msg = llm(history)
        history.append(msg)
        calls = msg.get("tool_calls")
        if not calls:
            return msg.get("content", ""), used
        for call in calls:
            name = call["function"]["name"]
            if name in tools.TOOLS:  # arguments from the LLM are ignored
                result = tools.TOOLS[name][0]()
                used.append(name)
            else:
                result = {"error": "unknown tool"}
            history.append({"role": "tool", "tool_name": name,
                            "content": json.dumps(result)})
    return "I don't know. I could not finish checking this.", used

def main():
    tools.USE_SUDO = "--sudo" in sys.argv
    history = [{"role": "system", "content": SYSTEM}]
    print(f"Hardware assistant ({MODEL}, runs locally). Type 'exit' to quit.")
    while True:
        try:
            q = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in ("exit", "quit"):
            break
        if not q:
            continue
        size = len(history)
        try:
            text, used = answer(history, q)
        except OSError as e:
            del history[size:]
            print(f"Cannot reach Ollama ({e}). Is it running? Is the model pulled?")
            continue
        source = ", ".join(used) if used else "none - no new system check"
        print(f"Bot: {text}\n[checked: {source}]")
        if used and "microsoft" in os.uname().release.lower():
            print("[note: running in WSL, values describe the virtual machine, "
                  "not necessarily the physical laptop]")

if __name__ == "__main__":
    main()
