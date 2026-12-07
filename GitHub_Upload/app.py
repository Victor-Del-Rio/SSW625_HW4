"""Pip: public classroom-only Developer Buddy."""
import copy,json,os,pathlib,time
import streamlit as st
from controller import GeminiPlanner,ModelUnavailable,investigate,request_fingerprint,CASES

ROOT=pathlib.Path(__file__).resolve().parent
st.set_page_config(page_title='Pip · Bug Detective',page_icon='🔎',layout='wide')
st.markdown('''<style>
.stApp {background:#f5f7fb;color:#17304a} h1,h2,h3{color:#17304a} .block-container{max-width:1120px;padding-top:2rem}
div[data-testid="stMetric"]{background:white;border:1px solid #dce5ef;border-radius:14px;padding:14px}
.pip-card{background:#17304a;color:white;padding:24px 28px;border-radius:18px;margin-bottom:18px}
.pip-card p{color:#dfebf8;margin:5px 0}.pip-kicker{letter-spacing:.12em;font-size:12px;color:#99d9db}
</style>''',unsafe_allow_html=True)
def secret(name,default=''):
    try:return str(st.secrets.get(name,os.getenv(name,default)))
    except (FileNotFoundError,st.errors.StreamlitSecretNotFoundError):return os.getenv(name,default)
def reset_result():
    for key in ['result','cached','replay_mode']:st.session_state.pop(key,None)
st.markdown('<div class="pip-card"><div class="pip-kicker">YOUR CLASSROOM BUG DETECTIVE</div><h1 style="color:white;margin:6px 0">Meet Pip. Follow the evidence.</h1><p>Pip investigates a bundled Python example by reading its requirements and running its real tests.</p><p>Watch the tool activity, then get a beginner-friendly finding, a next step, and one honest limitation.</p></div>',unsafe_allow_html=True)
left,right=st.columns([2,1],gap='large')
with left:
    case=st.selectbox('Choose a classroom case',list(CASES),format_func=lambda x:{'calculator':'Calculator · required investigation','task_counter':'Task counter · working comparison','average':'Average · optional extra'}[x],on_change=reset_result,key='selected_case')
    task=st.text_area('What would you like Pip to investigate?',value='Investigate this program and explain the most important result to a beginner.',max_chars=1200,height=100,key='task',on_change=reset_result)
    col1,col2=st.columns([3,1]);run_clicked=col1.button('Run my buddy',type='primary',use_container_width=True);reset_clicked=col2.button('Reset',use_container_width=True)
    if reset_clicked:
        for k in list(st.session_state):del st.session_state[k]
        st.rerun()
with right:
    st.subheader('Small scope. Real evidence.')
    st.write('① Read the written requirements\n\n② Run supplied pytest checks\n\n③ Explain what the observations support')
    st.caption('Only bundled classroom code runs. Pip never edits the examples or tests. Four tools and five model calls maximum per investigation.')
    model=secret('GEMINI_MODEL','gemini-3.5-flash-lite')
    st.caption('Live provider: Gemini Developer API · '+model)
    st.caption('Use only synthetic classroom requests. Free-tier service can be rate limited; a saved replay is labeled separately.')
    with st.expander('What do the tools return?'):
        st.write('inspect_case returns source, requirements and supplied tests. run_checks executes pytest and returns its actual output and exit code.')

if run_clicked:
    reset_result()
    if not task.strip():st.warning('Enter a short investigation request first.')
    else:
        key=secret('GEMINI_API_KEY');fingerprint=request_fingerprint(case,task,model)
        cache=st.session_state.setdefault('request_cache',{})
        if fingerprint in cache and time.time()-cache[fingerprint]['saved_at']<600:
            st.session_state.result=copy.deepcopy(cache[fingerprint]['result']);st.session_state.cached=True
        else:
            try:
                planner=GeminiPlanner(key,model)
                with st.status('Pip is investigating…',expanded=True) as status:
                    def show_event(event):st.write('**'+event['action']+'** — '+event['reason'])
                    result=investigate(case,task,planner,model,on_event=show_event)
                    status.update(label='Investigation complete' if result['status']=='complete' else 'Investigation needs attention',state='complete' if result['status']=='complete' else 'error',expanded=False)
                st.session_state.result=result
                if result['status']=='complete':cache[fingerprint]={'saved_at':time.time(),'result':copy.deepcopy(result)}
            except ModelUnavailable as e:st.error(str(e));st.info('You can explicitly choose Replay a saved run below. A replay is not a new live investigation.')
            except Exception:st.error('Pip could not start the live investigation. Check the server configuration and try again. No new test success is claimed.')

