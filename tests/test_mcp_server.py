import sys, unittest, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mcp_server.backends.mock_backend import MockRobotBackend
class TestMock(unittest.TestCase):
 def test_validation(self):
  b=MockRobotBackend(); b.run_action('stand'); self.assertEqual(b.get_status()['last_action'],'stand')
  for x in (-1,float('nan'),float('inf')):
   with self.assertRaises(ValueError): b.move('forward',x,1)
  with self.assertRaises(ValueError): b.move('bad')
  with self.assertRaises(ValueError): b.express_emotion('bad')
if __name__=='__main__': unittest.main()
