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
from __future__ import annotations

import atexit
import functools
from importlib import import_module as _import_module
import os
from pathlib import Path
import sys
import threading
import typing

import _jpype
from . import types as _jtypes
from . import _classpath
from . import _jcustomizer
from . import _jinit
from . import _pykeywords

from ._jvmfinder import *

# This import is required to bootstrap importlib, _jpype uses importlib.util
# but on some systems it may not load properly from C.  To make sure it gets
# loaded properly we are going to force the issue even through we don't
# use it in this module.  (Do not remove)
from importlib import util as _util  # noqa

__all__ = [
    'isJVMStarted', 'startJVM', 'shutdownJVM',
    'getDefaultJVMPath', 'getJVMVersion', 'isThreadAttachedToJVM', 'attachThreadToJVM',
    'detachThreadFromJVM', 'synchronized',
    'JVMNotFoundException', 'JVMNotSupportedException', 'JVMNotRunning',
    'JPypeDeprecationWarning'
]


class JVMNotRunning(RuntimeError):
    pass


class JPypeDeprecationWarning(FutureWarning):
    """ Warns about a JPype feature that will be removed or will change.

    It derives from ``FutureWarning`` rather than ``DeprecationWarning``, so
    Python shows it by default, also when JPype is called from inside a
    library.  The default filter ``ignore::DeprecationWarning`` would hide a
    ``DeprecationWarning`` subclass.

    It is caught by ``pytest.deprecated_call()`` and by filters on
    ``FutureWarning``.  To silence only JPype's deprecations::

        import warnings
        warnings.filterwarnings("ignore", category=jpype.JPypeDeprecationWarning)
    """

_jedi_lock = threading.Lock()


# Where jedi keeps the descriptor types it may read while completing on live
# objects: jedi 0.16 and later, then 0.12 to 0.15.
_JEDI_ACCESS_MODULES = ("jedi.inference.compiled.access",
                        "jedi.evaluate.compiled.access")


def _register_jedi():
    # Activate jedi tab completion.  jedi reads a descriptor of a live object
    # only if its type is in ALLOWED_DESCRIPTOR_ACCESS.  Without JPype's
    # method and field types there, completion stops after the first
    # attribute whenever jedi runs without unsafe executions (jedi 0.19
    # with allow_unsafe_interpreter_executions = False).  Adding to jedi's
    # global tuple is a read-modify-write, so it runs under a lock and only
    # adds what is missing; jedi's own caches are not thread-safe, so
    # completions from several threads must still be serialized by the
    # caller.
    with _jedi_lock:
        for module in _JEDI_ACCESS_MODULES:
            try:
                access = _import_module(module)
            except ImportError:
                continue  # no jedi, or another version
            break
        else:
            return
        current = getattr(access, "ALLOWED_DESCRIPTOR_ACCESS", None)
        if current is None:
            return  # if jedi moves things again, we just move on
        current = tuple(current)
        missing = tuple(t for t in (_jpype._JMethod, _jpype._JField)
                        if t not in current)
        if missing:
            access.ALLOWED_DESCRIPTOR_ACCESS = current + missing


if 'jedi' in sys.modules:
    _register_jedi()

if typing.TYPE_CHECKING:
    _PathOrStr = typing.Union[str, os.PathLike]


# See http://scottlobdell.me/2015/04/decorators-arguments-python/
def deprecated(*args):
    """ Marks a function a deprecated when used as decorator.

    The first call warns with :class:`JPypeDeprecationWarning`.
    """
    def func2(*args, **kwargs):
        import warnings
        if not func2._warned:
            warnings.warn(func2._warning % (func2._real.__module__, func2._real.__name__),
                          category=JPypeDeprecationWarning, stacklevel=2)
        func2._warned = True
        return func2._real(*args, **kwargs)

    if isinstance(args[0], str):
        def decorate(func):
            func2.__name__ = func.__name__
            func2.__doc__ = func.__doc__
            func2._warned = False
            func2._real = func
            func2._warning = "%s.%s is deprecated, use {0} instead".format(
                args[0])
            return func2
        return decorate
    else:
        func = args[0]
        func2.__name__ = func.__name__
        func2.__doc__ = func.__doc__
        func2._warned = False
        func2._real = func
        func2._warning = "%s.%s is deprecated"
        return func2


