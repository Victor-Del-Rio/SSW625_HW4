"""Controller fixtures are tests, not live Gemini evidence or app replays."""
import json
import pytest
from unittest.mock import patch
from controller import investigate,ModelUnavailable,request_fingerprint

class FixturePlanner:
    def __init__(self):self.observed_failure=False
    def __call__(self,prompt,history):
        task=history[0];case=task['selected_case']
        observed={x['tool']:x['tool_observation'] for x in history if 'tool' in x}
        if 'inspect_case' not in observed:return {'kind':'tool','tool':'inspect_case','case_id':case,'reason':'Read the written behavior.'}
        if 'run_checks' not in observed:return {'kind':'tool','tool':'run_checks','case_id':case,'reason':'Measure the supplied checks.'}
        check=observed['run_checks'];self.observed_failure=check['status']=='not_passed'
        return {'kind':'final','reason':'Use the actual test observation.','report':{'requirement':observed['inspect_case']['requirements'][0],'test_status':check['status'],'output_excerpt':check['output'].strip().splitlines()[-1],'finding':'Observed failure requires attention.' if self.observed_failure else 'Supplied checks passed.','next_step':'Try another requirement-based check.','limitation':'These are supplied checks only.'}}

def test_real_observations_reach_planner():
    planner=FixturePlanner();r=investigate('calculator','Explain to a beginner',planner,'test-fixture')
    assert r['status']=='complete';assert planner.observed_failure
    assert r['tool_executions']==2 and r['model_calls']==3
    assert '1 failed, 6 passed' in r['evidence']['run_checks']['output']

def test_working_case_and_evidence_isolation():
    r=investigate('task_counter','Explain to a beginner',FixturePlanner(),'test-fixture')
    assert r['status']=='complete';assert r['report']['test_status']=='passed'
    assert all(e.get('observation',{}).get('case_id','task_counter')=='task_counter' for e in r['trace'])
    assert 'calculator.py' not in json.dumps(r)

def test_bad_actions_are_bounded_and_never_dispatched():
    def bad(*_):return {'kind':'tool','tool':'execute_shell','case_id':'calculator','reason':'Invalid fixture action'}
    r=investigate('calculator','Check it',bad,'test-fixture')
    assert r['status']=='limit_reached';assert r['model_calls']==5;assert r['tool_executions']==0

def test_wrong_case_is_rejected():
    r=investigate('calculator','Check it',lambda *_:{'kind':'tool','tool':'run_checks','case_id':'task_counter','reason':'Wrong fixture case'},'test-fixture')
    assert r['tool_executions']==0;assert r['status']=='limit_reached'

def test_malformed_json_and_early_final_do_not_fake_success():
    for action in ['not json',{'kind':'final','reason':'Too early','report':{}}]:
        r=investigate('calculator','Check it',lambda *_:action,'test-fixture');assert r['status']=='limit_reached';assert not r['report']

def test_service_unavailable_is_honest():
    def fail(*_):raise ModelUnavailable('Quota unavailable; fixture failure.')
    r=investigate('calculator','Check it',fail,'test-fixture')
    assert r['status']=='service_unavailable';assert r['model_calls']==1;assert r['tool_executions']==0

def test_tool_infrastructure_failure_is_not_a_sample_bug():
    with patch('controller.TOOLS',{'inspect_case':__import__('tools').inspect_case,'run_checks':lambda _: {'case_id':'calculator','status':'not_passed','exit_code':1,'output':'No module named pytest'}}):
        r=investigate('calculator','Check it',FixturePlanner(),'test-fixture');assert r['status']=='checks_unavailable';assert not r['report']

def test_request_fingerprint_is_case_and_request_specific():
    assert request_fingerprint('calculator','Investigate','m')!=request_fingerprint('task_counter','Investigate','m')
    assert request_fingerprint('calculator','Investigate','m')!=request_fingerprint('calculator','Explain to a beginner','m')

def test_duplicate_tools_do_not_exceed_budget():
    r=investigate('calculator','Check it',lambda *_:{'kind':'tool','tool':'inspect_case','case_id':'calculator','reason':'Fixture repeated inspection'},'test-fixture')
    assert r['tool_executions']==1;assert r['model_calls']==5;assert r['status']=='limit_reached'
