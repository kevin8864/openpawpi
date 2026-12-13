#!/usr/bin/env python3
import argparse,os,subprocess,sys,urllib.request
from pathlib import Path
def run(dry_run=False,motion=False):
 r=[]
 def c(n,o,d=''): r.append({'name':n,'status':'PASS' if o else 'WARN','detail':d})
 c('Python >=3.11',sys.version_info>=(3,11),sys.version.split()[0]); c('Project files',Path('src').exists() or dry_run)
 if dry_run: c('ROS2',1,'dry-run'); c('Ollama',1,'dry-run'); c('MCP',1,'dry-run')
 else:
  try: subprocess.run(['ros2','topic','list'],check=True,timeout=10); c('ROS2',1)
  except Exception as e:c('ROS2',0,str(e))
  try: urllib.request.urlopen('http://localhost:11434/api/tags',timeout=3); c('Ollama',1)
  except Exception as e:c('Ollama',0,str(e))
 c('Gemini API key',bool(os.getenv('GEMINI_API_KEY')))
 for x in r: print(f"[{x['status']}] {x['name']} {x['detail']}")
 return r
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--dry-run',action='store_true');p.add_argument('--motion-check',action='store_true');a=p.parse_args();run(a.dry_run,a.motion_check)
