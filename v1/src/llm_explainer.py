import requests


DEFAULT_LLM_SETTINGS = {
    "enabled": True,
    "provider": "ollama",
    "url": "http://localhost:11434",
    "model": "llama3.2:1b",
    "max_error_chars": 2500,
    "timeout_seconds": 180,
    "max_tokens": 150,
}


# Read LLM settings from config with simple defaults for Ollama
def get_llm_settings(settings):
    llm_settings = DEFAULT_LLM_SETTINGS.copy()
    config_llm = settings.get("llm", {})
    for key in llm_settings:
        if key in config_llm and config_llm[key] is not None:
            llm_settings[key] = config_llm[key]
    return llm_settings


# Keep only the most useful error lines so Ollama responds faster
def trim_error_lines(error_lines):
    if not error_lines:
        return ""

    important = []
    keywords = ("error", "exception", "traceback", "failed", "raise", "runtimeerror", "notfound")

    for line in error_lines:
        lower_line = str(line).lower()
        if any(word in lower_line for word in keywords):
            important.append(str(line).strip())

    if not important:
        important = [str(line).strip() for line in error_lines[-40:]]

    text = "\n".join(important[-40:])
    max_chars = DEFAULT_LLM_SETTINGS["max_error_chars"]
    if len(text) > max_chars:
        text = text[-max_chars:]
    return text


# Build a simple prompt from failed DAG result and error text
def build_failure_prompt(result):
    error_text = trim_error_lines(result.get("error_lines", []))
    prompt = f"""You are an Airflow and Google Cloud Composer expert.

A DAG run failed. Give a SHORT, SPECIFIC answer only.

Rules:
- Max 6 lines total
- Use exact error text from logs (exception type/message, file, line if present)
- Give only concrete fix steps (what file/bucket/config to change)
- No generic advice (do not say: review logs, use debugger, check settings, add retries, test in dev)

Format exactly:
Cause: <one line with exact error>
Fix:
- <action 1>
- <action 2 only if needed>

DAG: {result.get("dag_name")}
Task: {result.get("failed_task")}

Error logs:
{error_text}
"""
    return prompt


# Send prompt to Ollama running in Docker and return the model response text
def ask_ollama(prompt, llm_settings):
    url = llm_settings["url"].rstrip("/")
    model = llm_settings["model"]
    timeout_seconds = llm_settings.get("timeout_seconds", 180)
    max_tokens = llm_settings.get("max_tokens", 400)
    response = requests.post(
        f"{url}/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": 0.1,
            },
        },
        timeout=(10, timeout_seconds),
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Ollama error {response.status_code}: {response.text}")

    data = response.json()
    answer = data.get("response", "")
    if not answer:
        raise RuntimeError("Ollama returned an empty response.")
    return answer.strip()


# Get fix suggestion from LLM for a failed DAG (Ollama for now, others later)
def explain_failure(result, settings):
    llm_settings = get_llm_settings(settings)

    if not llm_settings.get("enabled", True):
        return None

    if result.get("status") != "FAILED":
        return None

    if not result.get("error_lines"):
        return "No error logs found, so LLM cannot suggest a fix."

    prompt = build_failure_prompt(result)
    provider = llm_settings.get("provider", "ollama")

    if provider == "ollama":
        return ask_ollama(prompt, llm_settings)

    return f"LLM provider '{provider}' is not supported yet. Use provider: ollama."