st.divider()
with st.expander('Replay a saved run · earlier evidence, not live'):
    files=sorted((ROOT/'saved_runs').glob('*.json')) if (ROOT/'saved_runs').exists() else []
    if files:
        chosen=st.selectbox('Saved demonstration',files,format_func=lambda p:p.stem.replace('_',' '))
        if st.button('Replay a saved run'):
            reset_result();st.session_state.result=json.loads(chosen.read_text(encoding='utf-8'));st.session_state.replay_mode=True
    else:st.info('No genuine live-model replay has been captured yet. Local test evidence is available in the submission folder; it is not presented as a live model run.')

result=st.session_state.get('result')
if result:
    replay=st.session_state.get('replay_mode',False)
    if replay:st.warning('SAVED REPLAY — this is an earlier recorded investigation, not a fresh run. Current selected input is not being executed.')
    elif st.session_state.get('cached'):st.info('CACHED LIVE RESULT — exact same request and inputs, recorded earlier in this session. No new model or test calls were made.')
    elif result['status']=='complete':st.success('LIVE INVESTIGATION — tool observations below were collected for this run.')
    else:st.info('LIVE ATTEMPT — this run did not produce a complete final report. See the actual status and trace below.')
    st.caption(f"Case: {result['case_id']} · Model: {result['model']} · Recorded: {result['created_utc']}")
    c1,c2,c3=st.columns(3);c1.metric('Tool executions',str(result['tool_executions'])+' / 4');c2.metric('Model calls',str(result['model_calls'])+' / 5');c3.metric('Run status',result['status'].replace('_',' '))
    st.subheader('Activity notebook')
    for i,event in enumerate(result['trace'],1):
        with st.expander(f"{i}. {event['action']} — {event['reason']}",expanded=event['action']=='run_checks'):
            obs=event['observation']
            if event['action']=='inspect_case':
                st.write('**Written requirements**');[st.write('• '+r) for r in obs.get('requirements',[])];st.code(obs.get('source_code',''),language='python')
                with st.expander('Supplied test source'):st.code(obs.get('test_code',''),language='python')
            elif event['action']=='run_checks':
                st.write('**Observed status:** '+obs.get('status','unknown'));st.code(obs.get('command','Tool did not start'),language='text');st.code(obs.get('output',''),language='text')
            else:st.json(obs)
            st.caption('Next: '+event['next'])
    if result.get('report'):
        report=result['report'];st.subheader('Pip’s evidence-based report')
        st.markdown('**Relevant requirement**');st.write(report['requirement'])
        checks=result['evidence']['run_checks'];st.markdown('**Observed test evidence**');st.write('Status: '+checks['status']+' · exit code: '+str(checks.get('exit_code','not available')));st.code(report['output_excerpt'],language='text')
        st.markdown('**Most important finding — model interpretation**');st.write(report['finding'])
        st.markdown('**Suggested next step — not applied**');st.write(report['next_step'])
        st.markdown('**One limitation**');st.write(report['limitation'])
    else:st.warning(result.get('message','No final report was produced.'))
    st.download_button('Download this trace',data=json.dumps(result,indent=2),file_name='pip_'+result['case_id']+'_trace.json',mime='application/json')
st.caption('Pip · Build Your Developer Buddy · Victor Del Rio Foces · Findings are evidence, not a license to change requirements.')
