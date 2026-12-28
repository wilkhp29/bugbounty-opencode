import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_probes import Result,classify

class Contracts(unittest.TestCase):
 def test_sqli_positive(self): self.assertEqual(classify('login_sqli',Result(200,401,True,effect=True)),'candidate')
 def test_sqli_negative(self): self.assertEqual(classify('login_sqli',Result(401,401,True)),'fp')
 def test_sqli_identity_missing(self): self.assertEqual(classify('login_sqli',Result(200,401,False,True)),'blocked')
 def test_admin_confirm(self): self.assertEqual(classify('admin_registration',Result(201,201,True,role_verified=True,capability_verified=True)),'confirmed')
 def test_admin_not_verified(self): self.assertEqual(classify('admin_registration',Result(201,201,True,role_verified=True)),'candidate')
 def test_admin_blocked(self): self.assertEqual(classify('admin_registration',Result(201,201,False,role_verified=True,capability_verified=True)),'blocked')
 def test_reset_positive_candidate(self): self.assertEqual(classify('reset_password_test_owned',Result(200,401,True,effect=True)),'candidate')
 def test_reset_unresolved(self): self.assertEqual(classify('reset_password_test_owned',Result(500,500,True)),'unresolved')
 def test_reset_no_identity(self): self.assertEqual(classify('reset_password_test_owned',Result(200,401,False,True)),'blocked')
 def test_business_anomaly(self): self.assertEqual(classify('business_logic_quantity',Result(201,201,True,effect=True)),'candidate')
 def test_business_validation(self): self.assertEqual(classify('business_logic_quantity',Result(422,201,True)),'fp')
 def test_business_unknown(self): self.assertEqual(classify('business_logic_quantity',Result(500,500,True)),'unresolved')
 def test_xss_execution(self): self.assertEqual(classify('xss_browser',Result(200,200,True,execution=True)),'candidate')
 def test_xss_no_execution(self): self.assertEqual(classify('xss_browser',Result(200,200,True)),'fp')
 def test_xss_control_executes(self): self.assertEqual(classify('xss_browser',Result(200,200,True,execution=True,control_execution=True)),'unresolved')
 def test_csrf_effect(self): self.assertEqual(classify('csrf_browser',Result(200,200,True,state_changed=True)),'candidate')
 def test_csrf_no_effect(self): self.assertEqual(classify('csrf_browser',Result(200,200,True)),'fp')
 def test_csrf_control_changed(self): self.assertEqual(classify('csrf_browser',Result(200,200,True,state_changed=True,control_state_changed=True)),'unresolved')
 def test_clickjacking_effect(self): self.assertEqual(classify('clickjacking',Result(200,200,True,effect=True)),'candidate')
 def test_clickjacking_no_effect(self): self.assertEqual(classify('clickjacking',Result(200,200,True)),'fp')
 def test_clickjacking_no_identity(self): self.assertEqual(classify('clickjacking',Result(200,200,False,effect=True)),'blocked')
if __name__=='__main__':unittest.main()
