"""Single OpenAI-compatible chat-completions provider adapter; credentials stay server-side."""
from dataclasses import dataclass
import asyncio
import json

import httpx

from .contracts import ProviderTurn,ToolCall


class ProviderError(Exception):
    def __init__(self,code,retryable=False):
        self.code=code;self.retryable=retryable
        super().__init__(code)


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
        payload={'model':self.settings.agent_model_id,'messages':messages,'tools':tools,'tool_choice':'auto',
            'parallel_tool_calls':False,'max_tokens':self.settings.agent_max_output_tokens,
            'response_format':{'type':'json_object'}}
        async def send_bounded():
            timeout=max(0.1,timeout_seconds)
            async with self.client_factory(timeout=httpx.Timeout(timeout),trust_env=False) as client:
                async with client.stream('POST',url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json=payload) as response:
                    if response.status_code in (401,403): raise ProviderError('provider_authentication_failed',False)
                    if response.status_code==429: raise ProviderError('provider_rate_limited',True)
                    if response.status_code>=500: raise ProviderError('provider_server_error',True)
                    if response.status_code<200 or response.status_code>=300: raise ProviderError('provider_request_rejected',False)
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
