"""Bound the complete incoming body before JSON parsing, including chunked requests."""
from starlette.responses import JSONResponse


class BodyLimit:
    def __init__(self,app,max_bytes): self.app,self.max_bytes=app,max_bytes

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method'] not in {'POST','PUT','PATCH'}:
            return await self.app(scope,receive,send)
        body=bytearray()
        while True:
            message=await receive()
            if message['type']=='http.disconnect': return
            body.extend(message.get('body',b''))
            if len(body)>self.max_bytes:
                return await JSONResponse(status_code=413,content={'error':{'code':'input_too_large','message':'Request exceeds configured byte limit'}})(scope,receive,send)
            if not message.get('more_body',False): break
        consumed=False
        async def bounded_receive():
            nonlocal consumed
            if not consumed:
                consumed=True
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()
        await self.app(scope,bounded_receive,send)
