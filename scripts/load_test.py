import sys
import threading
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1/load"
THREADS = int(sys.argv[2]) if len(sys.argv) > 2 else 10
DURATION = int(sys.argv[3]) if len(sys.argv) > 3 else 180

lock = threading.Lock()
sent = 0
failed = 0
stop_time = time.time() + DURATION


def worker():
    global sent, failed
    while time.time() < stop_time:
        try:
            with urllib.request.urlopen(URL, timeout=30) as response:
                response.read()
            with lock:
                sent += 1
        except Exception:
            with lock:
                failed += 1


print(f"Sending load to {URL} with {THREADS} threads for {DURATION} seconds")
threads = [threading.Thread(target=worker) for _ in range(THREADS)]
for t in threads:
    t.start()

while time.time() < stop_time:
    time.sleep(10)
    print(f"Requests done: {sent}, failed: {failed}")

for t in threads:
    t.join()
print(f"Finished. Total requests: {sent}, failed: {failed}")