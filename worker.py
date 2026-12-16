import logging
import threading
import time
import queue_store as store
from engine import parse, reconcile


def process(job):
    stop = threading.Event()

    def heartbeat():
        while not stop.wait(store.LEASE / 3):
            if not store.renew(job):
                break

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        try:
            parsed = parse(job['input'], job['name'])
        except ValueError as exc:
            store.fail(job, str(exc)[:180], permanent=True)
            return
        except Exception:
            logging.exception('Cannot read input')
            store.fail(job, 'Cannot read file. Use the CSV template or a valid workbook.', True)
            return
        store.complete(job, reconcile(parsed))
    except Exception:
        logging.exception('Worker error')
        store.fail(job, 'Processing failed')
    finally:
        stop.set()
        thread.join()


if __name__ == '__main__':
    store.init()
    while True:
        job = store.claim()
        if job:
            process(job)
        else:
            time.sleep(.4)
