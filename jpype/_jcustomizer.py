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
import threading
from threading import Lock

import _jpype

__all__ = ['JImplementationFor', 'JConversion']

# Member types that are copied from the prototype
_jcopymembers = (str, property, staticmethod, classmethod)


def JConversion(cls, exact=None, instanceof=None, attribute=None, excludes=None):
    """ Decorator to define a method as a converted a Java type.

    Whenever a method resolution is called the JPype internal rules
    are applied, but this may be insufficient.  If only a
    single method requires modification then a class customizer can
    be applied.  But if many interfaces require the same conversion
    than a user conversion may be a better option.

    To add a user conversion define a method which take the requested
    Java type as the first argument, the target object to be converted
    as the second argument and returns a Java object or Java proxy that
    matches the required type.  If the type is not a Java type then
    a TypeError will be raised.  This method is only evaluated
    after the match has been determine prior to calling.

    Care should be used when defining a user conversion. If example
    if one has an interface that requires a specific class and you
    want it to take a Python string, then a user conversion can
    do that.  On the other hand, if you define a generic converter
    of any Python object to a Java string, then every interface
    will attempt to call the conversion method whenever a Java string
    is being matched, which can cause many methods to potentially
    become ambiguous.

    Conversion are not inherited. If the same converter needs to
    apply to multiple types, then multiple decorators can
    be applied to the same method.

    Args:
      cls(str, JClass): The class that will be produced by this
        conversion.
      exact(type): This conversion applies only to objects that have
        a type exactly equal to the argument.
      instanceof(type or protocol): This conversion applies to 
        any object that passes isinstance(obj, type).
      attribute(str): This conversion applies to any object that has
        passes hasattr(obj, arg). (deprecated)
      excludes(type): Prevents a conversion for a specified type.
        Can be used to prevent a specific type from being converted.
        For example, to prevent maps or strings from passing 
        a check for Sequence.  Exclusions are applied before all 
        other user specified conversions.
    """
    hints = getClassHints(cls)
    if excludes is not None:
        hints._excludeConversion(excludes)

    def customizer(func=None):
        if exact is not None:
            hints._addTypeConversion(exact, func, True)
        if instanceof is not None:
            hints._addTypeConversion(instanceof, func, False)
        if attribute is not None:
            hints._addAttributeConversion(attribute, func)
        return func
    return customizer


def JImplementationFor(clsname, base=False):
    """ Decorator to define an implementation for a class.

    Applies to a class which will serve as a prototype as for the Java class
    wrapper.  If it is registered as a base class, then the class must
    derive from JObject.  Otherwise, the methods are copied from
    the prototype to the Java class wrapper.

    The method ``__jclass_init__(cls)`` will be called with the constructed
    class as the argument.  This call is used to set methods for all classes
    that derive from the specified class.  Use ``jclass._customize()`` to
    alter the class methods.  If it raises while a class is being created,
    that class fails permanently: the first error is raised again by every
    later lookup of the class.

    Using the prototype class as a base class is used mainly to support
    classes which must be derived from a Python type by design.  Use
    of a base class will produce a RuntimeError if the class has already
    been created.

    For non-base class customizers, the customizer will be applied
    retroactively if the class is already created.  Conflicts are
    resolved by the last customizer applied.

    Args:
      clsname (str): name of java class.
      base (bool, optional): if True this will be a base class.
        Default is False.

    """
    if not isinstance(clsname, str):
        raise TypeError("ImplementationFor requires a java classname string")

    def customizer(cls):
        hints = getClassHints(clsname)
        if base:
            hints.registerClassBase(cls)
        else:
            hints.registerClassImplementation(clsname, cls)
        return cls
    return customizer


def _applyStickyMethods(cls, sticky):
    for method in sticky:
        attr = getattr(method, '__joverride__')
        rename = attr.get('rename', None)
        name = method.__name__
        if rename:
            # Only capture/rename an "original" the first time cls sees a
            # sticky override of this method - i.e. while cls's own dict
            # still holds the real (unwrapped) Java method. On any later
            # pass (a second sticky customizer applied to the same
            # target, or inheriting an already-wrapped ancestor's slot)
            # cls's own dict entry is no longer a real _JMethod but a
            # previously-installed wrapper; capturing that as "the
            # original" makes the wrapper call itself once installed,
            # producing infinite recursion (jpype-project/jpype#1473).
            # Leaving the existing rename target alone preserves the
            # true original captured on the first pass.
            orig = cls.__dict__.get(name, None)
            if isinstance(orig, _jpype._JMethod):
                cls._customize(rename, orig)
        cls._customize(name, method)


def _applyCustomizerImpl(members, proto, sticky, inits, setter):
    """ (internal) Apply a customizer to a class.

    This "borrows" methods from a prototype class.
    Current behavior is:
     - Copy any string or property.
     - Copy any callable applying @JOverride
       if applicable with conflict renaming.
     - Copy __new__ method.

    """
    for p, v in proto.__dict__.items():
        if callable(v) or isinstance(v, _jcopymembers):
            # Apply JOverride annotation
            attr = getattr(v, '__joverride__', None)
            if attr is not None:
                if attr.get('sticky', False):
                    sticky.append(v)
                    continue
                # Apply rename
                rename = attr.get('rename', "_" + p)
                if p in members and isinstance(members[p], (_jpype._JField, _jpype._JMethod)):
                    setter(rename, members[p])
            if p == '__jclass_init__':
                # Collected and chained by the caller rather than copied
                # directly: when more than one customizer for the same
                # target defines its own __jclass_init__ (or one does and
                # a sticky method also needs one synthesized), a plain
                # setter(p, v) here lets whichever proto is processed
                # last silently overwrite every earlier one instead of
                # composing them (jpype-project/jpype#1476).
                inits.append(v)
                continue
            setter(p, v)


