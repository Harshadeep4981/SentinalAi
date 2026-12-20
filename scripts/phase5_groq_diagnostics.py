"""Three bounded Groq probes; never prints credentials, endpoint, prompts or model text."""
import json
from pathlib import Path
import re
import sys
from time import perf_counter

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.config import Settings


def safe_category(response: httpx.Response) -> str:
    try:
        body = response.json()
        error = body.get('error', {}) if isinstance(body, dict) else {}
        code = str(error.get('code') or '').lower()
        kind = str(error.get('type') or '').lower()
        message = str(error.get('message') or '').lower()
    except (ValueError, TypeError):
        return 'unparseable_error_body'
    text = ' '.join((code, kind, message))
    if response.status_code in (401, 403): return 'authentication_rejected'
    if response.status_code == 429: return 'rate_limited'
    if 'model' in text and any(x in text for x in ('not found', 'does not exist', 'access')): return 'model_unavailable_or_unauthorized'
    if 'response_format' in text or 'json_object' in text: return 'structured_output_parameter_rejected'
    if 'parallel_tool_calls' in text: return 'parallel_tool_call_parameter_rejected'
    if 'tool_choice' in text: return 'tool_choice_rejected'
    if 'tool' in text and any(x in text for x in ('schema', 'function', 'unsupported')): return 'tool_schema_or_support_rejected'
    if 'token' in text and any(x in text for x in ('limit', 'maximum', 'length')): return 'token_limit_rejected'
    if any(x in text for x in ('unsupported parameter', 'unknown parameter', 'extra fields not permitted')): return 'unsupported_parameter'
    return 'provider_http_error'


def safe_error_fields(response: httpx.Response) -> tuple[str, str]:
    try:
        error = response.json().get('error', {})
        values = [str(error.get(key) or '').lower() for key in ('type', 'code')]
    except (ValueError, TypeError, AttributeError):
        return 'unknown', 'unknown'
    return tuple(value if re.fullmatch(r'[a-z0-9_-]{1,48}', value) else 'other' for value in values)


def run_probe(client, url, headers, label, payload):
    started = perf_counter()
    try:
        response = client.post(url, headers=headers, json=payload)
        elapsed = perf_counter() - started
        if not 200 <= response.status_code < 300:
            error_type, error_code = safe_error_fields(response)
            print(f'{label}: http_status={response.status_code} category={safe_category(response)} '
                  f'error_type={error_type} error_code={error_code} latency_seconds={elapsed:.3f}')
            return False
        data = response.json()
        message = data['choices'][0]['message']
        calls = message.get('tool_calls') or []
        usage = data.get('usage') or {}
        valid_json = None
        if message.get('content'):
            try:
                json.loads(message['content'])
                valid_json = True
            except (ValueError, TypeError):
                valid_json = False
        print(f'{label}: http_status={response.status_code} category=ok latency_seconds={elapsed:.3f} '
              f'tool_call_count={len(calls)} json_object_valid={valid_json} '
              f'input_tokens={usage.get("prompt_tokens")} output_tokens={usage.get("completion_tokens")}')
        return True
    except httpx.TimeoutException:
        print(f'{label}: http_status=none category=timeout latency_seconds={perf_counter()-started:.3f}')
    except httpx.NetworkError as exc:
        print(f'{label}: http_status=none category=network_{type(exc).__name__} latency_seconds={perf_counter()-started:.3f}')
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        print(f'{label}: http_status=none category=client_or_response_{type(exc).__name__} latency_seconds={perf_counter()-started:.3f}')
    return False


def main() -> int:
    settings = Settings()
    if not settings.agent_provider_configured:
        print('configured=false')
        return 2
    base = settings.agent_base_url.rstrip('/')
    url = base if base.endswith('/chat/completions') else base + '/chat/completions'
    headers = {'Authorization': 'Bearer ' + settings.agent_api_key.get_secret_value(), 'Content-Type': 'application/json'}
    model = settings.agent_model_id
    with httpx.Client(timeout=httpx.Timeout(10), trust_env=False) as client:
        chat = {'model': model, 'messages': [{'role': 'user', 'content': 'Reply with the word ready.'}], 'max_tokens': 64}
        chat_ok = run_probe(client, url, headers, 'chat_completion', chat)
        tool = {'model': model, 'messages': [{'role': 'user', 'content': 'Call the provided function now.'}],
            'max_tokens': 96, 'parallel_tool_calls': False,
            'tools': [{'type': 'function', 'function': {'name': 'get_visit_count', 'description': 'Return a visit count.',
                'parameters': {'type': 'object', 'properties': {}, 'required': [], 'additionalProperties': False}}}],
            'tool_choice': {'type': 'function', 'function': {'name': 'get_visit_count'}}}
        tool_ok = run_probe(client, url, headers, 'tool_call', tool)
        structured = {'model': model, 'messages': [{'role': 'user', 'content': 'Return a JSON object with ready set to true.'}],
            'max_tokens': 512, 'response_format': {'type': 'json_object'}}
        json_ok = run_probe(client, url, headers, 'json_object', structured)
        combined = {**tool, 'response_format': {'type': 'json_object'}}
        combined_ok = run_probe(client, url, headers, 'tools_plus_json_object', combined)
    print(f'probe_summary chat={chat_ok} tool={tool_ok} json_object={json_ok} tools_plus_json_object={combined_ok}')
    return 0 if chat_ok and tool_ok and json_ok and combined_ok else 3


if __name__ == '__main__':
    raise SystemExit(main())
