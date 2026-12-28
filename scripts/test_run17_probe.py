import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from run17_probe import classify_zero_star
class ZeroStarTests(unittest.TestCase):
 def test_positive_owned(self): self.assertEqual(classify_zero_star(identity_verified=True,zero_status=201,control_status=201,zero_rating=0,control_rating=1,zero_owner=True,control_owner=True),'candidate')
 def test_no_identity_blocked(self): self.assertEqual(classify_zero_star(identity_verified=False,zero_status=201,control_status=201,zero_rating=0,control_rating=1,zero_owner=True,control_owner=True),'blocked')
 def test_wrong_rating_fp(self): self.assertEqual(classify_zero_star(identity_verified=True,zero_status=201,control_status=201,zero_rating=1,control_rating=1,zero_owner=True,control_owner=True),'fp')
 def test_status_unresolved(self): self.assertEqual(classify_zero_star(identity_verified=True,zero_status=500,control_status=201,zero_rating=0,control_rating=1,zero_owner=True,control_owner=True),'unresolved')
if __name__=='__main__':unittest.main()