def isJVMStarted():
    """ True if the JVM is currently running."""
    # TODO This method is horribly named.  It should be named isJVMRunning as
    # isJVMStarted would seem to imply that the JVM was started at some
    # point without regard to whether it has been shutdown.
    #
    return _jpype.isStarted()


def _getOption(args, var, sep=None, keep=False):
    """ Get an option and remove it from the current jvm arguments list """
    for i, v in enumerate(args):
        if not isinstance(v, str):
            continue
        _, _, value = v.partition('%s=' % var)
        if value:
            if not keep:
                del args[i]
            if sep is not None:
                return value.split(sep)
            return value
    return []


def _expandWildcard(entry: str) -> typing.List[str]:
    """ Return the jar files for a class path entry that ends with ``*`` """
    import glob
    folder = entry[:len(entry) - len(os.path.basename(entry))]
    # The name of an existing folder is not a pattern, even with a "[" in it.
    pattern = glob.escape(folder) if os.path.isdir(folder) else folder
    return glob.glob(pattern + entry[len(folder):] + '.jar')


def _expandClassPath(
    classpath: typing.Union[typing.Sequence[_PathOrStr],
                            _PathOrStr, None] = None
) -> typing.List[str]:
    """
    Return a classpath which represents the given tuple of classpath specifications
    """
    out: list[str] = []
    if isinstance(classpath, (str, os.PathLike)):
        classpath = (classpath,)
    try:
        # Convert anything iterable into a tuple.
        classpath = tuple(classpath)  # type: ignore[arg-type]
    except TypeError:
        raise TypeError("Unknown class path element")

    for element in classpath:
        try:
            pth = os.fspath(element)
        except TypeError as err:
            raise TypeError(
                "Classpath elements must be strings or Path-like") from err

        if isinstance(pth, bytes):
            # In the future we may allow this to support Paths which are undecodable.
            # https://docs.python.org/3/howto/unicode.html#unicode-filenames.
            raise TypeError("Classpath elements must be strings or Path-like")

        # Java splits the class path at each separator, so one string can
        # hold several entries, each with its own wildcard.
        entries = pth.split(_classpath._SEP)
        if not any(entry.endswith('*') for entry in entries):
            out.append(pth)
            continue
        for entry in entries:
            if entry.endswith('*'):
                out.extend(_expandWildcard(entry))
            else:
                # Java reads an empty entry as the current directory.
                out.append(entry or os.curdir)
    return out


_JVM_started = False

# Serializes JVM lifecycle operations.  These are process-global: a start must
# not race another start or a shutdown, even on GIL builds where the thread can
# switch during the Python-side setup before _jpype.startup is called.  The
# lock is reentrant because startJVM calls getClassPath() and user JVM
# initializers may call back into JPype.
_jvm_lock = threading.RLock()


def _jvm_locked(func):
    """Run a lifecycle function with the process-wide JVM lock held."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with _jvm_lock:
            return func(*args, **kwargs)
    return wrapper


# True while startJVM holds the classpath lock for its start.  Guarded by
# _jvm_lock.
_start_holds_classpath = False


def _checkCanStart():
    if _jpype.isStarted():
        raise OSError('JVM is already started')
    if _JVM_started:
        raise OSError('JVM cannot be restarted')


def _releaseStartClassPathLock():
    """Let getClassPath() and addClassPath() run again during a start.

    Called just before the JVM initializers run: an initializer may start a
    thread that reads the classpath and wait for it.  By then the JVM and
    java.lang.Class are up, so addClassPath() hands a path straight to the
    class loader.  Releasing earlier, right after _jpype.startup(), would let
    an addClassPath() run before _java_lang_Class is set and fail the start.
    """
    global _start_holds_classpath
    if _start_holds_classpath:
        _start_holds_classpath = False
        _classpath._classpath_lock.release()


def _jvm_start_locked(func):
    """Run startJVM with the lifecycle and classpath locks held.

    startJVM snapshots the classpath long before the JVM is running.  An
    addClassPath() from another thread in between would see the JVM as not
    started, record the path only in _CLASSPATHS, and the path would never
    reach the class loader.  Holding the classpath lock until the JVM is up
    makes addClassPath() wait, so it then loads the path directly.  Lock
    order is always JVM lock, then classpath lock (getClassPath/addClassPath
    only ever take the latter).

    The start checks also run before the lock is taken.  A Java thread that
    calls startJVM() while the main thread shuts the JVM down must get its
    error at once: DestroyJavaVM waits for that thread, so blocking it on
    the lock would hang the shutdown.  They run again under the lock, for
    two starts that race.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        global _start_holds_classpath
        _checkCanStart()
        with _jvm_lock:
            if _start_holds_classpath:
                # Reentered on the starting thread; the lock is held already.
                return func(*args, **kwargs)
            _classpath._classpath_lock.acquire()
            _start_holds_classpath = True
            try:
                return func(*args, **kwargs)
            finally:
                _releaseStartClassPathLock()
    return wrapper


