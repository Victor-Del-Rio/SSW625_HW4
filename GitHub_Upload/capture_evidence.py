"""Capture genuine live-model investigations for the labeled replay feature."""
import argparse,json,pathlib,sys,tomllib
from controller import GeminiPlanner,investigate
ROOT=pathlib.Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser();p.add_argument('--case',choices=['calculator','task_counter','average'],required=True);p.add_argument('--request',default='Investigate this program and explain the most important result to a beginner.');p.add_argument('--name');a=p.parse_args()
    secret=tomllib.loads((ROOT/'.streamlit/secrets.toml').read_text(encoding='utf-8-sig'))
    model=secret.get('GEMINI_MODEL','gemini-3.5-flash-lite')
    result=investigate(a.case,a.request,GeminiPlanner(secret['GEMINI_API_KEY'],model),model,on_event=lambda e:print(e['action'],flush=True))
    folder=ROOT/'saved_runs';folder.mkdir(exist_ok=True)
    name=a.name or a.case+'_live';dest=folder/(name+'.json')
    if result['status']!='complete':
        fail=ROOT/'local-evidence';fail.mkdir(exist_ok=True);(fail/(name+'_failure.json')).write_text(json.dumps(result,indent=2),encoding='utf-8');print('No replay saved:',result['status']);sys.exit(1)
    dest.write_text(json.dumps(result,indent=2),encoding='utf-8');print('Saved genuine live replay:',dest)
if __name__=='__main__':main()
