"""OpenAI-compatible transport for independent local evaluations."""

from contextlib import closing, contextmanager
import http.client
import ipaddress
import json
import os
from urllib.parse import urlsplit


class RunError(Exception):
    pass


def endpoint(base):
    url = urlsplit(base)
    if not url.hostname or url.username is not None or url.query or url.fragment:
        raise RunError("Expected a base URL without credentials, query or fragment")
    try:
        local = ipaddress.ip_address(url.hostname).is_loopback
    except ValueError:
        local = url.hostname == "localhost"
    if url.scheme != "https" and not (local and url.scheme == "http"):
        raise RunError("Use HTTPS or a loopback HTTP server")
    return url, local


@contextmanager
def standard(args, system=None):
    url, local = endpoint(args.base_url)
    if url.hostname == "ark.cn-beijing.volces.com" and url.path.startswith("/api/plan"):
        raise RunError("Use a standard inference endpoint for automated evaluation")
    key = os.environ.get(args.key_env) if args.key_env else None
    if args.key_env and not key:
        raise RunError("Missing API key environment variable")
    if not local and not args.allow_remote:
        raise RunError("Remote inference requires --allow-remote")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    client = (
        http.client.HTTPSConnection
        if url.scheme == "https"
        else http.client.HTTPConnection
    )
    messages = [dict(role="system", content=system)] if system else []

    def ask(text):
        messages.append(dict(role="user", content=text))
        body = dict(model=args.model, messages=messages, stream=False)
        if args.temperature is not None:
            body["temperature"] = args.temperature
        if args.effort:
            body["reasoning_effort"] = args.effort
        if args.max_tokens:
            body["max_tokens"] = args.max_tokens
        with closing(client(url.hostname, url.port, timeout=args.seconds)) as conn:
            conn.request(
                "POST",
                url.path.rstrip("/") + "/chat/completions",
                json.dumps(body, ensure_ascii=False).encode(),
                headers,
            )
            response = conn.getresponse()
            if response.status != 200:
                raise RunError(f"HTTP {response.status}")
            payload = json.loads(response.read(8 * 1024 * 1024))
        choices = payload.get("choices") or []
        if not choices:
            raise RunError("No completion returned")
        answer = choices[0]["message"].get("content")
        if not isinstance(answer, str) or not answer.strip():
            raise RunError("Empty or non-text completion")
        messages.append(dict(role="assistant", content=answer))
        usage = payload.get("usage") or {}
        return answer, {
            k: usage[k] for k in ("prompt_tokens", "completion_tokens") if k in usage
        }

    yield ask