def _resetLocksAfterFork():
    # A thread of the parent may have held a lock when another thread
    # forked; in the child that thread is gone and the lock never frees.
    global _jvm_lock, _start_holds_classpath
    _jvm_lock = threading.RLock()
    _start_holds_classpath = False
    _classpath._classpath_lock = threading.RLock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_resetLocksAfterFork)


def interactive():
    return bool(getattr(sys, 'ps1', sys.flags.interactive))


def _findTemp():  # pragma: no cover
    dirlist = []
    # Mirror Python tempfile with a check for ascii
    for envname in 'TMPDIR', 'TEMP', 'TMP':
        dirname = os.getenv(envname)
        if dirname and dirname.isascii():
            dirlist.append(dirname)
    if os.name == 'nt':
        for dirname in [os.path.expanduser(r'~\AppData\Local\Temp'),
                        os.path.expandvars(r'%SYSTEMROOT%\Temp'),
                        r'c:\temp', r'c:\tmp', r'\temp', r'\tmp']:
            if dirname and dirname.isascii():
                dirlist.append(dirname)
    else:
        dirlist.extend(['/tmp', '/var/tmp', '/usr/tmp'])

    name = str(os.getpid())
    for d in dirlist:
        p = Path("%s/%s" % (d, name))
        try:
            p.touch()
            p.unlink()
        except Exception:
            continue
        return d
    raise RuntimeError("Unable to find non-ansii path.")


@_jvm_start_locked
def startJVM(
    *jvmargs: str,
    jvmpath: typing.Optional[_PathOrStr] = None,
    classpath: typing.Union[typing.Sequence[_PathOrStr],
                            _PathOrStr, None] = None,
    ignoreUnrecognized: bool = False,
    convertStrings: bool = False,
    interrupt: bool = not interactive(),
    minimum_version: typing.Optional[str] = None,
) -> None:
    """
    Starts a Java Virtual Machine.  Without options it will start
    the JVM with the default classpath and jvmpath.

    The default classpath is determined by ``jpype.getClassPath()``.
    The default jvmpath is determined by ``jpype.getDefaultJVMPath()``.

    Parameters:
     *jvmargs (Optional, str[]): Arguments to give to the JVM.
        The first argument may be the path to the JVM.

    Keyword Arguments:
      jvmpath (str, PathLike):  Path to the jvm library file,
        Typically one of (``libjvm.so``, ``jvm.dll``, ...)
        Using None will apply the default jvmpath.
      classpath (str, PathLike, [str, PathLike]): Set the classpath for the JVM.
        A string can hold several entries separated by ``os.pathsep``.  An
        entry ``folder/*`` stands for all jar files in the folder.
        This will override any classpath supplied in the arguments
        list. A value of None will give no classpath to JVM.
      ignoreUnrecognized (bool): Option to ignore
        invalid JVM arguments. Default is False.  If an argument starts
        with ``--enable-native-access`` and the JDK cannot be identified
        as 21 or later, this is set to True for that call, so any other
        invalid argument is ignored as well rather than raising.
      convertStrings (bool): Option to force Java strings to
        cast to Python strings. This option is to support legacy code
        for which conversion of Python strings was the default. This
        will globally change the behavior of all calls using
        strings, and a value of True is NOT recommended for newly
        developed code.
      interrupt (bool): Option to install ^C signal handlers.
        If True then ^C will stop the process, else ^C will
        transfer control to Python rather than halting.  If
        not specified will be False if Python is started as
        an interactive shell.

    Raises:
      OSError: if the JVM cannot be started or is already running.
      TypeError: if a keyword argument conflicts with the positional arguments.

     """

