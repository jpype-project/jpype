# Negative control: segfaults on purpose.  The classifier must count it as a CRASH.
import ctypes
print("calling shutdown", flush=True)
ctypes.string_at(0)
