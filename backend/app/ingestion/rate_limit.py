"""Bound unauthenticated API request rates in the single-process demo deployment."""
import math
import threading
import time

from starlette.responses import JSONResponse


class ApiRateLimit:
    """Per-remote-address fixed-window limiter; forwarded headers are intentionally ignored."""
    def __init__(self,app,requests_per_minute=120,agent_requests_per_minute=6,max_clients=4096):
        self.app=app
        self.requests_per_minute=requests_per_minute
        self.agent_requests_per_minute=agent_requests_per_minute
        self.max_clients=max_clients
        self.lock=threading.Lock()
        self.clients={}
        self.last_prune_window=None

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope.get('path') in {'/health','/ready'}:
            return await self.app(scope,receive,send)
        client=scope.get('client')
        address=client[0] if client else 'unknown'
        now=time.monotonic()
        window=int(now//60)
        method=scope.get('method','GET')
        path=scope.get('path','')
        is_agent_write=(method=='POST' and (
            path.endswith('/messages') or path.endswith('/summary') or path.endswith('/investigation/retry')))
        limit=self.agent_requests_per_minute if is_agent_write else self.requests_per_minute
        rejected=None
        retry=60
        with self.lock:
            if self.last_prune_window!=window:
                expired=[name for name,value in self.clients.items() if value[0]<window-1]
                for name in expired: self.clients.pop(name,None)
                self.last_prune_window=window
            value=self.clients.get(address)
            if value is None:
                if len(self.clients)>=self.max_clients:
                    rejected='rate_limit_capacity'
                else:
                    value=[window,0,0]
                    self.clients[address]=value
            if value is not None:
                if value[0]!=window:
                    value[0]=window
                    value[1]=value[2]=0
                index=2 if is_agent_write else 1
                value[index]+=1
                count=value[index]
            else:
                count=limit+1
            if rejected is None and count>limit:
                retry=max(1,math.ceil((window+1)*60-now))
                rejected='rate_limit_exceeded'
        if rejected:
            return await self._reject(scope,receive,send,retry,rejected)
        return await self.app(scope,receive,send)

    @staticmethod
    async def _reject(scope,receive,send,retry,code):
        response=JSONResponse(status_code=429,content={'error':{'code':code,'message':'Request rate limit reached; retry after the stated interval.'}},
            headers={'Retry-After':str(retry),'Cache-Control':'no-store'})
        await response(scope,receive,send)