# Code for 1.6
#    modulepath: typing.Union[typing.Sequence[_PathOrStr], _PathOrStr, None] = None,

    _checkCanStart()

    # Convert to list
    jvm_args: list[str] = list(jvmargs)

    # JVM path
    if jvm_args:
        # jvm is the first argument the first argument is a path or None
        if jvm_args[0] is None or (isinstance(jvm_args[0], str) and not jvm_args[0].startswith('-')):
            if jvmpath:
                raise TypeError('jvmpath specified twice')
            jvmpath = jvm_args[0]
            jvm_args = jvm_args[1:]

    if not jvmpath:
        jvmpath = getDefaultJVMPath()
    else:
        # Allow the path to be a PathLike.
        jvmpath = os.fspath(jvmpath)

    # Handle strings and list of strings.
    extra_jvm_args: list[str] = []

    # Classpath handling
    old_classpath = _getOption(jvm_args, "-Djava.class.path", _classpath._SEP)
    if old_classpath:
        # Old style, specified in the arguments
        if classpath is not None:
            # Cannot apply both styles, conflict
            raise TypeError('classpath specified twice')
        classpath = old_classpath
    elif classpath is None:
        # Not specified at all, use the default classpath.
        classpath = _classpath.getClassPath()

# todo: this should be activated now.
# Code for 1.6 release when we add module support
#    # Modulepath handling
#    old_modulepath = _getOption(jvm_args, "--module-path", _classpath._SEP)
#    if old_modulepath:
#        # Old style, specified in the arguments
#        if modulepath is not None:
#            # Cannot apply both styles, conflict
#            raise TypeError('modulepath specified twice')
#        modulepath = old_modulepath
#    if modulepath is not None:
#        mp = _classpath._SEP.join(_expandClassPath(modulepath))
#        extra_jvm_args += ['--module-path=%s'%mp ]

    # Get the support library
    support_lib_p = Path(__file__).resolve().parent.parent / "org.jpype.jar"
    if not support_lib_p.exists():  # pragma: no cover
        raise RuntimeError(
            f"Unable to find org.jpype.jar support library at {support_lib_p}")
    # convert to string for passing to JVM instantiation.
    support_lib = str(support_lib_p)

    system_class_loader = _getOption(
        jvm_args, "-Djava.system.class.loader", keep=True)

    java_class_path = _expandClassPath(classpath)
    java_class_path.append(support_lib)
    java_class_path = list(filter(len, java_class_path))
    classpath = _classpath._SEP.join(java_class_path)
    tmp = None

    # Make sure our module is always on the classpath
    if not classpath.isascii():
        if system_class_loader:
            # https://bugs.openjdk.org/browse/JDK-8079633?jql=text%20~%20%22ParseUtil%22
            raise ValueError(
                "system classloader cannot be specified with non ascii characters in the classpath")

        # If we are not installed on an ascii path then we will need to copy the jar to a new location
        if not support_lib.isascii(): # pragma: no cover
            import tempfile
            import shutil
            fd, path = tempfile.mkstemp(dir=_findTemp())
            if not path.isascii():
                raise ValueError("Unable to find ascii temp directory.")
            shutil.copyfile(support_lib, path)
            support_lib = path
            tmp = path
            os.close(fd)
            # Don't remove

        # ok, setup the jpype system classloader and add to the path after startup
        # this guarentees all classes have the same permissions as they did in the past
        from urllib.parse import quote
        extra_jvm_args += [
            '-Djava.system.class.loader=org.jpype.JPypeClassLoader',
            '-Djava.class.path=%s' % support_lib,
            '-Djpype.class.path=%s' % quote(classpath),
            '-Xshare:off'
        ]
    else:
        # no problems
        extra_jvm_args += ['-Djava.class.path=%s' % classpath]

    try:
        import locale
        # Gather a list of locale settings that Java may override (excluding LC_ALL)
        categories = [getattr(locale, i) for i in dir(
            locale) if i.startswith('LC_') and i != 'LC_ALL']
        # Keep the current locale settings, else Java will replace them.
        prior = [locale.getlocale(i) for i in categories]
        # Start the JVM
        _jpype.startup(jvmpath, tuple(jvm_args + extra_jvm_args),
                       ignoreUnrecognized, convertStrings, interrupt, tmp)
        # Collect required resources for operation
        initializeResources(
            worker_started=threading.current_thread() is not threading.main_thread()
        )
        # Restore locale
        for i, j in zip(categories, prior):
            try:
                locale.setlocale(i, j)
            except locale.Error:
                pass  # best-effort restore; a category we can't restore isn't fatal

        if minimum_version is not None:
            version = _jpype.JClass("java.lang.System").getProperty("java.version")
            from packaging.version import parse
            v1 = parse(minimum_version)
            v2 = parse(str(version))
            if v1 > v2:
                err = "Version of JVM is less than minimum requested. (%s<%s, path=%s)" % (v2, v1, jvmpath)
                raise RuntimeError(err)
            
    except RuntimeError as ex:
        source = str(ex)
        if "UnsupportedClassVersion" in source:
            import re
            match = re.search(r"([0-9]+)\.[0-9]+", source)
            if match:
                version = int(match.group(1)) - 44
                raise RuntimeError(
                    f"{jvmpath} is older than required Java version {version}") from ex
        raise

    # Under PEP 810 global lazy imports (python -X lazy_imports=all) a bare
    # "import jpype.imports" is deferred until the name is used, so the Java
    # import hook would never be installed.  Load it now if it was requested.
    if "jpype.imports" in getattr(sys, "lazy_modules", ()):
        from . import imports  # noqa: F401


