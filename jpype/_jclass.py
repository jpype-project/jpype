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
import copy
import typing

import _jpype
from ._pykeywords import pysafe
from . import _jcustomizer

__all__ = ['JClass', 'JInterface', 'JOverride']


def _javaName(name, escape=False):
    """Spell a java.lang.String holding a Java name as a Python str.

    A Java name may hold an unpaired UTF-16 surrogate, which ``str()`` of a
    Java String rejects.  A str, which is what a name is when the JVM was
    started with ``convertStrings=True``, is returned as it is.  Otherwise the
    name is built from its UTF-16 code units, so a member name is exact, the
    same as ``__name__`` of the member.  With ``escape`` the surrogate is
    written as a ``\\udXXXX`` escape instead, the spelling a Python type name
    has.
    """
    if name is None:
        return None
    if isinstance(name, str):
        # With convertStrings=True a name is already a Python str.
        text = name
    else:
        units = [ord(c) for c in name.toCharArray()]
        text = b"".join(u.to_bytes(2, "little") for u in units).decode(
            "utf-16-le", "surrogatepass")
    if escape:
        text = text.encode("utf-8", "backslashreplace").decode("utf-8")
    return text


def _canonicalName(cls):
    """Spell the canonical name of a java.lang.Class as a Python str, escaping
    an unpaired surrogate as ``_javaName`` does for a class name."""
    return str(_javaName(cls.getCanonicalName(), True))


def JOverride(*args, **kwargs):
    """Annotation to denote a method as overriding a Java method.

    This annotation applies to customizers, proxies, and extensions
    to Java classes. Apply it to methods to mark them as implementing
    or overriding Java methods.  Keyword arguments are passed to the
    corresponding implementation factory.

    Args:
      sticky=bool: Applies a customizer method to all derived classes.

    """
    # Check if called bare
    if len(args) == 1 and callable(args[0]):
        object.__setattr__(args[0], "__joverride__", {})
        return args[0]
     # Otherwise apply arguments as needed

    def modifier(method):
        object.__setattr__(method, "__joverride__", kwargs)
        return method
    return modifier


class JClassMeta(type):
    def __instancecheck__(self, other):
        return type(other) == _jpype._JClass


def _lookupUninitialized(name):
    """Find a class by name without initializing it.

    Returns the ``java.lang.Class``, or the name unchanged if there is no such
    class or the JVM is not running, so that the lookup that follows reports it.
    """
    if not _jpype.isStarted():
        return name
    found = _jpype.JPypeContext.getTypeManager().lookupByName(name, False)
    return name if found is None else found


class JClass(_jpype._JClass, metaclass=JClassMeta):
    """Meta class for all Java class instances.

    When called as an object, JClass will contruct a new Java class wrapper.

    All Python wrappers for Java classes derive from this type.
    To test if a Python class is a Java wrapper use
    ``isinstance(obj, jpype.JClass)``.

    Args:
      className (str): name of a Java type.

    Keyword Args:
      loader (java.lang.ClassLoader): specifies a class loader to use
        when creating a class.
      initialize (bool): If true the class will be loaded and initialized.
        Otherwise, static members will be uninitialized.

    Returns:
      JavaClass: a new wrapper for a Java class

    Raises:
      TypeError: if the component class is invalid or could not be found.
    """
    # Returns a wrapper class created at runtime for the Java class.
    def __new__(cls, jc, loader=None, initialize=True) -> typing.Any:
        if isinstance(jc, str) and not jc.endswith(">"):
            if loader:
                jc = _jpype._java_lang_Class.forName(jc, initialize, loader)
            elif not initialize:
                # Without a loader the name lookup below always
                # initializes the class, so look the name up here with
                # initialization off.  This handles the names that
                # Class.forName does not (inner classes written with dots,
                # JNI style names, arrays and primitives).  If the name is
                # not found, the lookup below reports it.
                jc = _lookupUninitialized(jc)

        # Handle generics
        if isinstance(jc, str) and jc.endswith(">"):
            i = jc.find("<")
            params = jc[i + 1:-1]
            name = jc[:i]
            if not initialize:
                name = _lookupUninitialized(name)
            ret = _jpype._getClass(name)
            acceptParams = len(ret.class_.getTypeParameters())
            if acceptParams == 0:
                raise TypeError(
                    "Java class '%s' does not take parameters" % (ret.__name__))
            nparams = len(params.split(',')) if params else 0
            if nparams > 0 and nparams != acceptParams:
                raise TypeError(
                    "Java generic class '%s' length mismatch" % (ret.__name__))
            return ret

        # Pass to class factory to create the type
        return _jpype._getClass(jc)

    def __class_getitem__(cls, index):
        # enables JClass[1] to get a Class[]
        return JClass("java.lang.Class")[index]


class JInterface(_jpype._JObject, internal=True):
    """A meta class for all Java Interfaces.

    ``JInterface`` is serves as the base class for any Java class that is
    a pure interface without implementation. It is not possible to create
    a instance of a Java interface.

    Example:

    .. code-block:: python

       if isinstance(java.util.function.Function, jpype.JInterface):
          print("is interface")

    """
    pass


