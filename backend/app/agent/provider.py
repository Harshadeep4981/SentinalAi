"""Single OpenAI-compatible chat-completions provider adapter; credentials stay server-side."""
from dataclasses import dataclass
import asyncio
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from .contracts import ProviderTurn,ToolCall


class ProviderError(Exception):
    def __init__(self,code,retryable=False,http_status=None,provider_code=None,provider_detail=None,retry_after_seconds=None):
        self.code=code;self.retryable=retryable;self.http_status=http_status
        self.provider_code=provider_code;self.provider_detail=provider_detail
        self.retry_after_seconds=retry_after_seconds
        super().__init__(code)


def retry_after_seconds(value):
    """Parse RFC Retry-After delta seconds or HTTP date without retaining raw headers."""
    if not value:
        return None
    try:
        return max(0.0,float(value.strip()))
    except (ValueError,AttributeError):
        try:
            target=parsedate_to_datetime(value)
            if target.tzinfo is None:
                target=target.replace(tzinfo=timezone.utc)
            return max(0.0,(target-datetime.now(timezone.utc)).total_seconds())
        except (TypeError,ValueError,OverflowError):
            return None


@dataclass(frozen=True)
class ProviderStatus:
    provider_id:str
    configured:bool
    model_id:str|None
    reason:str


class OpenAICompatibleProvider:
    provider_id='openai_compatible'

    def __init__(self,settings,client_factory=httpx.AsyncClient):
        self.settings=settings
        self.client_factory=client_factory

    def status(self):
        configured=self.settings.agent_provider_configured
        if not self.settings.agent_enabled:
            return ProviderStatus(self.provider_id,False,self.settings.agent_model_id,'disabled_by_configuration')
        missing=[]
        if not self.settings.agent_provider: missing.append('provider')
        if not self.settings.agent_model_id: missing.append('model')
        if not self.settings.agent_base_url: missing.append('base_url')
        if not self.settings.agent_api_key: missing.append('credentials')
        return ProviderStatus(self.provider_id,configured,self.settings.agent_model_id,
            'available_configuration' if configured else 'missing_'+','.join(missing))

    def request(self,messages,tools,timeout_seconds):
        status=self.status()
        if not status.configured: raise ProviderError('provider_unconfigured',False)
        base=self.settings.agent_base_url.rstrip('/')
        if not base.endswith('/chat/completions'):
            url=base+'/chat/completions'
        else: url=base
        key=self.settings.agent_api_key.get_secret_value()
        payload={'model':self.settings.agent_model_id,'messages':messages,
            'max_tokens':self.settings.agent_max_output_tokens}
        if (self.settings.agent_base_url.lower().startswith('https://api.groq.com/')
                and self.settings.agent_model_id.lower().startswith('openai/gpt-oss-')):
            # GPT-OSS otherwise returns reasoning metadata that cannot be safely retained in
            # tool-call history. Disabling it avoids storing or replaying chain-of-thought.
            payload['include_reasoning']=False
            payload['reasoning_effort']='low'
            payload['temperature']=0.2
        if tools is None:
            # Tool-free final drafting can use JSON in the prompt and strict Pydantic validation.
            pass
        elif tools:
            # Groq GPT-OSS rejects combining tool selection with constrained JSON mode.
            # The runner makes a separate final request without tools after tools execute.
            payload.update(tools=tools,tool_choice='auto',parallel_tool_calls=False)
        else:
            payload['response_format']={'type':'json_object'}
        async def send_bounded():
            timeout=max(0.1,timeout_seconds)
            async with self.client_factory(timeout=httpx.Timeout(timeout),trust_env=False) as client:
                async with client.stream('POST',url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json=payload) as response:
                    if response.status_code in (401,403): raise ProviderError('provider_authentication_failed',False)
                    if response.status_code==429:
                        raise ProviderError('provider_rate_limited',True,http_status=429,
                            retry_after_seconds=retry_after_seconds(response.headers.get('Retry-After')))
                    if response.status_code>=500: raise ProviderError('provider_server_error',True)
                    if response.status_code<200 or response.status_code>=300:
                        provider_code=None;provider_detail=None
                        if response.status_code==400:
                            error_body=bytearray()
                            async for chunk in response.aiter_bytes():
                                error_body.extend(chunk)
                                if len(error_body)>4096: break
                            try:
                                error=json.loads(error_body).get('error',{})
                                candidate=error.get('code')
                                failed=error.get('failed_generation')
                                reason=str((failed.get('reason') if isinstance(failed,dict) else failed) or '').lower()
                                if 'arguments' in reason and 'json' in reason: provider_detail='tool_arguments_invalid_json'
                                elif 'tool name' in reason and ('unknown' in reason or 'available' in reason): provider_detail='tool_name_invalid'
                                elif 'tool call id' in reason: provider_detail='tool_call_id_invalid'
                                elif 'tool' in reason: provider_detail='tool_generation_failed'
                                diagnostic=json.dumps(error).lower()
                                if not candidate and ('tool_use_failed' in diagnostic or 'tool use failed' in diagnostic):
                                    candidate='tool_use_failed'
                                if provider_detail is None:
                                    if 'arguments are not valid json' in diagnostic: provider_detail='tool_arguments_invalid_json'
                                    elif 'tool call id' in diagnostic: provider_detail='tool_call_id_invalid'
                                    elif 'tool' in diagnostic and ('failed' in diagnostic or 'invalid' in diagnostic):
                                        provider_detail='tool_generation_failed'
                            except (ValueError,AttributeError,TypeError):
                                candidate=None
                            if isinstance(candidate,str) and len(candidate)<=64 and candidate.replace('_','').replace('-','').isalnum():
                                provider_code=candidate.lower()
                        retryable=provider_code=='tool_use_failed' and provider_detail=='tool_arguments_invalid_json'
                        raise ProviderError('provider_request_rejected',retryable,response.status_code,provider_code,provider_detail)
                    body=bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body)>self.settings.agent_max_result_bytes:
                            raise ProviderError('provider_response_too_large',False)
                    return bytes(body)
        try:
            content=asyncio.run(asyncio.wait_for(send_bounded(),timeout=max(.1,timeout_seconds)))
        except TimeoutError as exc:
            raise ProviderError('provider_timeout',True) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError('provider_timeout',True) from exc
        except httpx.NetworkError as exc:
            raise ProviderError('provider_unavailable',True) from exc
        except httpx.HTTPError as exc:
            raise ProviderError('provider_transport_error',False) from exc
        try:
            data=json.loads(content); choice=data['choices'][0]['message']
            calls=[]
            for call in choice.get('tool_calls') or []:
                function=call['function']
                args=function['arguments']
                if not isinstance(args,str): args=json.dumps(args,separators=(',',':'))
                calls.append(ToolCall(call_id=call['id'],name=function['name'],arguments_json=args))
            content=choice.get('content')
            final=None
            if content is not None:
                if not isinstance(content,str): raise ValueError('non_string_content')
                final=content
            if not calls and final is None: raise ValueError('empty_model_turn')
            usage=data.get('usage') or {}
            return ProviderTurn(tool_calls=calls,final_json=final,input_tokens=usage.get('prompt_tokens'),output_tokens=usage.get('completion_tokens'))
        except (ValueError,KeyError,IndexError,TypeError) as exc:
            raise ProviderError('malformed_provider_response',False) from exc
