import argparse, json
from .installer import SkillInstaller

def main():
    p=argparse.ArgumentParser(); p.add_argument('--workspace',default='workspace'); sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('install'); i.add_argument('source'); i.add_argument('--overwrite',action='store_true')
    sub.add_parser('list'); r=sub.add_parser('remove'); r.add_argument('skill_id'); v=sub.add_parser('validate'); v.add_argument('path')
    a=p.parse_args(); x=SkillInstaller(a.workspace)
    if a.cmd=='install': out=x.install(a.source,a.overwrite)
    elif a.cmd=='list': out=x.list_installed()
    elif a.cmd=='remove': out=x.remove(a.skill_id)
    else: out=x.validate(a.path)
    print(json.dumps(out,indent=2))
if __name__=='__main__': main()