def _jclassPre(name, bases, members):
    # Correct keyword conflicts with Python
    m = list(members.items())
    for k, v in m:
        k2 = pysafe(k)
        if k2 != k:
            del members[k]
            # Remove unmappable functions
            if k2:
                members[k2] = v

    # Apply customizers
    hints = _jcustomizer.getClassHints(name)
    hints.applyCustomizers(name, bases, members)
    return name, tuple(bases), members


# The first failure of each class whose post load step raised, by name.
_failedClasses: "dict[str, BaseException]" = {}


def _jclassHints(name, *args):
    # Called by the native hook with the class's name; the hints are attached
    # before the class becomes visible to other threads.
    return _jcustomizer.getClassHints(name)


def _jclassPost(res, *args):
    try:
        _jclassPostImpl(res)
    except BaseException as ex:
        # The class is cached and can't be withdrawn.  The native side marks
        # it failed; keep the first error so every later lookup raises it.
        _failedClasses.setdefault(res.__name__, ex)
        raise


def _jclassFailed(name):
    # Called when a class that failed to complete is looked up again.
    first = _failedClasses.get(name)
    message = "Java class '%s' failed to initialize" % name
    if first is None:
        raise RuntimeError(message)
    # Raise a copy of the first error with its traceback.  Raising the stored
    # object again would add every lookup to its traceback, and threads
    # looking the class up at once would all write that one object.
    try:
        err = copy.copy(first)
    except Exception:
        # Not copyable (e.g. keyword-only constructor arguments).
        raise RuntimeError(message) from first
    err.__cause__ = first.__cause__
    err.__suppress_context__ = first.__suppress_context__
    raise err.with_traceback(first.__traceback__)


def _jclassPostImpl(res):
    # Post customizers
    # The hints were attached by the native hook before the class was
    # published (see _jclassHints).
    hints = _jcustomizer.getClassHints(res.__name__)
    hints.applyInitializer(res)

    # Attach public inner classes we find
    #   Due to bootstrapping, we must wait until java.lang.Class is defined
    #   before we can access the class structures.
    if _jpype._java_lang_Class:
        for cls in res.class_.getDeclaredClasses():
            if cls.getModifiers() & 1 == 0:
                continue
            wrapper = _jpype.JClass(cls)
            res._customize(_javaName(cls.getSimpleName()), wrapper)


def _jclassDoc(cls):
    """Generator for JClass.__doc__ property

    Parameters:
       cls (JClass): class to document.

    Returns:
      The doc string for the class.
    """
    out = []
    if not hasattr(cls, "__javadoc__"):
        jde = JClass("org.jpype.javadoc.JavadocExtractor")()
        jd = jde.getDocumentation(cls.class_)
        if jd is not None:
            setattr(cls, "__javadoc__", jd)
            if jd.description is not None:
                out.append(str(jd.description))
            if jd.ctors is not None:
                out.append(str(jd.ctors))
            return "".join(out)
    setattr(cls, "__javadoc__", None)
    from textwrap import TextWrapper
    jclass = cls.class_
    out.append("Java class '%s'" % _javaName(jclass.getName(), True))
    out.append("")

    sup = jclass.getSuperclass()
    if sup:
        out.append("    Extends:")
        out.append("        %s" % _javaName(sup.getName(), True))
        out.append("")

    intfs = jclass.getInterfaces()
    if intfs:
        out.append("    Interfaces:")
        words = ", ".join([_canonicalName(i) for i in intfs])
        wrapper = TextWrapper(initial_indent=' ' * 8,
                              subsequent_indent=' ' * 8)
        out.extend(wrapper.wrap(words))
        out.append("")

    ctors = jclass.getDeclaredConstructors()
    if ctors:
        exceptions = []
        name = _javaName(jclass.getSimpleName(), True)
        ctordecl = []
        for ctor in ctors:
            modifiers = ctor.getModifiers()
            if not modifiers & 1:
                continue
            params = ", ".join([_canonicalName(i)
                                for i in ctor.getParameterTypes()])
            ctordecl.append("    * %s(%s)" % (name, params))
            exceptions.extend(ctor.getExceptionTypes())
        if ctordecl:
            out.append("  Constructors:")
            out.extend(ctordecl)
            out.append("")
        if exceptions:
            out.append("  Raises:")
            for exc in set(exceptions):
                out.append("    %s: from java" % _canonicalName(exc))
            out.append("")

    fields = jclass.getDeclaredFields()
    if fields:
        fielddesc = []
        for field in fields:
            modifiers = field.getModifiers()
            if not modifiers & 1:
                continue
            fieldInfo = []
            if modifiers & 16:
                fieldInfo.append("final")
            if modifiers & 8:
                fieldInfo.append("static")
            if field.isEnumConstant():
                fieldInfo.append("enum constant")
            else:
                fieldInfo.append("field")
            fielddesc.append("    %s (%s): %s" % (_javaName(field.getName()),
                                                  _javaName(field.getType().getName(), True),
                                                  " ".join(fieldInfo)))
        if fielddesc:
            out.append("  Attributes:")
            out.extend(fielddesc)
            out.append("")

    return "\n".join(out)


# Install module hooks
_jpype.JClass = JClass
_jpype.JInterface = JInterface
_jpype._jclassDoc = _jclassDoc
_jpype._jclassPre = _jclassPre
_jpype._jclassPost = _jclassPost
_jpype._jclassFailed = _jclassFailed
_jpype._jclassHints = _jclassHints
