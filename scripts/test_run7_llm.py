import json, signal, sys, tempfile, unittest
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def wall_clock(seconds, message):
    def raise_timeout(signum, frame): raise TimeoutError(message)
    old = signal.signal(signal.SIGALRM, raise_timeout)
    signal.alarm(seconds)
    try: yield
    finally:
        signal.alarm(0); signal.signal(signal.SIGALRM, old)
sys.path.insert(0,str(Path(__file__).parent))
from bb_context import enforce_llm_context
from bb_llm import BBLLM, LLMError

class Response:
    status=200
    def __init__(self, body): self.body=body
    def __enter__(self): return self
    def __exit__(self,*a): pass
    def read(self,n=-1): return self.body

class Tests(unittest.TestCase):
    def schema(self):
        return {"g1":[{"premissa_do_autor":"assumption","oracle_pos":"positive","oracle_neg":"negative","impacto":2,"reasoning_trace":"because evidence","probe_minimo":"GET /x"}],"g2":{"intencao":"intent","invariante":"invariant","gap":"gap"},"reasoning_trace":"trace"}
    def test_bypass_fails_closed(self):
        with wall_clock(5, "bypass test exceeded five seconds"), tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError): enforce_llm_context([{"role":"user","content":"x"}],state_dir=d,enabled=False)
    def test_context_compacts_durably(self):
        with wall_clock(15, "context compaction exceeded fifteen seconds"), tempfile.TemporaryDirectory() as d:
            messages=[{"role":"system","content":"S"},{"role":"assistant","content":"old "*50000},{"role":"assistant","content":"recent "*5000},{"role":"user","content":"current"}]
            out,event=enforce_llm_context(messages,state_dir=d,budget=2000)
            self.assertLessEqual(event['tokens_after'],2000)
            self.assertTrue(event['compacted'])
            self.assertTrue((Path(d)/'context-compactions.jsonl').exists())
    def test_schema_rejects_missing_trace(self):
        with wall_clock(5, "schema test exceeded five seconds"):
            value=self.schema();value.pop('reasoning_trace')
            with self.assertRaises(LLMError): BBLLM.validate(value)
    def test_retry_then_success_and_served_model(self):
        with wall_clock(15, "retry test exceeded fifteen seconds"), tempfile.TemporaryDirectory() as d:
            good={"model":"qwen4-35b-a3c","choices":[{"message":{"content":json.dumps(self.schema())}}]}
            calls=[]
            def opener(req,timeout):
                calls.append(1)
                if len(calls)==1: raise OSError('simulated transient failure')
                return Response(json.dumps(good).encode())
            client=BBLLM(Path(d),opener=opener,sleep=lambda _:None)
            result=client.complete([{"role":"system","content":"s"},{"role":"user","content":"u"}])
            self.assertEqual(len(calls),2);self.assertEqual(client.served_model,'qwen4-35b-a3c');self.assertEqual(result['g2']['gap'],'gap')
    def test_sse_parser(self):
        payload=b'data: {"model":"qwen4-35b-a3c","choices":[{"delta":{"content":"{\\\"x\\\":1}"}}]}\n\ndata: [DONE]\n'
        parsed=BBLLM._content(payload)
        self.assertEqual(parsed['model'],'qwen4-35b-a3c')

if __name__=='__main__': unittest.main()