@_jvm_locked
def initializeResources(*, worker_started=False):
    global _JVM_started
    _jpype._java_lang_Class = None
    _jpype._java_lang_Object = _jpype.JClass("java.lang.Object")
    _jpype._java_lang_Throwable = _jpype.JClass("java.lang.Throwable")
    _jpype._java_lang_Exception = _jpype.JClass("java.lang.Exception")
    _jpype._java_lang_Class = _jpype.JClass("java.lang.Class")
    _jpype._java_lang_String = _jpype.JClass("java.lang.String")

    _jpype._java_lang_RuntimeException = _jpype.JClass(
        "java.lang.RuntimeException")

    # Preload needed classes
    _jpype._java_lang_Boolean = _jpype.JClass("java.lang.Boolean")
    _jpype._java_lang_Byte = _jpype.JClass("java.lang.Byte")
    _jpype._java_lang_Character = _jpype.JClass("java.lang.Character")
    _jpype._java_lang_Short = _jpype.JClass("java.lang.Short")
    _jpype._java_lang_Integer = _jpype.JClass("java.lang.Integer")
    _jpype._java_lang_Long = _jpype.JClass("java.lang.Long")
    _jpype._java_lang_Float = _jpype.JClass("java.lang.Float")
    _jpype._java_lang_Double = _jpype.JClass("java.lang.Double")

    # Bind types
    _jpype.JString.class_ = _jpype._java_lang_String
    _jpype.JObject.class_ = _jpype._java_lang_Object
    _jtypes.JBoolean.class_ = _jpype._java_lang_Boolean.TYPE
    _jtypes.JByte.class_ = _jpype._java_lang_Byte.TYPE
    _jtypes.JChar.class_ = _jpype._java_lang_Character.TYPE
    _jtypes.JShort.class_ = _jpype._java_lang_Short.TYPE
    _jtypes.JInt.class_ = _jpype._java_lang_Integer.TYPE
    _jtypes.JLong.class_ = _jpype._java_lang_Long.TYPE
    _jtypes.JFloat.class_ = _jpype._java_lang_Float.TYPE
    _jtypes.JDouble.class_ = _jpype._java_lang_Double.TYPE
    _jtypes.JBoolean._hints = _jcustomizer.getClassHints("boolean")
    _jtypes.JByte._hints = _jcustomizer.getClassHints("byte")
    _jtypes.JChar._hints = _jcustomizer.getClassHints("char")
    _jtypes.JShort._hints = _jcustomizer.getClassHints("short")
    _jtypes.JInt._hints = _jcustomizer.getClassHints("int")
    _jtypes.JLong._hints = _jcustomizer.getClassHints("long")
    _jtypes.JFloat._hints = _jcustomizer.getClassHints("float")
    _jtypes.JDouble._hints = _jcustomizer.getClassHints("double")

    # Table for automatic conversion to objects "JObject(value, type)"
    _jpype._object_classes = {}
    # These need to be deprecated so that we can support casting Python objects
    _jpype._object_classes[bool] = _jpype._java_lang_Boolean
    _jpype._object_classes[int] = _jpype._java_lang_Long
    _jpype._object_classes[float] = _jpype._java_lang_Double
    _jpype._object_classes[str] = _jpype._java_lang_String
    _jpype._object_classes[type] = _jpype._java_lang_Class
    _jpype._object_classes[object] = _jpype._java_lang_Object
    _jpype._object_classes[_jpype._JClass] = _jpype._java_lang_Class
    _jpype._object_classes[_jtypes.JBoolean] = _jpype._java_lang_Boolean
    _jpype._object_classes[_jtypes.JByte] = _jpype._java_lang_Byte
    _jpype._object_classes[_jtypes.JChar] = _jpype._java_lang_Character
    _jpype._object_classes[_jtypes.JShort] = _jpype._java_lang_Short
    _jpype._object_classes[_jtypes.JInt] = _jpype._java_lang_Integer
    _jpype._object_classes[_jtypes.JLong] = _jpype._java_lang_Long
    _jpype._object_classes[_jtypes.JFloat] = _jpype._java_lang_Float
    _jpype._object_classes[_jtypes.JDouble] = _jpype._java_lang_Double
    _jpype._object_classes[type(None)] = _jpype._java_lang_Object
    _jpype._object_classes[_jpype.JString] = _jpype._java_lang_String

    # Set up table of automatic conversions of Python primitives
    # this table supports "JArray(type)"
    _jpype._type_classes = {}
    _jpype._type_classes[bool] = _jtypes.JBoolean
    _jpype._type_classes[int] = _jtypes.JLong
    _jpype._type_classes[float] = _jtypes.JDouble
    _jpype._type_classes[str] = _jpype._java_lang_String
    _jpype._type_classes[type] = _jpype._java_lang_Class
    _jpype._type_classes[object] = _jpype._java_lang_Object
    _jpype._type_classes[_jpype.JString] = _jpype._java_lang_String
    _jpype._type_classes[_jpype.JObject] = _jpype._java_lang_Object
    _jpype._type_classes[_jpype.JClass] = _jpype._java_lang_Class
    # JDK 21+ waits for the thread that created the JVM, even when that
    # Python thread has already finished. A worker is not the thread that
    # can shut down JPype, so give it the same daemon attachment as other
    # Python workers, before running any user initializers on it. Keep the
    # Java name ("main") and the context class loader of the original
    # attachment, so only the daemon flag changes.
    if worker_started and getJVMVersion()[0] >= 21:
        thread = _jpype.JClass("java.lang.Thread")
        current = thread.currentThread()
        name = current.getName()
        loader = current.getContextClassLoader()
        _jpype.detachThreadFromJVM()
        _jpype.attachThreadAsDaemon()
        current = thread.currentThread()
        current.setName(name)
        current.setContextClassLoader(loader)

    _releaseStartClassPathLock()
    _jinit.runJVMInitializers()

    _jpype.JClass('org.jpype.JPypeKeywords').setKeywords(
        list(_pykeywords._KEYWORDS))

    _jpype.JPypeContext = _jpype.JClass('org.jpype.JPypeContext').getInstance()
    _jpype.JPypeClassLoader = _jpype.JPypeContext.getClassLoader()

    # Everything succeeded so started is now true.
    _JVM_started = True


