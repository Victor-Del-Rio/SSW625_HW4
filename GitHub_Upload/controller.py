"""Small model-selected JSON action loop. Supplied tools remain unchanged."""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib,json,pathlib,re,time
from tools import CASES,inspect_case,run_checks

ROOT=pathlib.Path(__file__).resolve().parent
MAX_TOOLS=4
MAX_MODELS=5
TOOLS={'inspect_case':inspect_case,'run_checks':run_checks}

class ModelUnavailable(RuntimeError):pass

class GeminiPlanner:
    def __init__(self,key,model='gemini-3.5-flash-lite'):
        if not key or key.startswith('PASTE_'):raise ModelUnavailable('Live model is not configured. Add the server-side Gemini key; no visitor key is required.')
        from google import genai
        from google.genai import types
        self.types=types;self.model=model
        self.client=genai.Client(api_key=key,http_options=types.HttpOptions(timeout=25000,retry_options=types.HttpRetryOptions(attempts=1)))
    def __call__(self,prompt,history):
        try:
            response=self.client.models.generate_content(model=self.model,contents=json.dumps(history),config=self.types.GenerateContentConfig(system_instruction=prompt,response_mime_type='application/json',temperature=0.2,max_output_tokens=2000))
            if not response.text:raise ModelUnavailable('The model returned no usable action. Try again later or view a labeled saved replay.')
            return response.text
        except ModelUnavailable:raise
        except Exception as e:
            code=str(getattr(e,'code',''))
            if code=='429':message='The free model quota is temporarily unavailable. Wait before trying again, or use Replay a saved run.'
            elif code in ['401','403']:message='The model credential is unavailable or unauthorized. The app owner must check server-side configuration.'
            elif code=='404':message='The configured model is unavailable. The app owner must choose a model available to this free-tier project.'
            else:message='The model service could not complete this request (network, timeout, or provider error). No live success is claimed.'
            raise ModelUnavailable(message) from None

def parse_action(raw):
    if isinstance(raw,dict):action=raw
    else:action=json.loads(raw)
    if not isinstance(action,dict):raise ValueError('Return one JSON object.')
    if action.get('kind') not in ['tool','final']:raise ValueError('kind must be tool or final.')
    reason=action.get('reason')
    if not isinstance(reason,str) or not reason.strip() or len(reason)>400:raise ValueError('Provide a brief action reason, at most 400 characters.')
    return action

def infrastructure_problem(result):
    if result.get('status')=='timeout':return True
    if result.get('exit_code') in [2,3,4,5]:return True
    output=result.get('output','')
    return any(t in output for t in ['No module named pytest','ERROR collecting','INTERNALERROR','ImportError while importing'])

def investigate(case_id,task,planner,model='unknown',on_event=None):
    if case_id not in CASES:raise ValueError('Unsupported classroom case.')
    if not isinstance(task,str) or not task.strip() or len(task)>1200:raise ValueError('Enter a request of 1–1200 characters.')
    prompt=(ROOT/'system_prompt.txt').read_text(encoding='utf-8')
    run={'case_id':case_id,'task':task.strip(),'model':model,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'mode':'live','created_utc':datetime.now(timezone.utc).isoformat(),'trace':[],'model_calls':0,'tool_executions':0,'status':'running','report':None}
    evidence={};history=[{'task':task.strip(),'selected_case':case_id,'available_tools':list(TOOLS),'limits':{'model_calls':MAX_MODELS,'tool_executions':MAX_TOOLS}}]
    def event(item):
        run['trace'].append(item)
        if on_event:on_event(item)
    for call_index in range(MAX_MODELS):
        run['model_calls']+=1
        try:raw=planner(prompt,history)
        except Exception as e:
            run['status']='service_unavailable';run['message']=str(e) if isinstance(e,ModelUnavailable) else 'The model service is unavailable. No new result was produced.'
            event({'action':'service error','reason':'A live response is required; a replay must not impersonate it.','observation':{'error':run['message']},'next':'Retry later or explicitly select a saved replay.'});return run
        try:
            action=parse_action(raw)
            if action['kind']=='tool':
                name=action.get('tool');selected=action.get('case_id')
                if name not in TOOLS:raise ValueError('Unsupported tool. Choose inspect_case or run_checks.')
                if selected!=case_id:raise ValueError('The action must use the selected case ID.')
                if run['tool_executions']>=MAX_TOOLS:raise ValueError('Tool execution limit reached. Use existing observations.')
                if name in evidence:raise ValueError('That tool has already run for this case. Use its existing observation.')
                run['tool_executions']+=1
                try:observation=TOOLS[name](selected)
                except Exception:observation={'case_id':case_id,'status':'tool_error','output':'The supplied tool failed to start. This is not a confirmed sample defect.'}
                evidence[name]=observation
                event({'action':name,'reason':action['reason'],'observation':observation,'next':'Send this actual observation back to the model for its next decision.'})
                history.extend([{'model_action':action},{'tool_observation':observation,'tool':name}])
            else:
                if not all(n in evidence for n in TOOLS):raise ValueError('Inspection and test observations are required before finalizing.')
                report=action.get('report')
                fields=['requirement','test_status','output_excerpt','finding','next_step','limitation']
                if not isinstance(report,dict) or any(not isinstance(report.get(k),str) or not report[k].strip() for k in fields):raise ValueError('Provide all six nonempty report fields.')
                if any(len(report[k])>1600 for k in fields):raise ValueError('Keep report fields concise, under 1600 characters each.')
                checks=evidence['run_checks']
                if report['test_status']!=checks.get('status'):raise ValueError('Report status must exactly match the returned test-tool status.')
                if report['requirement'] not in evidence['inspect_case']['requirements']:raise ValueError('Quote an exact written requirement from inspection.')
                if infrastructure_problem(checks):
                    run['status']='checks_unavailable';run['message']='The test process did not produce a valid classroom assertion result. This is a tool/environment problem, not a confirmed sample defect.'
                    event({'action':'evidence guard','reason':'Do not confuse an infrastructure failure with an assertion failure.','observation':checks,'next':'Repair the test environment and rerun.'});return run
                if report['output_excerpt'] not in checks.get('output',''):raise ValueError('output_excerpt must be an exact substring of actual returned test output.')
                event({'action':'final report','reason':action['reason'],'observation':{'based_on':['inspect_case','run_checks'],'test_status':checks['status']},'next':'Read the finding and decide whether to investigate the suggested next step.'})
                run.update(status='complete',report=report,evidence=evidence);return run
        except (ValueError,TypeError,json.JSONDecodeError) as e:
            correction={'error':str(e),'remaining_model_calls':MAX_MODELS-run['model_calls'],'remaining_tool_executions':MAX_TOOLS-run['tool_executions']}
            event({'action':'action rejected','reason':'Validate model actions before dispatching or displaying a report.','observation':correction,'next':'Return the validation error to the model; request a corrected action.'})
            history.append({'controller_observation':correction})
    run.update(status='limit_reached',message='Pip reached the five-model-call limit before producing a valid evidence-based report. No final success is claimed.',evidence=evidence)
    return run

def request_fingerprint(case_id,task,model):
    inputs=[case_id,task.strip(),model,(ROOT/'system_prompt.txt').read_text(encoding='utf-8')]
    c=CASES[case_id]
    for path in [ROOT/'tools.py',ROOT/'case_requirements.json',ROOT/c['source'],ROOT/c['tests']]:inputs.append(path.read_text(encoding='utf-8'))
    return hashlib.sha256(json.dumps(inputs).encode()).hexdigest()
