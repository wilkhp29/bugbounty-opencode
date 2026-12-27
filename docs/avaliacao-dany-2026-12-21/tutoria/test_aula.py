import unittest,json,re
import aula
from unittest.mock import patch

class TestAula(unittest.TestCase):
    def setUp(self):
        self.key=json.loads((aula.ROOT/'gabarito.json').read_text())
    def test_limits(self):
        bad=['-']*10
        self.assertEqual(aula.grade(bad,bad,self.key)['total'],0)
        self.assertEqual(aula.grade(self.key,self.key,self.key)['total'],100)
        self.assertEqual(aula.grade(self.key,bad,self.key)['total'],90)
        with self.assertRaises(ValueError): aula.grade([],bad,self.key)
    def test_graph(self):
        for graph in [True,False]:
            with patch('pathlib.Path.read_text',side_effect=AssertionError):
                messages=aula.start(graph)
            self.assertEqual(sorted(map(int,re.findall(r'D(\d+)',messages[-1]['content']))),list(range(1,11)))
            self.assertNotIn(json.dumps(self.key),json.dumps(messages))
    def test_review(self):
        changed=self.key.copy()
        changed[0]='?'
        changed[2]='17'
        result=aula.grade(self.key,changed,self.key)
        self.assertEqual(result['regressoes'],[1])
        self.assertEqual(result['total'],95)
if __name__=='__main__': unittest.main()
