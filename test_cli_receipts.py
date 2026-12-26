"""Receipt publication/read concurrency and bounded exact-path retry."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Event
from unittest import TestCase
from unittest.mock import patch
import errno
import cli_receipts as receipts
from test_cli_runner import task

class ReceiptIoTest(TestCase):
    def test_windows_access_denial_same_path_retry_is_bounded(self):
        calls=[]
        def transient():
            calls.append(1)
            if len(calls)<3:raise PermissionError(errno.EACCES,'fixture sharing denial')
            return 'ok'
        with patch.object(receipts,'WINDOWS',True),patch.object(receipts,'sleep'):
            self.assertEqual(receipts._io(transient),'ok')
            self.assertEqual(len(calls),3)
            calls.clear()
            def persistent():
                calls.append(1);raise PermissionError(errno.EACCES,'fixture access denied')
            with self.assertRaises(PermissionError):receipts._io(persistent)
            self.assertEqual(len(calls),5)
        with patch.object(receipts,'WINDOWS',False):
            calls.clear()
            with self.assertRaises(PermissionError):receipts._io(persistent)
            self.assertEqual(len(calls),1)

    def test_concurrent_history_reads_only_complete_immutable_records(self):
        with TemporaryDirectory(prefix='cli-receipt-test-') as cwd:
            journal=receipts.ReceiptJournal(Path(cwd));t=task()
            journal.begin(t,'fixture')
            done=Event();errors=[]
            keys=[str(i) for i in range(20)]
            def writer():
                try:
                    for key in keys:
                        journal.reserve(t,key,'knowledge.query')
                        journal.finish(t,key,'knowledge.query',dict(total=1))
                except Exception as exc:errors.append(exc)
                finally:done.set()
            thread=Thread(target=writer);thread.start()
            while not done.wait(.001):
                snapshot=journal.history(t,t.taskId)
                self.assertTrue(set(snapshot['unresolved'])<=set(keys))
                self.assertEqual(len({r['operationId'] for r in snapshot['tools']}),len(snapshot['tools']))
            thread.join(1);self.assertFalse(errors,errors)
            result=journal.history(t,t.taskId)
            self.assertEqual(len(result['tools']),20);self.assertEqual(result['unresolved'],[])
            self.assertTrue(all(r['reference']=={'total':1} for r in result['tools']))
