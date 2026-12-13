import json, tempfile, unittest
from pathlib import Path
from mcp_server.server import Server
from mcp_server.backends.mock_backend import MockRobotBackend

class FakeAudio:
 def __init__(self): self.calls=[]
 def list_songs(self): return ['hello.wav']
 def play_song(self,n): self.calls.append(('play',n)); return {'playing':True,'current_song':n}
 def sing_and_dance(self,n,action_runner=None,action_name='moonwalk'):
  self.calls.append(('dance',n,action_name)); return {'song':n,'action':action_name}
 def stop(self): self.calls.append(('stop',)); return {'playing':False}
class FakePlugins:
 def list_tools(self): return [{'name':'plugin_echo','description':'echo','inputSchema':{'type':'object'}},{'name':'puppy_move'},{'name':'plugin_echo'}]
 def has_tool(self,n): return n=='plugin_echo'
 def call_tool(self,n,args): return {'echo':args} if n=='plugin_echo' else object()
 def reload(self,pull_git=False): return {'reloaded':True,'pull_git':pull_git}

def call(s,name,args=None,i=1):
 r=s.handle({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':args or {}}})
 return json.loads(r['result']['content'][0]['text'])

class Wave3Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.s=Server(MockRobotBackend(),audio_player=FakeAudio(),plugin_manager=FakePlugins(),workspace_dir=self.tmp.name)
 def tearDown(self): self.tmp.cleanup()
 def test_tools_list(self):
  names={x['name'] for x in self.s.handle({'jsonrpc':'2.0','id':1,'method':'tools/list'})['result']['tools']}
  expected={'puppy_run_action','puppy_move','puppy_set_pose','puppy_go_home','puppy_speak','puppy_express_emotion','puppy_get_status','puppy_recognize_person','puppy_enroll_face','puppy_list_people','puppy_list_songs','puppy_play_song','puppy_stop_song','puppy_sing_and_dance','puppy_reload','plugin_echo'}
  self.assertTrue(expected <= names)
 def test_faces(self):
  call(self.s,'puppy_enroll_face',{'name':'王爷爷','sample_text':'grandpa','role':'family'})
  call(self.s,'puppy_enroll_face',{'name':'Andy','sample_text':'andy'})
  self.assertTrue(call(self.s,'puppy_recognize_person',{'sample_text':'grandpa'})['matched'])
  self.assertEqual({p['name'] for p in call(self.s,'puppy_list_people')['people']},{'王爷爷','Andy'})
 def test_audio(self):
  self.assertEqual(call(self.s,'puppy_list_songs')['songs'],['hello.wav'])
  self.assertEqual(call(self.s,'puppy_play_song',{'song_name':'hello.wav'})['current_song'],'hello.wav')
  self.assertEqual(call(self.s,'puppy_sing_and_dance',{'song_name':'hello.wav','action_name':'moonwalk'})['action'],'moonwalk')
  self.assertFalse(call(self.s,'puppy_stop_song')['playing'])
 def test_reload_and_plugin(self):
  self.assertTrue(call(self.s,'puppy_reload',{'pull_git':True})['plugins']['reloaded'])
  self.assertEqual(call(self.s,'plugin_echo',{'x':1}),{'echo':{'x':1}})
  names=[x['name'] for x in self.s.handle({'jsonrpc':'2.0','id':2,'method':'tools/list'})['result']['tools']]
  self.assertEqual(names.count('puppy_move'),1); self.assertEqual(names.count('plugin_echo'),1)
  self.s.plugin_manager.has_tool=lambda n: n=='plugin_object'
  self.s.plugin_manager.call_tool=lambda n,a: object()
  self.assertIsInstance(call(self.s,'plugin_object'),str)

if __name__=='__main__': unittest.main()
