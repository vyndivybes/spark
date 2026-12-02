"""Bounded REA blueprint inference through a local Gateway or OpenRouter."""
import json
import os
from decimal import Decimal, InvalidOperation
import urllib.error
import urllib.request
from spark_rea_blueprint import BlueprintError, SCHEMA_PROMPT, validate_blueprint

MODEL='openrouter/free'
MODELS_URL='https://openrouter.ai/api/v1/models'
CHAT_URL='https://openrouter.ai/api/v1/chat/completions'
OPENCLAW_MODEL='openclaw/spark-rea'

class FreeInferenceError(ValueError):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def request_json(url,body=None,key=None):
    headers={'Content-Type':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    data=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request(url,data=data,headers=headers,method='POST' if data else 'GET')
    try:
        opener=urllib.request.build_opener(NoRedirect,urllib.request.ProxyHandler({}))
        with opener.open(req,timeout=45) as response:
            raw=response.read(8_000_001)
            if len(raw)>8_000_000:raise FreeInferenceError('Provider response exceeds its bound.')
            return json.loads(raw)
    except (urllib.error.URLError,OSError,ValueError):
        raise FreeInferenceError('Inference gateway unavailable, rate limited, or invalid. No retry was attempted.') from None

def qualify_catalog(catalog):
    entries=catalog.get('data') if isinstance(catalog,dict) else None
    if not isinstance(entries,list):raise FreeInferenceError('Free-route catalog unavailable.')
    rows=[r for r in entries if isinstance(r,dict) and r.get('id')==MODEL]
    if len(rows)!=1:raise FreeInferenceError('The exact free router is unavailable.')
    pricing=rows[0].get('pricing',{})
    try:
        if any(Decimal(str(pricing[k]))!=0 for k in ('prompt','completion')) or Decimal(str(pricing.get('request','0')))!=0:
            raise FreeInferenceError('Route price is not verified zero. Generation blocked.')
    except (KeyError,InvalidOperation,TypeError):raise FreeInferenceError('Free-route pricing is incomplete.') from None
    return {'model':MODEL,'prompt_price':'0','completion_price':'0','request_price':'0','source':MODELS_URL}

class FreeBlueprintGenerator:
    def __init__(self,transport=None,key=None):
        self.transport=transport or request_json
        self.key=key
    def status(self):
        return {'model':MODEL,'key_configured':bool(self.key or os.environ.get('OPENROUTER_API_KEY')),
                'openclaw_configured':bool(os.environ.get('SPARK_REA_OPENCLAW_TOKEN')),
                'policy':'catalog-verified zero pricing; one request; no retries or paid fallback',
                'live_qualification':'checked only when generation is explicitly requested'}
    def generate(self,report,goal,consent):
        if consent is not True:raise FreeInferenceError('Approve sharing the sanitized report excerpt and goal with the configured inference provider first.')
        if not isinstance(goal,str) or not 10<=len(goal.strip())<=1200:raise FreeInferenceError('Describe the original app in 10-1200 characters.')
        openclaw_token=os.environ.get('SPARK_REA_OPENCLAW_TOKEN')
        if openclaw_token:
            port=os.environ.get('SPARK_REA_OPENCLAW_PORT','18789')
            if not port.isascii() or not port.isdecimal() or len(port)>5 or not 1<=int(port)<=65535:
                raise FreeInferenceError('SPARK_REA_OPENCLAW_PORT must be a TCP port between 1 and 65535.')
            url=f'http://127.0.0.1:{int(port)}/v1/chat/completions'
            model=OPENCLAW_MODEL
            key=openclaw_token
            qualification={'model':model,'provider':'OpenClaw','pricing':'set by the configured agent model'}
        else:
            key=self.key or os.environ.get('OPENROUTER_API_KEY')
            if not key:raise FreeInferenceError('Configure OpenClaw or the OpenRouter free route, or supply a blueprint directly.')
            qualification=qualify_catalog(self.transport(MODELS_URL))
            url=CHAT_URL
            model=MODEL
        evidence='\n'.join(section['title']+'\n'+section['text'] for section in report['sections'])[:6000]
        body={'model':model,'stream':False,'temperature':0,'max_tokens':3500,
              'messages':[{'role':'system','content':SCHEMA_PROMPT},
              {'role':'user','content':json.dumps({'goal':goal.strip(),'untrusted_report_excerpt':evidence})}]}
        if not openclaw_token:
            body['response_format']={'type':'json_object'}
        result=self.transport(url,body=body,key=key)
        try:
            choice=result['choices'][0]
            if choice.get('finish_reason')!='stop':raise FreeInferenceError('The model did not finish; no blueprint saved.')
            usage=result.get('usage') or {}
            if not openclaw_token and 'cost' in usage and Decimal(str(usage['cost']))!=0:raise FreeInferenceError('Provider reported a nonzero cost; response refused.')
            blueprint=validate_blueprint(json.loads(choice['message']['content']))
        except (KeyError,IndexError,TypeError,ValueError,InvalidOperation) as error:
            if isinstance(error,FreeInferenceError):raise
            raise FreeInferenceError('The model returned an invalid blueprint. No app was built.') from None
        inference='OpenClaw; one explicit request' if openclaw_token else 'OpenRouter free router; one explicit request'
        return {'blueprint':blueprint,'qualification':qualification,'returned_model':str(result.get('model','unknown'))[:160],'inference':inference}