def shutdownJVM():
    """ Shuts down the JVM.

    This method shuts down the JVM and disables access to existing
    Java objects. Due to limitations in the JPype, it is not possible to
    restart the JVM after being terminated.
    """
    import jpype.config
    # Checked before the lock: a Java thread (a shutdown hook, or one that
    # DestroyJavaVM waits for) must get this error at once rather than wait
    # for a shutdown that in turn waits for it.
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("Shutdown must be called from main thread")
    with _jvm_lock:
        if _jpype.isStarted():
            _jpype.JPypeContext.freeResources = jpype.config.free_resources
        _jpype.shutdown(jpype.config.destroy_jvm, False)


# In order to shutdown cleanly we need the reference queue stopped
# otherwise, we can experience a crash if a Java thread is waiting
# for the GIL.
def _JTerminate():
    try:
        import jpype.config
        # We are exiting anyway so no need to free resources
        if jpype.config.onexit:
            # Never block interpreter shutdown on a daemon thread that may
            # have been frozen while holding the lifecycle lock.  If the lock
            # is busy, that thread is already starting or stopping the JVM.
            if _jvm_lock.acquire(blocking=False):
                try:
                    _jpype.shutdown(jpype.config.destroy_jvm, False)
                finally:
                    _jvm_lock.release()
    except RuntimeError:
        pass  # we are exiting anyway, nothing to do about a shutdown failure here


