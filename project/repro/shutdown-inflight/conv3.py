import os, threading, time, jpype, faulthandler
faulthandler.dump_traceback_later(20, exit=True)
from jpype import JImplements, JOverride, JConversion
jpype.startJVM()
Thread = jpype.JClass("java.lang.Thread")
JS = jpype.JClass("java.lang.String")
WORKERS = 6
inside = 0
lock = threading.Lock()
all_inside = threading.Event()

class Foo:
    pass

@JConversion("java.lang.CharSequence", instanceof=Foo)
def conv(jcls, obj):
    global inside
    with lock:
        inside += 1
        if inside == WORKERS:
            all_inside.set()
    try:
        for i in range(100):
            time.sleep(0.002)
    finally:
        with lock:
            inside -= 1
    return "abc"

@JImplements("java.lang.Runnable")
class Slow:
    @JOverride
    def run(self):
        while True:
            try:
                JS("abcd").contains(Foo())
            except BaseException:
                pass

for _ in range(WORKERS):
    t = Thread(Slow()); t.setDaemon(True); t.start()
# Shut down only while every worker is inside the conversion.  If that never
# happens the run says nothing about the hazard: exit 3, tallied as OTHER.
if not all_inside.wait(10):
    print("workers never all inside the conversion", flush=True)
    os._exit(3)
print("calling shutdown", flush=True)
jpype.shutdownJVM()
print("shutdown returned", flush=True)