def _applyAll(cls, method):
    applied = set()
    todo = [cls]
    while todo:
        c = todo.pop(0)
        if c in applied:
            continue
        todo.extend(c.__subclasses__())
        applied.add(c)
        method(c)


def _runOnce(method):
    """ (internal) Wrap a hook so that it runs once for each class. """
    done = set()
    lock = threading.Lock()

    def run(cls):
        with lock:
            if cls in done:
                return
            done.add(cls)
        method(cls)
    return run


def _applyCustomizerPost(cls, proto):
    """ (internal) Customize a class after it has been created """
    sticky = []
    inits = []
    _applyCustomizerImpl(cls.__dict__, proto, sticky, inits,
                         lambda p, v: cls._customize(p, v))

    # A class created while the walk below is under way runs the hook at its
    # creation (through the chain installed here) and is then found by the
    # walk as well.  Run the hook once for each class.
    if len(inits) > 0:
        inits = [_runOnce(m) for m in inits]

    # Merge sticky/inits into the existing __jclass_init__. This has to
    # chain the class's *current* __jclass_init__ (whatever a prior
    # registration - up front or itself retroactive - already installed
    # here), not just this proto's own hook: cls itself was already
    # finalized by the time this runs, so any class created *after* this
    # registration reaches __jclass_init__ only through cls's dict entry,
    # and overwriting it outright would silently drop every earlier
    # registration's sticky methods and __jclass_init__ hooks for such
    # classes (jpype-project/jpype#1476).
    if len(sticky) > 0 or len(inits) > 0:
        prev = cls.__dict__.get('__jclass_init__', None)

        def init(cls):
            if prev:
                prev(cls)
            for m in inits:
                m(cls)
            if len(sticky) > 0:
                _applyStickyMethods(cls, sticky)
        cls._customize('__jclass_init__', init)

    # Apply a customizer to all derived classes, in the same order a class
    # created later gets: the hooks, then the sticky methods.
    if len(inits) > 0:
        _applyAll(cls, inits[0])
    if len(sticky) > 0:
        def stick(c):
            # Only Java classes, like a class created later: a class defined
            # in Python inherits the sticky method unless it defines the
            # method itself.
            if getattr(c, 'class_', None) is not None:
                _applyStickyMethods(c, sticky)
        _applyAll(cls, stick)


class JClassHints(_jpype._JClassHints):
    """ ClassHints holds class customizers and conversions.

    These items can be defined before the JVM is created.
    """

    def __init__(self):
        self.bases = []
        self.implementations = []
        self.instantiated = False
        self._registration_lock = Lock()
        self._implementation_count = None

    def registerClassBase(self, base):
        """ (internal) Add an implementation for a class

        Use @JImplementationFor(cls, base=True) to access this.

        """
        with self._registration_lock:
            if self._implementation_count is not None:
                raise TypeError(
                    "Base classes must be added before class is created")
            self.bases.append(base)

    def registerClassImplementation(self, classname, proto):
        """ (internal) Add an implementation for a class

        Use @JImplementationFor(cls) to access this.
        """
        with self._registration_lock:
            self.implementations.append(proto)
            instantiated = self.instantiated

        # Do not hold the lock while looking up the class or calling hooks.
        if instantiated:
            _applyCustomizerPost(_jpype.JClass(classname), proto)

    def applyCustomizers(self, name, bases, members):
        """ (internal) Called by JClass and JArray to customize a newly created class."""
        with self._registration_lock:
            extra_bases = self.bases.copy()
            implementations = self.implementations.copy()
            self._implementation_count = len(implementations)

        for b in extra_bases:
            bases.insert(0, b)

        module = name.rsplit('.', 1)
        if len(module) == 2:
            members['__module__'] = module[0]

        sticky = []
        inits = []
        for proto in implementations:
            _applyCustomizerImpl(members, proto, sticky, inits,
                                 lambda p, v: members.__setitem__(p, v))

        if len(sticky) > 0 or len(inits) > 0:
            def init(cls):
                for m in inits:
                    m(cls)
                if len(sticky) > 0:
                    _applyStickyMethods(cls, sticky)
            members['__jclass_init__'] = init

    def applyInitializer(self, cls):
        """ (internal) Called after the class is created to apply any customizations
        required by inherited parents.
        """
        try:
            if hasattr(cls, '__jclass_init__'):
                init = []
                for base in cls.__mro__:
                    if '__jclass_init__' in base.__dict__:
                        init.insert(0, base.__dict__['__jclass_init__'])
                for func in init:
                    func(cls)

            # Apply implementations registered after applyCustomizers took its
            # snapshot. Registrations during these hooks are drained in the next
            # pass, before new ones start applying themselves retroactively.
            while True:
                with self._registration_lock:
                    pending = self.implementations[self._implementation_count:]
                    if not pending:
                        self.instantiated = True
                        return
                    self._implementation_count += len(pending)
                for proto in pending:
                    _applyCustomizerPost(cls, proto)
        except BaseException:
            # The native wrapper marks the class failed and retains its error.
            with self._registration_lock:
                self.instantiated = True
            raise


_class_hints_lock = Lock()


def getClassHints(name):
    if isinstance(name, _jpype._JClass):
        name = name.__name__
    with _class_hints_lock:
        hints = _jpype._hints.get(name, None)
        if not hints:
            hints = JClassHints()
            _jpype._hints[name] = hints
        return hints


_jpype._hints = {}
getClassHints("java.lang.IndexOutOfBoundsException").registerClassBase(
    IndexError)
getClassHints("java.lang.NullPointerException").registerClassBase(
    ValueError)
