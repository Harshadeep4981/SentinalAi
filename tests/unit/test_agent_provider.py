"""Provider HTTP contract tests use a transport double and never contact a service."""
import httpx
import pytest
import asyncio
from pydantic import ValidationError

from backend.app.agent.contracts import ProviderTurn
from backend.app.agent.provider import OpenAICompatibleProvider,ProviderError
from backend.app.config import Settings


def configured():
    return Settings(_env_file=None,agent_provider='openai_compatible',agent_model_id='test-model',
        agent_base_url='https://provider.example/v1',agent_api_key='private-test-credential')


def test_provider_parses_tool_calls_and_keeps_credential_server_side():
    captured={}
    def handler(request):
        captured['authorization']=request.headers['authorization']
        captured['payload']=request.read().decode()
        return httpx.Response(200,json={'choices':[{'message':{'tool_calls':[{'id':'tc-1','type':'function',
            'function':{'name':'get_event','arguments':'{"event_id":"event-1"}'}}]}}],
            'usage':{'prompt_tokens':12,'completion_tokens':4}})
    settings=configured()
    provider=OpenAICompatibleProvider(settings,client_factory=lambda **kw:httpx.AsyncClient(transport=httpx.MockTransport(handler),**kw))
    turn=provider.request([{'role':'user','content':'test'}],[],2)
    assert isinstance(turn,ProviderTurn)
    assert turn.tool_calls[0].name=='get_event' and turn.input_tokens==12 and turn.output_tokens==4
    assert captured['authorization']=='Bearer private-test-credential'
    assert settings.agent_api_key.get_secret_value() not in repr(settings)


@pytest.mark.parametrize(('status','code'),[(401,'provider_authentication_failed'),(429,'provider_rate_limited'),(503,'provider_server_error')])
def test_provider_errors_are_typed_and_do_not_echo_response_bodies(status,code):
    provider=OpenAICompatibleProvider(configured(),client_factory=lambda **kw:httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _:httpx.Response(status,text='secret-like-body')),**kw))
    with pytest.raises(ProviderError) as captured:
        provider.request([],[],2)
    assert captured.value.code==code
    assert 'secret-like-body' not in str(captured.value)


def test_provider_enforces_absolute_deadline_and_streaming_response_bound():
    class SlowBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.sleep(.5);yield b'{}'
        async def aclose(self):return None
    slow=OpenAICompatibleProvider(configured(),client_factory=lambda **kw:httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _:httpx.Response(200,stream=SlowBody())),**kw))
    with pytest.raises(ProviderError) as timed:
        slow.request([],[],.1)
    assert timed.value.code=='provider_timeout'
    small=configured();small.agent_max_result_bytes=1024
    body=b'x'*2048
    large=OpenAICompatibleProvider(small,client_factory=lambda **kw:httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _:httpx.Response(200,content=body)),**kw))
    with pytest.raises(ProviderError) as oversized:
        large.request([],[],1)
    assert oversized.value.code=='provider_response_too_large'


def test_provider_url_rejects_embedded_credentials_and_query_secrets():
    with pytest.raises(ValidationError):
        Settings(_env_file=None,agent_provider='openai_compatible',agent_model_id='model',
            agent_base_url='https://name:secret@provider.example/v1?key=secret',agent_api_key='private')
