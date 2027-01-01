# Negative control: blocks forever.  The classifier must count it as a HANG.
import faulthandler, time
faulthandler.dump_traceback_later(20, exit=True)
print("calling shutdown", flush=True)
time.sleep(3600)