# Android has no shutdownJVM()/_jpype.shutdown at all (DVM can't be
# stopped mid-process, see doc/android.rst).  The JVM outlives Python there,
# so stop just the reference queue at exit; otherwise its worker thread can
# release Python objects while the interpreter is finalizing.  Like the
# desktop hook, it is skipped when jpype.config.onexit is False.
def _JStopReferenceQueue():
    try:
        import jpype.config
        if jpype.config.onexit and _jpype.isStarted():
            _jpype.JClass('org.jpype.ref.JPypeReferenceQueue').getInstance().stopWorker()
    except Exception:
        pass  # we are exiting anyway


atexit.register(_JTerminate if hasattr(_jpype, 'shutdown') else _JStopReferenceQueue)


@deprecated("java.lang.Thread.isAttached")
def isThreadAttachedToJVM():
    """ Checks if a thread is attached to the JVM.

    Python automatically attaches threads when a Java method is called.
    This creates a resource in Java for the Python thread. This method
    can be used to check if a Python thread is currently attached so that
    it can be disconnected prior to thread termination to prevent leaks.

    Returns:
      True if the thread is attached to the JVM, False if the thread is
      not attached or the JVM is not running.
    """
    return _jpype.isThreadAttachedToJVM()


@deprecated("java.lang.Thread.attach")
def attachThreadToJVM():
    """ Attaches a thread to the JVM.

    The function manually connects a thread to the JVM to allow access to
    Java objects and methods. JPype automatically attaches when a Java
    resource is used, so a call to this is usually not needed.

    Raises:
      RuntimeError: If the JVM is not running.
    """
    _jpype.attachThreadToJVM()


@deprecated("java.lang.Thread.detach")
def detachThreadFromJVM():
    """ Detaches a thread from the JVM.

    This function detaches the thread and frees the associated resource in
    the JVM. For codes making heavy use of threading this should be used
    to prevent resource leaks. The thread can be reattached, so there
    is no harm in detaching early or more than once. This method cannot fail
    and there is no harm in calling it when the JVM is not running.
    """
    _jpype.detachThreadFromJVM()


def synchronized(obj):
    """ Creates a resource lock for a Java object.

    Produces a monitor object. During the lifespan of the monitor Java
    will not be able to acquire a thread lock on the object. This will
    prevent multiple threads from modifying a shared resource.

    This should always be used as part of a Python ``with`` startment.

    Arguments:
        obj: A valid Java object shared by multiple threads.

    Example:

    .. code-block:: python

      with synchronized(obj):
         # modify obj values

      # lock is freed when with block ends

    """
    return _jpype._JMonitor(obj)


def getJVMVersion():
    """ Get the JVM version if the JVM is started.

    This function can be used to determine the version of the JVM. It is
    useful to help determine why a Jar has failed to load.

    Returns:
      A typle with the (major, minor, revison) of the JVM if running.
    """
    if not _jpype.isStarted():
        return (0, 0, 0)

    import re
    runtime = _jpype.JClass('java.lang.Runtime')
    version = runtime.class_.getPackage().getImplementationVersion()

    # Java 9+ has a version method
    if not version:
        version = runtime.version()
    version = (re.match("([0-9.]+)", str(version)).group(1))
    return tuple([int(i) for i in version.split('.')])


@_jcustomizer.JImplementationFor("java.lang.Runtime")
class _JRuntime(object):
    # We need to redirect hooks so that we control the order
    def addShutdownHook(self, thread):
        return _jpype.JClass("org.jpype.JPypeContext").getInstance().addShutdownHook(thread)

    def removeShutdownHook(self, thread):
        return _jpype.JClass("org.jpype.JPypeContext").getInstance().removeShutdownHook(thread)


_jpype.JVMNotRunning = JVMNotRunning
_jpype.JPypeDeprecationWarning = JPypeDeprecationWarning
