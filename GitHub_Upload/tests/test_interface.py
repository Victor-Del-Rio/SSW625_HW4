"""Streamlit state tests; provider fixtures are explicitly not live-model evidence."""
import pathlib,sys
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from test_controller import FixturePlanner
APP=pathlib.Path(__file__).resolve().parents[1]/'app.py'

def button(app,label):return next(b for b in app.button if b.label==label)

def test_initial_page_and_unconfigured_service():
    app=AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert app.selectbox[0].value=='calculator'
    with patch('controller.GeminiPlanner',side_effect=__import__('controller').ModelUnavailable('Configuration unavailable: test fixture.')):
        button(app,'Run my buddy').click().run()
    assert not app.exception;assert len(app.error)==1
    assert 'Configuration unavailable' in app.error[0].value

def test_reset_changed_request_and_case_do_not_leak_results():
    app=AppTest.from_file(str(APP)).run()
    with patch('controller.GeminiPlanner',side_effect=lambda *_:FixturePlanner()):
        button(app,'Run my buddy').click().run(timeout=20)
    assert not app.exception;assert app.session_state['result']['case_id']=='calculator'
    first=app.session_state['result']
    app.text_area[0].set_value('Suggest one next test for a beginner.').run()
    assert 'result' not in app.session_state
    with patch('controller.GeminiPlanner',side_effect=lambda *_:FixturePlanner()):
        button(app,'Run my buddy').click().run(timeout=20)
    assert app.session_state['result']['task']=='Suggest one next test for a beginner.'
    button(app,'Reset').click().run();assert 'result' not in app.session_state
    app.selectbox[0].select('task_counter').run()
    with patch('controller.GeminiPlanner',side_effect=lambda *_:FixturePlanner()):
        button(app,'Run my buddy').click().run(timeout=20)
    assert not app.exception;assert app.session_state['result']['case_id']=='task_counter'
    assert app.session_state['result']['report']['test_status']=='passed'
    assert 'calculator.py' not in str(app.session_state['result'])

def test_cache_is_labeled_and_reset_discards_it():
    app=AppTest.from_file(str(APP)).run()
    with patch('controller.GeminiPlanner',side_effect=lambda *_:FixturePlanner()) as planner:
        button(app,'Run my buddy').click().run(timeout=20)
        assert planner.call_count==1
        button(app,'Run my buddy').click().run(timeout=20)
        assert planner.call_count==1
    assert any('CACHED LIVE RESULT' in x.value for x in app.info)
    button(app,'Reset').click().run();assert 'request_cache' not in app.session_state

def test_genuine_saved_replay_is_labeled_and_not_current_case_evidence():
    app=AppTest.from_file(str(APP)).run()
    app.selectbox[0].select('task_counter').run()
    replay=next(s for s in app.selectbox if s.label=='Saved demonstration')
    choice=next(p for p in replay.options if 'calculator live' in p)
    replay.select(choice).run()
    button(app,'Replay a saved run').click().run()
    assert not app.exception
    assert app.session_state['result']['case_id']=='calculator'
    assert app.session_state['replay_mode'] is True
    assert any('SAVED REPLAY' in w.value for w in app.warning)
