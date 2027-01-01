# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
"""Regressions for races found while reviewing the free-threaded support.

Every scenario that touches process-wide state (JVM start, registered
conversions, patched hooks) runs in its own interpreter, so these tests are
safe under the parallel runner.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest

import pytest


CLASSES = Path(__file__).resolve().parents[1] / "classes"


def _run(script, marker, timeout=60):
    env = dict(os.environ)
    # The scenarios control the classpath themselves.
    env.pop("CLASSPATH", None)
    result = subprocess.run(
        [sys.executable, "-c", script, str(CLASSES)],
        capture_output=True, text=True, timeout=timeout, env=env,
    )
    output = result.stdout + result.stderr
    if result.returncode != 0 or marker not in result.stdout:
        raise AssertionError("scenario failed (rc=%d):\n%s" % (result.returncode, output))


class DocBuildDeadlockTest(unittest.TestCase):

    def testDocReadFromCustomizerDuringConcurrentDocBuild(self):
        """A customizer reading __doc__ must not deadlock against a doc build.

        Thread A builds ArrayList.__doc__ and, while doing so, needs a class
        wrapper (type factory monitor).  Thread B holds that monitor while
        running a customizer that reads ArrayList.__doc__.  If B waits for A's
        build to finish, neither thread can make progress.
        """
        script = r'''
import os
import sys
import threading
import _jpype
import jpype

X = "java.util.ArrayList"
Y = "jpype.overloads.DerivedTest"
a_building = threading.Event()
b_in_post = threading.Event()
errors = []
original_doc = _jpype._jclassDoc

def doc(cls):
    if cls.__name__ == X and threading.current_thread().name == "A":
        if not b_in_post.wait(10):
            raise RuntimeError("B never entered the customizer")
        a_building.set()
        jpype.JClass(Y)   # blocks on the type factory monitor held by B
    return original_doc(cls)

_jpype._jclassDoc = doc
jpype.startJVM(classpath=[sys.argv[1]])
ArrayList = jpype.JClass(X)

@jpype.JImplementationFor(Y)
class _Customizer:
    def __jclass_init__(cls):
        if threading.current_thread().name == "B":
            b_in_post.set()
            if not a_building.wait(10):
                raise RuntimeError("A never started building the doc")
            ArrayList.__doc__

def run(fn):
    def target():
        try:
            fn()
        except BaseException as ex:
            errors.append(ex)
    return target

a = threading.Thread(target=run(lambda: ArrayList.__doc__), name="A", daemon=True)
b = threading.Thread(target=run(lambda: jpype.JClass(Y)), name="B", daemon=True)
b.start()
a.start()
a.join(20)
b.join(20)
if a.is_alive() or b.is_alive():
    print("DEADLOCK", flush=True)
    os._exit(1)   # threads are stuck in native code; do not wait for them
assert not errors, errors
assert isinstance(ArrayList.__doc__, str)
print("NO DEADLOCK", flush=True)
'''
        _run(script, "NO DEADLOCK")


class SlotTraverseRaceTest(unittest.TestCase):

    def testTraverseWhileSlotsChange(self):
        """tp_traverse reads the lazy slots without a lock.

        This is only safe because every caller of tp_traverse stops the world
        on free-threaded builds.  Replace __doc__/__annotations__ on shared
        method objects while other threads collect and call
        gc.get_referents(), which would visit freed objects otherwise.
        """
        script = r'''
import gc
import threading
import jpype

jpype.startJVM()
s = jpype.JClass("java.lang.String")("x")
methods = [getattr(s, n) for n in ("length", "trim", "isEmpty", "hashCode")] * 8
stop = threading.Event()
errors = []

def writer(i):
    try:
        n = 0
        while not stop.is_set():
            m = methods[(i + n) % len(methods)]
            m.__doc__ = "doc %d %d" % (i, n)   # a fresh object every time
            m.__annotations__ = {"return": str(n)}
            m.__doc__
            n += 1
    except BaseException as ex:
        errors.append(ex)

def collector():
    try:
        while not stop.is_set():
            gc.collect()
            for m in methods:
                gc.get_referents(m)
    except BaseException as ex:
        errors.append(ex)

threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
threads += [threading.Thread(target=collector) for _ in range(2)]
for t in threads:
    t.start()
stop.wait(3)
stop.set()
for t in threads:
    t.join(30)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
print("TRAVERSE OK", flush=True)
'''
        _run(script, "TRAVERSE OK", timeout=60)


class ClassDocSlotTest(unittest.TestCase):

    def testSetDoc(self):
        """``__doc__`` of a class can be set, replaced and deleted."""
        script = r'''
import gc
import weakref
import jpype

class Doc(str):
    pass

jpype.startJVM()
cls = jpype.JClass("java.util.ArrayList")
doc = Doc("first")
ref = weakref.ref(doc)
cls.__doc__ = doc
assert cls.__doc__ is doc
del doc
gc.collect()
assert ref() is not None, "the class does not keep its __doc__"
cls.__doc__ = "second"
gc.collect()
assert cls.__doc__ == "second", cls.__doc__
assert ref() is None, "the replaced __doc__ was not released"
del cls.__doc__
assert isinstance(cls.__doc__, str) and cls.__doc__ != "second", cls.__doc__
print("SETDOC OK", flush=True)
'''
        _run(script, "SETDOC OK")

    def testDocSetWhileClassIsCreated(self):
        """A ``__doc__`` set by ``__init_subclass__`` is kept.

        It runs inside type.__new__, before the type's own init.
        """
        script = r'''
import jpype

@jpype.JImplementationFor("java.util.zip.Adler32", base=True)
class Base:
    def __init_subclass__(cls, **kwargs):
        cls.__doc__ = "from __init_subclass__"

jpype.startJVM()
cls = jpype.JClass("java.util.zip.Adler32")
assert cls.__doc__ == "from __init_subclass__", cls.__doc__
print("EARLY DOC OK", flush=True)
'''
        _run(script, "EARLY DOC OK")

    def testFailedBuildIsNotCached(self):
        """An error while building ``__doc__`` is raised, and not cached."""
        script = r'''
import _jpype
import jpype

fail = True

def wrap(original):
    def build(*args):
        if fail:
            raise RuntimeError("build failed")
        return original(*args)
    return build

_jpype._jclassDoc = wrap(_jpype._jclassDoc)
_jpype.getMethodDoc = wrap(_jpype.getMethodDoc)
jpype.startJVM()
cls = jpype.JClass("java.util.ArrayList")
for obj in (cls, cls.add):
    fail = True
    try:
        obj.__doc__
    except RuntimeError as ex:
        assert str(ex) == "build failed", ex
    else:
        raise AssertionError("no error from %r" % obj)
    fail = False
    assert isinstance(obj.__doc__, str), obj
print("FAILED BUILD OK", flush=True)
'''
        _run(script, "FAILED BUILD OK")


class LazySlotFirstAccessTest(unittest.TestCase):

    def testFirstAccessPublishesOneObject(self):
        """Concurrent first reads of a lazy slot return one object.

        ``__doc__``, ``__annotations__`` and ``__code__`` of a method and
        ``__doc__`` of a class are built on first access.  Every thread racing
        to build one must get the same object, and so must later reads; the
        unsynchronized slots used to hand each racer its own result and keep
        whichever was stored last.
        """
        script = r'''
import threading
import _jpype
import jpype

original_code = _jpype.getMethodCode

def code(method):
    # The code object of a nested function is shared by all its instances.
    # Give each build its own, so that two builds can be told apart.
    func = original_code(method)
    func.__code__ = func.__code__.replace()
    return func

_jpype.getMethodCode = code
jpype.startJVM()
threads_count = 8
barrier = threading.Barrier(threads_count, timeout=30)
errors = []
mismatch = []
# Methods nobody has touched yet in this interpreter: their __doc__,
# __annotations__ and __code__ slots are still empty.
names = ("add", "remove", "contains", "indexOf", "lastIndexOf", "subList",
         "toArray", "removeIf", "retainAll", "ensureCapacity", "trimToSize",
         "replaceAll", "sort", "spliterator", "forEach")
classes = [jpype.JClass(c) for c in ("java.util.ArrayList", "java.util.LinkedList",
                                    "java.util.Vector")]
methods = [getattr(c, n) for c in classes for n in names if hasattr(c, n)]
results = [[None] * threads_count for _ in methods]
class_docs = [[None] * threads_count for _ in classes]

# Build the metadata of another class first, so that the threads race on the
# slots and not on the first use of the reflection methods.
HashMap = jpype.JClass("java.util.HashMap")
HashMap.__doc__
for m in (HashMap.put, HashMap.remove):
    m.__doc__, m.__annotations__, m.__code__

def work(t):
    try:
        # The classes go first: building the __doc__ of a method reads the
        # __doc__ of its class.
        for i, c in enumerate(classes):
            barrier.wait()
            class_docs[i][t] = c.__doc__
        for i, m in enumerate(methods):
            barrier.wait()
            results[i][t] = (m.__doc__, m.__annotations__, m.__code__)
    except BaseException as ex:
        errors.append(ex)
        barrier.abort()

threads = [threading.Thread(target=work, args=(t,)) for t in range(threads_count)]
for t in threads:
    t.start()
for t in threads:
    t.join(120)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
for c, values in zip(classes, class_docs):
    assert isinstance(values[0], str), values[0]
    if any(v is not values[0] for v in values) or c.__doc__ is not values[0]:
        mismatch.append((c.__name__, "__doc__"))
for m, per_thread in zip(methods, results):
    for k, key in enumerate(("__doc__", "__annotations__", "__code__")):
        values = [r[k] for r in per_thread]
        if any(v is not values[0] for v in values):
            mismatch.append((m.__qualname__, key))
        if getattr(m, key) is not values[0]:
            mismatch.append((m.__qualname__, key, "later read"))
assert not mismatch, mismatch[:10]
print("SLOTS OK", len(methods), flush=True)
'''
        _run(script, "SLOTS OK", timeout=300)


class MethodTypeCacheRaceTest(unittest.TestCase):

    def testFirstResolutionIsComplete(self):
        """Concurrent first resolutions of a method see its complete signature.

        Parameter and return types are resolved lazily.  The return type used
        to be published before the parameter types, so a racing thread could
        take the method as resolved and match against no parameters.  Races
        thousands of fresh overload sets; a hit is probabilistic.
        """
        script = r'''
import threading
import jpype

jpype.startJVM()
threads_count = 8
barrier = threading.Barrier(threads_count, timeout=30)
errors = []

# Overload sets whose parameter types were never resolved in this interpreter.
# _matches() resolves them on first use and needs no valid arguments.
pkgs = {
    "java.lang": ("StringBuilder", "StringBuffer", "Character", "Integer", "Long",
                  "Short", "Byte", "Double", "Float", "Math", "StrictMath",
                  "Thread", "ThreadGroup", "ClassLoader", "Runtime", "ProcessBuilder"),
    "java.util": ("ArrayList", "LinkedList", "Vector", "HashMap", "TreeMap", "HashSet",
                  "TreeSet", "ArrayDeque", "PriorityQueue", "Hashtable", "LinkedHashMap",
                  "BitSet", "Calendar", "GregorianCalendar", "Date", "Random", "Scanner",
                  "Locale", "UUID", "Optional", "Objects", "Arrays", "Collections",
                  "StringJoiner", "Properties", "IdentityHashMap", "WeakHashMap",
                  "Formatter", "StringTokenizer", "Base64", "Timer", "EnumSet"),
    "java.io": ("File", "StringReader", "StringWriter", "PrintWriter", "PrintStream",
                "BufferedReader", "ByteArrayOutputStream", "DataOutputStream"),
    "java.math": ("BigInteger", "BigDecimal"),
    "java.util.concurrent": ("ConcurrentHashMap", "ConcurrentLinkedQueue",
                             "CopyOnWriteArrayList", "LinkedBlockingQueue",
                             "ThreadPoolExecutor", "CompletableFuture", "Executors"),
}
methods = []
for pkg, names in pkgs.items():
    for n in names:
        cls = jpype.JClass(pkg + "." + n)
        for attr in sorted(vars(cls)):
            m = vars(cls)[attr]
            if type(m).__name__ == "_JMethod":
                methods.append(m)
args = ("x",)
results = [[None] * threads_count for _ in methods]

def work(t):
    try:
        for i, m in enumerate(methods):
            barrier.wait()
            results[i][t] = m._matches(*args)
    except BaseException as ex:
        errors.append(ex)
        barrier.abort()

threads = [threading.Thread(target=work, args=(t,)) for t in range(threads_count)]
for t in threads:
    t.start()
for t in threads:
    t.join(300)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
bad = [m.__qualname__ for m, r in zip(methods, results)
       if any(v != m._matches(*args) for v in r)]
assert not bad, (len(bad), bad[:10])
print("TYPECACHE OK", len(methods), flush=True)
'''
        _run(script, "TYPECACHE OK", timeout=300)


class ConversionRegistrationRaceTest(unittest.TestCase):

    def testRegisterConversionsWhileResolving(self):
        """Registering a JConversion while other threads resolve overloads.

        The per-class conversion list was a plain std::list that was appended
        to while method calls iterated it.
        """
        script = r'''
import sys
import threading
import jpype

jpype.startJVM(classpath=[sys.argv[1]])
name = "jpype.classhints.Custom"
harness = jpype.JClass("jpype.classhints.ClassHintsTest")

def to_custom(cls, value):
    return jpype.JObject(None, cls)

class Seed:
    pass

jpype.JConversion(name, exact=Seed)(to_custom)
# Resolve the overload once first: concurrent first resolutions of a method
# are a separate race, not the one this test is about.
harness.call(Seed())
writers_done = threading.Event()
registered = []
errors = []
barrier = threading.Barrier(8, timeout=10)

def writer(n):
    try:
        barrier.wait()
        for i in range(500):
            tp = type("T%d_%d" % (n, i), (), {})
            jpype.JConversion(name, exact=tp)(to_custom)
            registered.append(tp)
    except BaseException as ex:
        errors.append(ex)

def reader():
    try:
        barrier.wait()
        while not writers_done.is_set():
            harness.call(Seed())
    except BaseException as ex:
        errors.append(ex)

writers = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
readers = [threading.Thread(target=reader) for _ in range(4)]
for t in writers + readers:
    t.start()
for t in writers:
    t.join(60)
writers_done.set()
for t in readers:
    t.join(60)
assert all(not t.is_alive() for t in writers + readers), "hang"
assert not errors, errors
assert len(registered) == 2000
for tp in registered:
    harness.call(tp())   # every registration must have been kept
print("CONVERSIONS OK", flush=True)
'''
        _run(script, "CONVERSIONS OK", timeout=120)


class ConversionInfoRaceTest(unittest.TestCase):

    def testConversionInfoIsNeverOlderThanTheCall(self):
        """``_conversionInfo()`` lists every conversion registered before it.

        The conversion lists used to be cached as attributes on the shared
        hints object, guarded by a version counter.  Concurrent builders could
        overwrite newer lists with older ones, so a reader got lists missing
        conversions registered before its call.  The lists are now built per
        call and shared with nobody.
        """
        script = r'''
import sys
import threading
import jpype

jpype.startJVM(classpath=[sys.argv[1]])
name = "jpype.classhints.Custom"
Custom = jpype.JClass(name)

def to_custom(cls, value):
    return jpype.JObject(None, cls)

writers_count, readers_count, per_writer = 4, 8, 300
registered = []
stale = []
errors = []
done = threading.Event()
barrier = threading.Barrier(writers_count + readers_count, timeout=30)

def writer(n):
    try:
        barrier.wait()
        for i in range(per_writer):
            tp = type("T%d_%d" % (n, i), (), {})
            jpype.JConversion(name, exact=tp)(to_custom)
            registered.append(tp)   # only after the registration returned
    except BaseException as ex:
        errors.append(ex)

def reader():
    try:
        barrier.wait()
        while not done.is_set():
            before = registered[:len(registered)]
            implicit = Custom._conversionInfo().implicit
            if before and before[-1] not in implicit:
                stale.append(len(before))
    except BaseException as ex:
        errors.append(ex)

writers = [threading.Thread(target=writer, args=(n,)) for n in range(writers_count)]
readers = [threading.Thread(target=reader) for _ in range(readers_count)]
for t in writers + readers:
    t.start()
for t in writers:
    t.join(60)
done.set()
for t in readers:
    t.join(60)
assert all(not t.is_alive() for t in writers + readers), "hang"
assert not errors, errors
assert not stale, "%d reads returned conversion info older than the call" % len(stale)
implicit = Custom._conversionInfo().implicit
assert all(tp in implicit for tp in registered), "final info is missing conversions"
print("CONVERSION INFO OK", flush=True)
'''
        _run(script, "CONVERSION INFO OK", timeout=120)


class HintsPublicationRaceTest(unittest.TestCase):

    def testConversionOnClassBeingBuilt(self):
        """A conversion lookup on a class another thread is still building.

        The class wrapper is published before its post load step assigns the
        hints, so a second thread could find the class while its hints were
        still missing, and the conversion lookup dereferenced them.  Without
        the GIL this crashed in JPHintsConversion::matches.  Loads about 500
        fresh classes on eight threads at once.
        """
        script = r'''
import threading
import jpype

jpype.startJVM()
names = []
for pkg in ("java.util", "java.util.concurrent", "java.time", "java.text",
            "java.nio.file", "java.net", "java.io", "java.security"):
    names += [pkg + "." + n for n in dir(jpype.JPackage(pkg)) if n[:1].isupper()]
errors = []
barrier = threading.Barrier(8, timeout=30)

def worker():
    try:
        barrier.wait()
        for name in names:
            try:
                cls = jpype.JClass(name)
            except Exception:
                continue   # not every listed name is a loadable class
            cls._canConvertToJava(1)
    except BaseException as ex:
        errors.append(ex)

threads = [threading.Thread(target=worker) for _ in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join(120)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
print("HINTS OK", flush=True)
'''
        _run(script, "HINTS OK", timeout=180)

    def testConversionVisibleOnClassBeingBuilt(self):
        """A class must not be visible to other threads before its hints.

        The wrapper used to be published before the post load step assigned
        the hints, so another thread could look the class up, find no hints
        and skip its user conversions: a call then picked another overload
        or raised TypeError.  This also happened with the GIL.  Registers a
        conversion for about 500 classes before they are loaded, then has
        eight threads load them at once and check the conversion applies
        wherever it applies once the class is complete.
        """
        script = r'''
import threading
import jpype

jpype.startJVM()
names = []
for pkg in ("java.util", "java.util.concurrent", "java.time", "java.text",
            "java.nio.file", "java.net", "java.io", "java.security"):
    names += [pkg + "." + n for n in dir(jpype.JPackage(pkg)) if n[:1].isupper()]

class Token(str):
    pass

for name in names:
    jpype.JConversion(name, instanceof=Token)(lambda jcls, obj: None)

token = Token("x")
errors, missed = [], []
barrier = threading.Barrier(8, timeout=30)

def worker():
    try:
        barrier.wait()
        for name in names:
            try:
                cls = jpype.JClass(name)
            except Exception:
                continue   # not every listed name is a loadable class
            if cls._canConvertToJava(token) != "implicit":
                missed.append(name)
    except BaseException as ex:
        errors.append(ex)

threads = [threading.Thread(target=worker) for _ in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join(120)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
# Some classes refuse str on purpose (collections exclude it); count only
# lookups that missed a conversion the finished class does apply.
raced = [n for n in missed
         if jpype.JClass(n)._canConvertToJava(token) == "implicit"]
assert not raced, "conversion missing on %d lookups, e.g. %s" % (
    len(raced), sorted(set(raced))[:5])
print("VISIBLE OK", flush=True)
'''
        _run(script, "VISIBLE OK", timeout=180)


# One fresh interpreter per boxed type, so each first cast of None is raced on
# its own and a failure names the type.
@pytest.mark.parametrize("name", ["Boolean", "Byte", "Short", "Integer", "Long", "Character"])
def test_first_null_cast_keeps_one_singleton(name):
    """Concurrent first casts of None to a boxed type share one singleton.

    Null-ness of the reconstructing boxed types is recognised by identity
    with a cached singleton.  Racing first casts used to replace it, so an
    instance handed out earlier was no longer that singleton and no longer
    compared equal to None.
    """
    script = r'''
import threading
import jpype

jpype.startJVM()
threads_count = 8
cls = jpype.JClass("java.lang.@NAME@")
barrier = threading.Barrier(threads_count, timeout=30)
results = [None] * threads_count
errors = []

def work(t):
    try:
        barrier.wait()
        results[t] = jpype.JObject(None, cls)   # first cast of None
    except BaseException as ex:
        errors.append(ex)
        barrier.abort()

threads = [threading.Thread(target=work, args=(t,)) for t in range(threads_count)]
for t in threads:
    t.start()
for t in threads:
    t.join(60)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
first = jpype.JObject(None, cls)
assert all(v is first for v in results), "several null singletons"
assert all(v == None for v in results), "a null value is not null"   # noqa: E711
print("BOXED OK", flush=True)
'''
    _run(script.replace("@NAME@", name), "BOXED OK", timeout=120)


class ClasspathStartupRaceTest(unittest.TestCase):

    def testAddClassPathDuringStartIsNotLost(self):
        """addClassPath() racing startJVM() must still reach the class loader.

        startJVM snapshots the classpath long before the JVM runs.  A path
        added in between used to be recorded only in the Python list (the
        JVM was "not started yet") and never loaded.
        """
        script = r'''
import sys
import threading
import time
import _jpype
import jpype

added = threading.Event()
original = _jpype.startup

def add():
    jpype.addClassPath(sys.argv[1])
    added.set()

adder = threading.Thread(target=add, daemon=True)

def slow_startup(*args, **kwargs):
    # The classpath has been snapshotted; the JVM is not running yet.  Race
    # an addClassPath() into exactly this window.  Without the fix it
    # completes here (and is lost); with the fix it waits for startJVM.
    adder.start()
    time.sleep(0.2)
    return original(*args, **kwargs)

_jpype.startup = slow_startup
# Start on the main thread: a JVM started from a worker thread hangs at exit.
jpype.startJVM()
adder.join(30)
assert not adder.is_alive(), "addClassPath deadlock"
assert added.is_set()
jpype.JClass("jpype.classhints.ClassHintsTest")  # ClassNotFound without the fix
print("CLASSPATH OK", flush=True)
'''
        _run(script, "CLASSPATH OK")


class ClasspathCustomizerDeadlockTest(unittest.TestCase):

    def testAddClassPathFromCustomizerWhileAnotherThreadAdds(self):
        """addClassPath() must not call Java while holding the classpath lock.

        Loading a path into the running JVM creates class wrappers, which
        takes the type factory monitor.  A customizer runs with that monitor
        held; if it calls addClassPath() while another thread holds the
        classpath lock and waits for the monitor, neither can proceed.
        """
        script = r'''
import sys
import tempfile
import threading
import time
import jpype

in_customizer = threading.Event()
first, second = tempfile.mkdtemp(), tempfile.mkdtemp()

@jpype.JImplementationFor("jpype.classhints.Custom")
class _Customizer:
    def __jclass_init__(cls):
        # Runs with the type factory monitor held.
        in_customizer.set()
        time.sleep(0.5)               # let the other thread enter addClassPath
        jpype.addClassPath(second)

jpype.startJVM(classpath=[sys.argv[1]])
creator = threading.Thread(target=lambda: jpype.JClass("jpype.classhints.Custom"), daemon=True)
creator.start()
assert in_customizer.wait(10), "customizer did not run"
adder = threading.Thread(target=lambda: jpype.addClassPath(first), daemon=True)
adder.start()
creator.join(15)
adder.join(15)
assert not creator.is_alive() and not adder.is_alive(), "classpath deadlock"
paths = jpype.getClassPath(env=False)
assert first in paths and second in paths, paths
print("CLASSPATH OK", flush=True)
'''
        _run(script, "CLASSPATH OK", timeout=60)


# A Java thread that calls shutdownJVM() or startJVM() while the main thread
# shuts the JVM down must get its error at once.  DestroyJavaVM waits for
# that non-daemon thread, so if it blocked on the lifecycle lock the shutdown
# would never return.  "atexit" leaves the shutdown to the exit handler.
@pytest.mark.parametrize("call", ["shutdownJVM", "startJVM"])
@pytest.mark.parametrize("shutdown", ["explicit", "atexit"])
def test_lifecycle_call_from_java_thread_during_shutdown(call, shutdown):
    script = r'''
import sys, time
import jpype
from jpype import JImplements, JOverride

jpype.startJVM()

@JImplements("java.lang.Runnable")
class Late:
    @JOverride
    def run(self):
        time.sleep(1)    # let the main thread enter the shutdown
        try:
            jpype.@CALL@()
        except Exception as ex:
            print("REFUSED", type(ex).__name__, flush=True)

jpype.JClass("java.lang.Thread")(Late()).start()
print("EXITING", flush=True)
if "@SHUTDOWN@" == "explicit":
    jpype.shutdownJVM()
'''
    script = script.replace("@CALL@", call).replace("@SHUTDOWN@", shutdown)
    _run(script, "EXITING", timeout=30)


# An initializer that starts a thread reading or extending the classpath and
# waits for it must not block that thread on the start's classpath lock.
@pytest.mark.parametrize("call", ["getClassPath", "addClassPath"])
def test_initializer_thread_uses_classpath(call):
    script = r'''
import sys, threading
import jpype

done = []

@jpype.onJVMStart
def init():
    def work():
        if "@CALL@" == "addClassPath":
            jpype.addClassPath(sys.argv[1])
        else:
            jpype.getClassPath()
        done.append(True)
    t = threading.Thread(target=work)
    t.start()
    t.join(20)
    assert not t.is_alive(), "initializer thread blocked on the classpath"

jpype.startJVM()
assert done
print("INIT OK", flush=True)
'''
    _run(script.replace("@CALL@", call), "INIT OK", timeout=60)


@pytest.mark.skipif(not hasattr(os, "fork"), reason="needs os.fork")
def test_fork_while_lock_held():
    """A child forked while another thread holds a lifecycle lock can use it.

    The holder does not exist in the child, so a copied lock would never be
    released there.
    """
    script = r'''
import os, signal, threading, warnings
import jpype, jpype._core, jpype._classpath

warnings.simplefilter("ignore", DeprecationWarning)   # fork with threads
held, release = threading.Event(), threading.Event()

def hold():
    with jpype._core._jvm_lock, jpype._classpath._classpath_lock:
        held.set()
        release.wait()

t = threading.Thread(target=hold)
t.start()
held.wait()
pid = os.fork()
if pid == 0:
    signal.alarm(10)       # a hang kills the child instead of the test
    jpype.getClassPath()
    assert jpype._core._jvm_lock.acquire(blocking=False)
    os._exit(0)
release.set()
t.join()
_, status = os.waitpid(pid, 0)
assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, status
print("FORK OK", flush=True)
'''
    _run(script, "FORK OK", timeout=60)
