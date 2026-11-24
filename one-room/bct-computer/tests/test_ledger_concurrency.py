import multiprocessing, tempfile, unittest
from pathlib import Path
from bct_computer.core import HashChainLedger

def _append_worker(path:str,worker:int,count:int)->None:
    ledger=HashChainLedger(Path(path))
    for index in range(count):
        ledger.append("CONCURRENT_TEST",{"worker":worker,"index":index})

class TestLedgerConcurrency(unittest.TestCase):
    def test_multiple_processes_append_one_valid_chain(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/"shared-ledger.jsonl")
            ctx=multiprocessing.get_context("spawn")
            workers=[ctx.Process(target=_append_worker,args=(path,n,12)) for n in range(4)]
            for worker in workers: worker.start()
            for worker in workers: worker.join(30)
            for worker in workers:
                if worker.is_alive(): worker.terminate(); worker.join()
                self.assertEqual(worker.exitcode,0)
            result=HashChainLedger(Path(path)).verify()
            self.assertTrue(result["valid"])
            self.assertEqual(result["records"],48)

if __name__=="__main__": unittest.main()
