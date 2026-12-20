"""One durable-job worker. SQLite is the queue; the worker never holds its write lock during inference."""
from threading import Event,Thread
import json
import logging

from .provider import OpenAICompatibleProvider
from .runner import InvestigationRunner
from ..store import canonical

logger=logging.getLogger('uvicorn.error')


class AgentManager:
    def __init__(self,store,settings):
        self.store=store;self.settings=settings;self.provider=OpenAICompatibleProvider(settings)
        self.stop_event=Event();self.thread=None;self.volatile_errors={}

    def start(self):
        if self.thread and self.thread.is_alive(): return
        recovered=self.store.recover_investigations()
        if recovered: logger.info(json.dumps({'event':'agent_jobs_recovered','count':recovered}))
        self.thread=Thread(target=self._run,name='sentinel-investigation',daemon=True)
        self.thread.start()

    def _run(self):
        while not self.stop_event.is_set():
            job=None
            try:
                job=self.store.claim_investigation()
                if job is None:
                    self.stop_event.wait(.25)
                    continue
                runner=InvestigationRunner(self.store,self.settings,self.provider,self.stop_event)
                outcome=runner.run({**job,'input':json.loads(job['input_json'])})
                self.store.complete_investigation(job['job_id'],outcome.state,outcome.result,outcome.origin,
                    outcome.provider_id,outcome.model_id,outcome.usage,outcome.assistant_text,outcome.context_update)
                self.volatile_errors.pop(job['job_id'],None)
            except Exception as exc:
                self.volatile_errors[job['job_id'] if job else 'worker']=type(exc).__name__
                detail='database_busy' if isinstance(exc,Exception) and ('locked' in str(exc).lower() or 'busy' in str(exc).lower()) else 'infrastructure_error'
                logger.error(json.dumps({'event':'investigation_worker_failed','exception_type':type(exc).__name__,'category':detail}))
                if job:
                    try:
                        self.store.add_agent_trace(job['job_id'],'validation','worker',{},'Worker encountered an infrastructure failure.','error',0,{},'worker_infrastructure_error')
                        self.store.retry_or_fail_investigation(job['job_id'])
                    except Exception as trace_exc:
                        logger.error(json.dumps({'event':'investigation_trace_persist_failed','exception_type':type(trace_exc).__name__}))
                self.stop_event.wait(.25)

    def shutdown(self):
        self.stop_event.set()
        if self.thread: self.thread.join(timeout=self.settings.agent_budget_seconds+2)

    def status(self):
        status=self.provider.status()
        return {'provider_id':status.provider_id,'configured':status.configured,'model_id':status.model_id,
            'availability':'configured_unverified' if status.configured else 'unavailable',
            'reason':status.reason,'worker_active':bool(self.thread and self.thread.is_alive()),
            'limits':{'max_tool_executions':self.settings.agent_max_tool_calls,'total_budget_seconds':self.settings.agent_budget_seconds,
                'max_model_requests_including_retries':self.settings.agent_max_model_requests,
                'max_output_tokens':self.settings.agent_max_output_tokens,'max_pending_jobs':self.settings.max_pending_investigations}}
