Changelog
=========

This changelog *only* contains changes from the *first* pypi release (0.5.4.3) onwards.

Latest Changes:

.. towncrier release notes start

- **1.8.0 - 2026-11-29**

  - Features

    - Added fallback conversion path for JArray.of() to support non-primitive types like JString, enabling conversion of numpy string arrays. (`#953 <https://github.com/jpype-project/jpype/issues/953>`__)

    - Improved implicit conversion from Python primitives to Java boxed types (Integer, Long, Short, Double, Float). (`#1098 <https://github.com/jpype-project/jpype/issues/1098>`__)

    - JPype now runs end-to-end on Android for the first time, verified via a
      new project-local build/test harness (``project/android/``, see
      ``doc/android_build.rst``) that cross-compiles ``_jpype`` for Android,
      packages it into a minimal app, and runs it on an emulator. Getting
      there required fixing seven real bugs, all in shared ``native/``,
      ``native/jpype_module/``, or ``jpype/`` sources (not worked around in
      the harness):

      - ``PyJPModule_bootstrap()`` (the Android entry point) was missing the
        exception-handling wrapper (``JP_PY_TRY``/``JP_PY_CATCH``) present on
        every other module entry point, so a failure inside it threw a C++
        exception straight across the C-linkage boundary into CPython
        instead of becoming a catchable Python exception - an
        uncaught-exception abort (``SIGABRT``) instead of a normal error.
        This is #1257 itself.
      - ``AttachCurrentThread``/``AttachCurrentThreadAsDaemon`` used a cast
        correct for desktop JNI headers but incompatible with Android's NDK
        ``jni.h``, which declares the same functions with a different
        parameter type - native/ didn't even compile against the NDK
        without this.
      - Two ``native/jpype_module`` Java sources
        (``JPypeContext.getHeapMemory()``, ``JPypeUtilities``'s sealed-class
        detection) used :jobj:`java.lang.management`/:jobj:`MethodHandleProxies <java.lang.invoke.MethodHandleProxies>`,
        neither available on Android's platform API - replaced with portable
        equivalents that work identically on desktop and Android.
      - A required Java source file (``Reflector0``, used to get a
        correctly-shaped Java stack frame for invoking caller-sensitive
        methods) was missing from the Android build entirely, since it lives
        outside the source tree JPype's own build normally compiles from.
      - :jobj:`ClassLoader.getSystemClassLoader() <java.lang.ClassLoader.getSystemClassLoader()>` - used to work around JPMS
        module-boundary restrictions during JPype's late class-loading on a
        desktop JVM launch - returns a stub on Android that can't see the
        app's own classes at all, unlike desktop where JPype's own JVM launch
        flags make it work. Fixed Android-only; an earlier unconditional
        attempt at this same fix regressed two desktop tests.
      - The Android bootstrap path never marked the native context as
        running, so every Java call immediately after a successful bootstrap
        failed with a spurious "JVM is not running" error.
      - An :obj:`atexit` shutdown hook assumed a function Android never
        registers, producing a harmless but noisy ignored exception on every
        process exit. (`#1257 <https://github.com/jpype-project/jpype/issues/1257>`__)

    - :obj:`jpype.dbapi2` closes out several long-standing TODO items:
      added :obj:`Connection.isolation_level <jpype.dbapi2.Connection.isolation_level>` (an extension property wrapping
      :jobj:`java.sql.Connection.get/setTransactionIsolation() <java.sql.Connection>`, with new
      ``TRANSACTION_NONE``/``TRANSACTION_READ_UNCOMMITTED``/
      ``TRANSACTION_READ_COMMITTED``/``TRANSACTION_REPEATABLE_READ``/
      ``TRANSACTION_SERIALIZABLE`` constants) and a default adapter for
      :obj:`decimal.Decimal` parameters (adapted into :jobj:`java.math.BigDecimal`,
      matching the existing read-side ``getBigDecimal`` -> :obj:`decimal.Decimal`
      converter -- previously passing a plain :obj:`decimal.Decimal` as a query
      parameter raised ``InterfaceError: no setter found for 'Decimal'``).
      Also removed dead/unreachable code in the non-batch ``executemany()``
      fallback path. (`#1491 <https://github.com/jpype-project/jpype/issues/1491>`__)

    - Added Python 3.15 to the test and release matrix. (`#1492 <https://github.com/jpype-project/jpype/issues/1492>`__)

    - Binary wheels for more platforms.  New in this release:

      - Python 3.15 for Linux (x86_64, aarch64, i686), Windows (amd64) and
        macOS (universal2), and free-threaded Python 3.15t for Linux (where
        importing JPype turns the GIL back on, see the bug fixes);
      - Python 3.8 and 3.9 for Linux aarch64 and i686 (before: x86_64 only).

      macOS now gets only the universal2 wheels (macOS 11 and later, Apple
      Silicon and Intel); the separate ``macosx_14_0_x86_64`` wheels are gone,
      pip installs the universal2 wheel on Intel Macs as well.  Every wheel is
      now tested with the test suite before upload; before, the Linux wheels
      were only checked to import. (`#1605 <https://github.com/jpype-project/jpype/issues/1605>`__)

    - The release files are now built by GitHub Actions and published to PyPI
      as a Trusted Publisher, without an API token.  Each file carries an
      attestation (PEP 740) that links it to the ``jpype-project/jpype``
      workflow run that built it; PyPI shows this provenance on the file's
      page. (`#1605 <https://github.com/jpype-project/jpype/issues/1605>`__)

    - Added :obj:`jpype.JPypeDeprecationWarning`, the category for JPype deprecations.  It derives from :obj:`FutureWarning` so that it is shown by default, also when JPype is called from inside a library; :obj:`DeprecationWarning` is hidden there.  The existing deprecations (``attachThreadToJVM``, ``detachThreadFromJVM``, ``isThreadAttachedToJVM``, and :obj:`JObject <jpype.JObject>` with a Python type) now use it and are therefore visible.  Silence only JPype's deprecations with ``warnings.filterwarnings("ignore", category=jpype.JPypeDeprecationWarning)``. (`#1599 <https://github.com/jpype-project/jpype/issues/1599>`__)

  - Bug fixes

    - **Free-threaded Python: JPype no longer claims to be safe without the
      GIL.**  Since 1.5.1, JPype declared to free-threaded Python (3.13t,
      3.14t) that ``_jpype`` can run without the GIL, and we published
      free-threaded wheels for 1.5.1 to 1.7.1.  That was wrong: JPype is not thread safe
      without the GIL, and using it from several threads at once can crash the
      process or corrupt data.  Our tests did not exercise JPype from many
      threads in parallel, so they did not catch it.  We are sorry for
      shipping support that did not work and for the trouble it may have
      caused.

      From 1.8.0 on, importing JPype on a free-threaded Python turns the GIL
      back on (Python prints a ``RuntimeWarning`` about it), so JPype behaves as
      on a regular Python.  Please do not override this with ``PYTHON_GIL=0``.
      If you stay on an older version with a free-threaded Python, start it with
      ``PYTHON_GIL=1`` (or ``python -X gil=1``).  Working free-threading
      support is planned for JPype 1.9 (`#1515 <https://github.com/jpype-project/jpype/pull/1515>`__).

    - Fixed ambiguous overload resolution for bytearray between byte[] and char[]. (`#598 <https://github.com/jpype-project/jpype/issues/598>`__)

    - Fixed overloaded methods from multiple interfaces not being detected. (`#844 <https://github.com/jpype-project/jpype/issues/844>`__)

    - Fixed JArray constructor ignoring slice bounds when creating from sliced array. (`#845 <https://github.com/jpype-project/jpype/issues/845>`__)

    - Fixed annotation and interface methods using incorrect JNI call type. (`#880 <https://github.com/jpype-project/jpype/issues/880>`__)

    - Added jdk.zipfs module dependency to module-info for proper jlink/jdeps detection. (`#908 <https://github.com/jpype-project/jpype/issues/908>`__)

    - Fixed :obj:`jpype.addClassPath() <jpype.addClassPath>` called after :obj:`startJVM() <jpype.startJVM>` not being
      picked up by :jobj:`java.sql.DriverManager`: unlike an ordinary
      :jobj:`ServiceLoader <java.util.ServiceLoader>` consumer, :jobj:`DriverManager <java.sql.DriverManager>` scans
      ``META-INF/services/java.sql.Driver`` providers exactly once, the first
      time it is touched, and never rescans, so a JDBC driver jar added to the
      classpath afterward was otherwise invisible even though the class
      itself loaded fine. JPype's classloader now force-initializes any
      driver listed in a newly added jar's ``META-INF/services/java.sql.Driver``
      so its self-registering static initializer runs, matching what
      :jobj:`DriverManager <java.sql.DriverManager>` would have seen had the jar been present from the
      start. (`#914 <https://github.com/jpype-project/jpype/issues/914>`__)

    - Fixed Javadoc extraction (:obj:`help() <help>`/``__doc__`` on Java classes) being
      silently broken on JDK 17+: an unhandled ``<wbr>`` tag (used by JDK 21+'s
      javadoc output to hint line-wraps in long signatures) crashed extraction
      outright, and a ``https:`` typo in the external-link check caused every
      reference to a JDK platform class to render as a mangled path instead of
      a clean link, since JDK 12+ auto-links platform classes to
      https://docs.oracle.com even without an explicit ``-link`` argument.
      Also fixed a related double-rendering bug for ``<a><code>...</code></a>``
      links exposed by the above fix. (`#963 <https://github.com/jpype-project/jpype/issues/963>`__, `#1116 <https://github.com/jpype-project/jpype/issues/1116>`__)

    - Fixed type mismatch in JavadocExtractor causing help() to fail on Java classes. (`#1149 <https://github.com/jpype-project/jpype/issues/1149>`__)

    - Fixed ``_jpype._JClass.__doc__``/``_jpype._JMethod.__doc__`` (i.e.
      accessed on those metaclasses directly, not on one of their instances)
      returning the raw internal getset descriptor object instead of a string
      or :obj:`None`. This tripped up full-module introspection tools such as
      ``mypy``'s ``stubgen --inspect-mode``, which expect ``__doc__`` to
      always be :obj:`str`-or-:obj:`None`. Root cause: CPython's own
      :obj:`type.__doc__` getter has a heap-type fallback that looks ``__doc__``
      up directly in the type's own ``__dict__`` and invokes its descriptor
      protocol unbound (``obj=NULL``), which for a plain getset descriptor
      just returns the descriptor itself rather than calling the getter. (`#1213 <https://github.com/jpype-project/jpype/issues/1213>`__)

    - Fixed :obj:`@JImplements <jpype.JImplements>` proxies throwing :jobj:`UndeclaredThrowableException <java.lang.reflect.UndeclaredThrowableException>`
      when falling back to an unoverridden Java ``default`` interface method
      that takes any arguments (e.g. a default method with a
      ``Collection<T>`` parameter). ``JPypeProxy.invoke()`` built the
      :jobj:`MethodType <java.lang.invoke.MethodType>` used to look up the default implementation from only
      the method's return type, silently dropping its parameter types, so
      ``findSpecial()`` looked for a nonexistent zero-argument overload.
      Every existing default-method test happened to use a zero-argument
      method, which is why this went unnoticed. (`#1256 <https://github.com/jpype-project/jpype/issues/1256>`__)

    - Fixed :obj:`startJVM() <jpype.startJVM>` printing a "restricted method" / native access
      warning on JDK 22+ (``java.lang.System::load has been called ... in an
      unnamed module``). JPype now probes the JVM's supported JNI version
      before launch and, on JDK 21+, defaults to passing
      ``--enable-native-access=ALL-UNNAMED`` unless the caller already
      specified their own ``--enable-native-access`` option; on older JDKs
      any user-supplied ``--enable-native-access`` option is dropped rather
      than causing a hard failure. (`#1310 <https://github.com/jpype-project/jpype/issues/1310>`__)

    - Fixed :obj:`startJVM() <jpype.startJVM>` raising an uninformative ``"Can't find org.jpype.jar
      support library"`` error when ``org.jpype.jar`` fails to load because the
      running JVM is too old to support it (e.g. Java 8, since JPype 1.6.0's
      classfile target requires Java 11+). The underlying
      :jobj:`UnsupportedClassVersionError <java.lang.UnsupportedClassVersionError>` was being discarded, which also silently
      disabled the existing friendlier "JVM is older than required Java
      version" diagnostic in ``jpype._core``, since that diagnostic depends on
      seeing the real exception text. (`#1312 <https://github.com/jpype-project/jpype/issues/1312>`__)

    - Fixed crash when calling isinstance(obj, JException) before JVM starts or after JVM shutdown. (`#1329 <https://github.com/jpype-project/jpype/issues/1329>`__)

    - Fixed caching issue with method overloading for functors. (`#1366 <https://github.com/jpype-project/jpype/issues/1366>`__)

    - Fixed instability in threading for method dispatch. (`#1366 <https://github.com/jpype-project/jpype/issues/1366>`__)

    - Fixed overloading ambiguity issue. (`#1371 <https://github.com/jpype-project/jpype/issues/1371>`__)

    - Fixed memory leak with int and float conversions. (`#1379 <https://github.com/jpype-project/jpype/issues/1379>`__)

    - Fixed issue with library loading on Chinese systems. (`#1380 <https://github.com/jpype-project/jpype/issues/1380>`__)

    - Fixed classpath directories/jars containing a "+" character having it
      silently converted to a space on import, corrupting the resolved
      resource path. (`#1413 <https://github.com/jpype-project/jpype/issues/1413>`__)

    - Fixed a rare crash where Python's cyclic garbage collector firing
      while a Python exception was mid-unwind through the reverse-bridge
      C++ layer could corrupt the in-flight exception. (`#1415 <https://github.com/jpype-project/jpype/issues/1415>`__)

    - Fixed a GC refcount-accounting bug in the internal Java-class metaclass
      where `tp_traverse`/`tp_clear` did not chain to `type`'s own
      implementation. (`#1445 <https://github.com/jpype-project/jpype/issues/1445>`__)

    - Fixed heap corruption when boxing large `JLong`/`JInt`/`JShort`/`JByte`/`JBoolean`
      values on Python 3.8-3.11, caused by a fixed-offset allocator layout
      assumption colliding with CPython's own implicit `__dict__` slot for
      variable-length int subclasses. (`#1445 <https://github.com/jpype-project/jpype/issues/1445>`__)

    - Fixed a random segmentation fault at JVM shutdown when Python tooling
      (such as pytest's built-in faulthandler plugin) restored pre-JVM signal
      handlers over HotSpot's, leaving safepoint polls in compiled code
      unserviced.  JPype now snapshots the JVM's fault handlers at startup,
      reinstates them before shutdown if they were replaced, and restores the
      pre-JVM handlers once the JVM is destroyed, making the JVM's lifetime
      signal-handler transparent on POSIX systems. (`#1448 <https://github.com/jpype-project/jpype/issues/1448>`__)

    - Fixed a segmentation fault when a Python proxy (e.g. implementing
      :jobj:`Runnable <java.lang.Runnable>`) was invoked from a *daemon* Java thread and was still
      blocked inside its Python callback when :obj:`shutdownJVM() <jpype.shutdownJVM>` ran.
      ``DestroyJavaVM()`` only waits for non-daemon Java threads, so shutdown
      would complete - freeing every internal class/context resource - while
      that thread was still parked underneath it; releasing the callback
      afterwards resumed execution on top of a destroyed JVM. JPype now
      detects this in the native proxy dispatcher as soon as the callback
      returns, warns to stderr, and gets the thread off the JVM permanently
      (hard-terminated where safe, parked forever otherwise) instead of
      letting it touch freed state. (`#1458 <https://github.com/jpype-project/jpype/issues/1458>`__)

    - Fixed infinite recursion in ``@JOverride(sticky=True, rename=...)``
      customizers (used internally by e.g. ``JList.remove``) when a second
      sticky customizer targets a class/interface jpype has already
      customized this way. The rename step captured whatever was currently
      in the class's own attribute slot as "the original method" without
      checking it was still a real (unwrapped) Java method; on a second
      pass that slot already held the first customizer's wrapper, so the
      wrapper ended up calling itself once installed. (`#1473 <https://github.com/jpype-project/jpype/issues/1473>`__)

    - Fixed a class/interface customizer (:obj:`@JImplementationFor <jpype.JImplementationFor>`) registered
      *after* its target already has instances silently dropping every
      earlier customizer's sticky methods and explicit ``__jclass_init__``
      hooks for any subclass created afterward - the retroactive-registration
      path overwrote the target's merged ``__jclass_init__`` outright
      instead of chaining onto it. Classes created before the later
      registration were unaffected, which is what made this easy to miss. (`#1476 <https://github.com/jpype-project/jpype/issues/1476>`__)

    - Fixed a reference leak in Java-implementing-Python proxies
      (:obj:`@JImplements <jpype.JImplements>`/:obj:`JProxy <jpype.JProxy>`): the first time a proxy instance was
      passed to Java, if :jobj:`java.lang.reflect.Proxy.newInstance() <java.lang.reflect.Proxy>` (or the
      weak-reference bookkeeping right after it) failed for any reason, the
      Python instance's refcount was left permanently incremented with no
      way to release it. Found via a new leak-detection sweep harness
      (``test/jpypetest/leaksweep.py``, run via ``make -f project/dev.mk
      leak-sweep``) combined with fault injection. (`#1486 <https://github.com/jpype-project/jpype/issues/1486>`__)

    - Fixed a JVM thread-attachment leak: any native thread that calls into
      Java without first calling ``jpype.attachThreadToJVM()`` gets
      implicitly attached on its first call (so it doesn't have to be
      explicit for simple cases), but nothing previously detached that
      thread from the JVM when it later exited -- ``detachCurrentThread()``
      only ran on an explicit ``jpype.detachThreadFromJVM()`` call. Any
      short-lived native thread that touched Java at all (e.g. a Python
      :obj:`threading.Thread` worker calling :obj:`jpype.synchronized() <jpype.synchronized>` once and
      exiting) permanently leaked its JVM-side thread attachment. Fixed
      with a per-thread destructor (POSIX TLS / Windows FLS) that
      auto-detaches on thread exit regardless of whether the thread called
      JPype again beforehand. Found via a new leak-detection sweep harness
      (``test/jpypetest/leaksweep.py``, run via ``make -f project/dev.mk
      leak-sweep``). (`#1486 <https://github.com/jpype-project/jpype/issues/1486>`__)

    - Fixed a native reference-count leak in ``PyJPProxy_dealloc``: every
      :obj:`@JImplements <jpype.JImplements>`-decorated class is a CPython heap type, and instance
      creation implicitly holds a reference on it that must be released on
      deallocation. That release was missing, so any code defining an
      :obj:`@JImplements <jpype.JImplements>` class inside a loop (a fresh callback class per
      iteration, or a factory function) permanently leaked one class object
      per call. Found via a new leak-detection sweep harness
      (``test/jpypetest/leaksweep.py``, run via ``make -f project/dev.mk
      leak-sweep``). (`#1486 <https://github.com/jpype-project/jpype/issues/1486>`__)

    - Fixed a leaked and broken synthetic traceback chain when converting a
      Java exception's stack trace to Python: ``tb_create()`` built one
      traceback frame per Java stack-trace element but always linked
      ``tb_next`` to :obj:`None` instead of the previous frame, so only the
      innermost frame was ever visible on ``.__traceback__.tb_next`` and
      every earlier frame's traceback+frame object pair leaked outright.
      Java exceptions raised into Python now expose their full stack trace
      via the normal traceback chain, and no longer leak. Found via the
      same leak-detection sweep harness. (`#1486 <https://github.com/jpype-project/jpype/issues/1486>`__)

    - Fixed a reference leak when implicitly converting a plain Python
      callable (a function, lambda, or bound method) to a Java functional
      interface -- e.g. ``JObject(lambda x: x, "java.util.function.
      Function")``, or passing a plain callable where Java code expects a
      functional interface. If the underlying Java-side proxy construction
      failed for any reason, the Python callable's refcount was left
      permanently incremented with no way to release it. Same underlying
      cause and fix technique as the proxy-creation leak below. (`#1486 <https://github.com/jpype-project/jpype/issues/1486>`__)

    - Fixed :obj:`jpype.dbapi2` calling :jobj:`PreparedStatement.getParameterMetaData() <java.sql.PreparedStatement.getParameterMetaData()>`
      even for statements executed with no parameters, which some strict JDBC
      drivers reject for statements containing no parameter markers.
      Parameterless ``execute()``/``executemany()`` calls, as well as
      parameterless ``callproc()`` calls, no longer inspect parameter
      metadata at all. (`#1489 <https://github.com/jpype-project/jpype/issues/1489>`__)

    - :obj:`jpype.dbapi2`'s default parameter-setter lookup
      (:obj:`SETTERS_BY_TYPE <jpype.dbapi2.SETTERS_BY_TYPE>`) now falls back to matching against the
      :jobj:`java.sql.Array`/:jobj:`Blob <java.sql.Blob>`/:jobj:`Clob <java.sql.Clob>`/:jobj:`NClob <java.sql.NClob>`/:jobj:`SQLXML <java.sql.SQLXML>`/:jobj:`Ref <java.sql.Ref>`/
      :jobj:`RowId <java.sql.RowId>` interfaces when a value's exact class isn't registered
      directly.  Previously, passing a value fetched from one of these
      column types back in as a parameter (e.g. copying a ``BLOB`` from one
      table to another) always failed with ``InterfaceError: no setter
      found for '...'``, because such values come back from the driver as
      a vendor-specific concrete class implementing the interface, never
      the interface itself. (`#1491 <https://github.com/jpype-project/jpype/issues/1491>`__)

    - :obj:`jpype.dbapi2` now converts ``TIME_WITH_TIMEZONE``/
      ``TIMESTAMP_WITH_TIMEZONE`` columns to timezone-aware
      :obj:`datetime.time`/:obj:`datetime.datetime` by default when the driver
      returns the JDK-standard :jobj:`java.time.OffsetTime`/:jobj:`OffsetDateTime <java.time.OffsetDateTime>`
      representation; previously these always leaked the raw,
      driver-specific Java object through unconverted, even with default
      converters active. (`#1491 <https://github.com/jpype-project/jpype/issues/1491>`__)

    - :obj:`jpype.dbapi2`'s :obj:`Cursor.description <jpype.dbapi2.Cursor.description>` now returns each column's
      ``AS`` alias when the query specified one, instead of always the
      underlying table column name -- matching PEP 249 ("the name or alias
      of the column") by using :jobj:`ResultSetMetaData.getColumnLabel() <java.sql.ResultSetMetaData>`
      instead of :jobj:`getColumnName() <java.sql.ResultSetMetaData>`. (`#1491 <https://github.com/jpype-project/jpype/issues/1491>`__)

    - Fixed a crash in :obj:`startJVM() <jpype.startJVM>` under Python 3.15 global lazy imports
      (``python -X lazy_imports=all``): jpype's internal setup imports were
      deferred and never ran.  :obj:`startJVM() <jpype.startJVM>` now also loads a pending
      ``import jpype.imports`` so the Java import hook is installed.  Java
      packages work with the ``lazy import`` statement, including lazy imports
      written before the JVM is started. (`#1495 <https://github.com/jpype-project/jpype/issues/1495>`__)

    - Fixed importing a class whose static initializer fails directly from a
      top level domain (``from org import Broken``) raising the raw
      :jobj:`java.lang.ExceptionInInitializerError` instead of :obj:`ImportError`.
      A later attempt to import the same class now reports the earlier
      initializer failure instead of a missing dependency. (`#1500 <https://github.com/jpype-project/jpype/issues/1500>`__)

    - Fixed a thread that detached from the JVM being attached again when a
      proxy was freed on it. (`#1502 <https://github.com/jpype-project/jpype/issues/1502>`__)

    - Python collections forced by Java collections are now serialized and
      throttled by their own cost, so allocation-heavy Java code no longer
      leaves Python threads in the garbage collector most of the time.  The
      shared collection state is atomic, the collection callback is registered
      once, and the collector is stopped at context shutdown. (`#1506 <https://github.com/jpype-project/jpype/issues/1506>`__)

    - Fixed a static varargs method called through an instance (for example
      ``JString("x").format("%s|%s", "a", "b")``) packing its arguments into the
      wrong slots, and corrupting memory (usually crashing the interpreter) when
      the method's only parameter is the varargs array (for example
      ``stream.of(x)``).  Such calls now resolve exactly as when made through the
      class; in particular ``x.join("-", ["a", "b"])`` is now reported as an
      ambiguous overload, like ``String.join("-", ["a", "b"])``, instead of
      silently picking ``join(CharSequence, Iterable)``. (`#1527 <https://github.com/jpype-project/jpype/issues/1527>`__)

    - Fixed ``_jpype._JProxy.__new__`` leaking the proxy object on every
      argument error.  The object is now allocated only after the arguments
      have been validated. (`#1539 <https://github.com/jpype-project/jpype/issues/1539>`__)

    - Fixed a lone high surrogate in a Java string swallowing the next
      3-byte character when converting to Python.  A high surrogate now
      pairs only with a following low surrogate.  Every unpaired surrogate
      now raises :obj:`UnicodeDecodeError`, including a high surrogate followed
      by a character in U+0800-U+FFFF, which used to convert silently to
      the wrong text. #1538 (`#1543 <https://github.com/jpype-project/jpype/issues/1543>`__)

    - Fixed :obj:`JChar <jpype.JChar>` arithmetic (``+``, ``-``, ``*``, ``&``, ...) reading the
      other operand as a char whenever it was any Java value, which produced
      nonsense results (``JChar('a') + java.lang.Integer(7)``) and could read
      past the end of the other object.  Only real Java chars are now read as
      chars; other operands take the normal Python path. #1536 (`#1545 <https://github.com/jpype-project/jpype/issues/1545>`__)

    - Fixed :obj:`hash() <hash>` raising :obj:`SystemError` for Java objects whose
      ``hashCode()`` is -1 (CPython's hash error sentinel); it is now mapped
      to -2.  ``_JProxy.hashCode()`` also no longer ignores an error from
      hashing an unhashable target, so it raises the original :obj:`TypeError`
      instead of a :obj:`SystemError`. #1534 (`#1546 <https://github.com/jpype-project/jpype/issues/1546>`__)

    - Fixed the :obj:`datetime` to :jobj:`java.time.Instant` conversion discarding
      the UTC offset of an aware datetime and corrupting microseconds through a
      float round trip.  Aware datetimes are now converted to UTC (naive ones
      are still taken as UTC) and the sub-second part is computed exactly. #1522 (`#1547 <https://github.com/jpype-project/jpype/issues/1547>`__)

    - Fixed ``with`` on a Java :obj:`AutoCloseable <java.lang.AutoCloseable>` silently swallowing an
      exception from ``close()`` when the statement ran inside an unrelated
      ``except`` block.  ``__exit__`` now looks at its own exception argument
      rather than :obj:`sys.exc_info() <sys.exc_info>`. #1521 (`#1548 <https://github.com/jpype-project/jpype/issues/1548>`__)

    - Fixed :obj:`dbapi2 <jpype.dbapi2>` :obj:`Cursor.callproc() <jpype.dbapi2.Cursor.callproc>` failing on OUT and INOUT
      parameters: they are now registered on the underlying
      :jobj:`CallableStatement <java.sql.CallableStatement>` using the driver's reported parameter type, so
      PEP 249 aliases without a JDBC code (such as ``STRING``) work, and output
      values without a registered converter (such as :obj:`int`) are returned
      unchanged instead of raising :obj:`KeyError`. #1519 (`#1551 <https://github.com/jpype-project/jpype/issues/1551>`__)

    - Fixed ``JClass("pkg.Outer.Inner")`` failing with :obj:`TypeError` for classes
      added with :obj:`addClassPath() <jpype.addClassPath>` after the JVM started.  The dotted
      inner-class fallback used the one-argument :jobj:`Class.forName <java.lang.Class>`, which only
      searches the system class loader, instead of the JPype class loader. #1525 (`#1553 <https://github.com/jpype-project/jpype/issues/1553>`__)

    - Fixed non-deferred :obj:`@JImplements <jpype.JImplements>` classes running ``__init__`` twice per
      instantiation; ``__new__`` called it and ``type.__call__`` called it
      again.  It now runs once, as for ``deferred=True``. #1528 (`#1554 <https://github.com/jpype-project/jpype/issues/1554>`__)

    - Fixed public classes with a large constant pool (over 32767 entries) or a
      string constant of 32 KB or more disappearing from ``dir(JPackage(...))``
      and package contents.  The class-file scanner read the constant-pool
      count and UTF8 lengths as signed values; they are now unsigned. #1531 (`#1556 <https://github.com/jpype-project/jpype/issues/1556>`__)

    - Fixed ``JPypeContext.getStackTrace`` throwing
      :jobj:`ArrayIndexOutOfBoundsException <java.lang.ArrayIndexOutOfBoundsException>` when the enclosing exception's stack
      trace is empty (cleared or never filled in), which dropped the cause's
      Java frames from the Python traceback. #1532 (`#1557 <https://github.com/jpype-project/jpype/issues/1557>`__)

    - Fixed a Java class genuinely named like a mangled Python keyword (such
      as ``pass_``) being listed by :obj:`dir() <dir>` but impossible to reach through
      the package or ``from pkg import pass_``.  The lookup stripped the
      underscore unconditionally; it now tries the name as written as well.
      If both ``pass`` and ``pass_`` exist, ``pass_`` still means ``pass``. #1533 (`#1558 <https://github.com/jpype-project/jpype/issues/1558>`__)

    - Fixed ``JArray.of()`` crashing on a 0-dimensional buffer (now a
      :obj:`TypeError`), and raising :jobj:`ArrayIndexOutOfBoundsException <java.lang.ArrayIndexOutOfBoundsException>` for a buffer
      with a zero-length axis such as ``(0, 3)`` or ``(2, 0, 3)``; it now returns
      an empty array of that shape. Part of #1526 (`#1561 <https://github.com/jpype-project/jpype/issues/1561>`__)

    - Fixed subclassing a final Java class being silently accepted: creating a
      subclass of a final class such as :jobj:`java.lang.String` now raises
      :obj:`TypeError`.  The check never ran in builds without instrumentation
      (the ``JP_BLOCK`` macro compiled its body away) and, where it did run,
      did not stop the subclass from being created. #1535 (`#1562 <https://github.com/jpype-project/jpype/issues/1562>`__)

    - Fixed Java lambdas not being recognized on JDK 21 and later, where each
      lambda got its own wrapper type (``Outer$$Lambda/0x...``) instead of being
      treated as its functional interface.  The detection looked for
      ``$Lambda$``, which only matches the naming used up to JDK 20. #1530 (`#1564 <https://github.com/jpype-project/jpype/issues/1564>`__)

    - Fixed a memory leak when Java threads call into Python.  In 1.7.0 and 1.7.1
      every callback from a Java-created thread (executors, listeners, event
      handlers) that created a Java-backed Python object leaked one
      ``_jpype._JAlloc`` heap type of about 1.5 KB, so long running processes grew
      without bound.  The per-thread allocator type was removed by the object layout
      rework (#1445); a regression test now covers the callback path. (`#1576 <https://github.com/jpype-project/jpype/issues/1576>`__)

    - Converting a buffer to a multidimensional Java array (for example ``JArray.of`` with a NumPy array) no longer leaves the JVM unable to run a garbage collection on Android, which deadlocked the calling thread, and no longer leaks memory on JVMs that copy primitive arrays. (`#1580 <https://github.com/jpype-project/jpype/issues/1580>`__)

    - Fixed :obj:`@JImplements <jpype.JImplements>` discarding the documentation of the decorated class. The
      resulting class now keeps the original ``__doc__``, ``__name__``, ``__qualname__`` and
      ``__module__``. Previously the decorated type was given a new name ``proxy.<name>``, now
      it retains the original class name.

    - The source distribution ships ``org.jpype.jar`` again, as it did up to
      1.6.0.  The 1.7.0 and 1.7.1 sdists lacked it, so building JPype from them
      (for example ``pip install`` on platforms without a binary wheel, such as
      Alpine) needed a JDK and Ant to compile the jar.  Now a C++ compiler and
      the Python headers are enough; all wheels carry the jar from the sdist. (`#1605 <https://github.com/jpype-project/jpype/issues/1605>`__)

  - Deprecations and removals

    - Passing :obj:`bytes` where a Java method takes a ``char[]`` now emits a
      :obj:`jpype.JPypeDeprecationWarning`, which is shown by default.  The bytes are
      decoded as UTF-8 implicitly, which differs from ``JArray(JChar)(b)`` (one char
      per byte); decode explicitly with ``b.decode(<encoding>)`` and pass the
      :obj:`str`.  A later release will stop matching :obj:`bytes` to ``char[]``. (`#1586 <https://github.com/jpype-project/jpype/issues/1586>`__)

  - Documentation

    - Added a customizer example to the quickstart guide and fixed the
      "Extending classes" entry, which had been carrying a leftover
      "lambda is WIP" note since before lambdas were documented. (`#792 <https://github.com/jpype-project/jpype/issues/792>`__)

    - Documented the "JVM DLL not found" error on Apple Silicon Macs and its
      cause (a Python/JDK CPU architecture mismatch, e.g. arm64 vs x86_64). (`#994 <https://github.com/jpype-project/jpype/issues/994>`__)

    - Documented a pattern for pickling plain Python objects that hold
      Java-backed attributes, using ``__getstate__``/``__setstate__`` to
      exclude and regenerate them. (`#1019 <https://github.com/jpype-project/jpype/issues/1019>`__)

    - Documented the Windows ``ImportError: DLL load failed while importing
      _jpype`` error and its fix (installing the Microsoft Visual C++
      Redistributable). (`#1167 <https://github.com/jpype-project/jpype/issues/1167>`__)

    - Documented that the thread that calls :obj:`startJVM() <jpype.startJVM>` is attached as a
      non-daemon thread by JVM/JNI design, regardless of JPype's usual
      automatic daemon attachment for threads calling into Java - and that
      starting the JVM from a disposable thread (a pool worker, a one-shot
      setup thread) will hang the process on exit unless that thread is
      explicitly detached. (`#1169 <https://github.com/jpype-project/jpype/issues/1169>`__)

    - The installation guide now states the supported Python versions (3.8 and later) and current Visual Studio versions for building on Windows. (`#1597 <https://github.com/jpype-project/jpype/issues/1597>`__)

    - :obj:`jpype.addClassPath`, the :obj:`jpype.dbapi2` module and the primitive types (:obj:`jpype.JInt` and the others) are now in the API reference, and the changelog links the JPype, Python and Java names it mentions. (`#1601 <https://github.com/jpype-project/jpype/issues/1601>`__)

  - For developers

    - Features

      - Refactored internal exception handling: replaced the single
        ``JPypeException`` tag-plus-union class with distinct C++ types per
        exception origin (``JPJavaError``, ``JPPythonError``,
        ``JPInternalError``), so each type only carries the payload valid for
        it instead of relying on convention. No user-facing behavior change;
        done to prevent future bugs of the class fixed by #1415. (`#1415 <https://github.com/jpype-project/jpype/issues/1415>`__)

      - Reworked the internal object layout for Java-backed Python objects to use
        fixed, type-baked offsets instead of a runtime allocator that re-derived
        each object's layout from version-sensitive CPython internals on every
        access. For the boxed `Long`/`Boolean`/`Character` wrapper types this
        also removes their per-instance Java-value storage entirely (reconstructed
        on demand instead), shrinking those instances and eliminating a
        version-gated digit-layout workaround. No user-visible API change; boxed
        wrapper instances no longer retain Java-side reference identity across
        repeated round-trips through Python. (`#1445 <https://github.com/jpype-project/jpype/issues/1445>`__)

      - :obj:`JBoolean <jpype.JBoolean>`/:obj:`JByte <jpype.JByte>`/:obj:`JChar <jpype.JChar>`/:obj:`JInt <jpype.JInt>`/:obj:`JShort <jpype.JShort>`/:obj:`JLong <jpype.JLong>`/:obj:`JFloat <jpype.JFloat>`/
        :obj:`JDouble <jpype.JDouble>` are no longer tracked by the cyclic garbage collector. They
        were previously declared as ordinary Python ``class`` statements, which
        unconditionally pick up GC tracking from CPython even when none of these
        types can ever hold an arbitrary Python reference or participate in a
        reference cycle; every boxed array element pulled into Python paid for
        that bookkeeping on allocation and deallocation for no benefit. No
        user-visible API change. (`#1471 <https://github.com/jpype-project/jpype/issues/1471>`__)

      - Python coverage now includes code run by tests in ``subrun.TestCase`` child processes, using coverage.py's ``patch = subprocess`` option.  This needs coverage 7.10 or newer, which is now listed in ``test-requirements.txt``. (`#1570 <https://github.com/jpype-project/jpype/issues/1570>`__)

      - CodeQL alerts with an in-source ``codeql[<query-id>]`` comment are now dismissed automatically on master ("won't fix", "Suppressed via SARIF") by the ``advanced-security/dismiss-alerts`` action, and reopened once the comment is removed.  Code scanning ignores the SARIF suppressions that ``AlertSuppression.ql`` (#1574) adds, so those alerts stayed open before. (`#1575 <https://github.com/jpype-project/jpype/issues/1575>`__)

      - The macOS release wheels are now built on the ``macos-15`` Azure Pipelines image instead of ``macos-14``, which is retired on 2026-11-23.  The test leg that used ``macos-14`` moved to ``macos-15`` too.  The wheels still target macOS 11.0 and later. (`#1579 <https://github.com/jpype-project/jpype/issues/1579>`__)

      - The documentation builds on Azure and Read the Docs now render all news fragments into the changelog as an "unreleased" section, so each PR's documentation artifact and RTD preview show the pending changes, and on Azure a fragment with broken RST fails the build. (`#1600 <https://github.com/jpype-project/jpype/issues/1600>`__)

      - The release workflow builds the musllinux and ppc64le/s390x test wheels in one job per Python version (pull requests: oldest and newest only) and installs only a Java runtime under QEMU; Windows builds compile the native sources in parallel (``/MP``). (`#1608 <https://github.com/jpype-project/jpype/issues/1608>`__)

    - Bug fixes

      - Fixed releasing a Java array buffer leaving a Python error set when the release failed, so the next unrelated call raised ``SystemError: ... returned a result with an exception set``.  Re-enabled the fault tests that were disabled with FIXME notes. (`#1571 <https://github.com/jpype-project/jpype/issues/1571>`__)

      - The Azure Pipelines jobs for Python 3.8 and 3.9 now get a uv-managed interpreter of the requested architecture, because ``UsePythonVersion`` can no longer download these versions.  Without this, the test jobs silently ran on the agent's system Python and failed.  A new check fails any job whose interpreter is not the requested version.  Windows and macOS now also test the oldest and newest supported Python (3.8 and 3.15). (`#1591 <https://github.com/jpype-project/jpype/issues/1591>`__)

      - The release pipeline can build Windows and macOS wheels again: ``wheels.yml`` called ``uv pip wheel``, which uv does not have, and ``release.yml`` did not set ``UV_SYSTEM_PYTHON``, so ``uv pip install`` found no environment to install into. (`#1593 <https://github.com/jpype-project/jpype/issues/1593>`__)

      - ``testForcedCollectionsAreThrottled`` no longer fails at random on slow or busy agents: it now times only the Python collections that Java forces, which are the ones the throttle limits, instead of every collection during the test. #1592 (`#1595 <https://github.com/jpype-project/jpype/issues/1595>`__)

      - The subprocess test runner now reports the child's real exception, a crash
        (with exit code) or a hang, instead of a generic timeout after 20 seconds. (`#1596 <https://github.com/jpype-project/jpype/issues/1596>`__)

      - The release pipeline jobs for musllinux, ppc64le and s390x failed before
        compiling.  musllinux now uses the ``musllinux_1_2`` images and installs the
        JDK with ``apk``; ppc64le and s390x now get QEMU emulation.  The Linux wheels
        now carry the same build tag as the Windows and macOS ones.  musllinux wheels
        remain a test build and are not published (`#1602
        <https://github.com/jpype-project/jpype/issues/1602>`__).

- **1.7.1 - 2026-05-06**

  - Binaries for OSX ARM64.

  - Fixed null pointer dereferncing in NumPy bool instance checking. #1360

  - Required Python version is back to 3.8. #1361

- **1.7.0 - 2026-04-04**

  - Fixed compatibility with NumPy 2.3 breaking change where `np.bool_` no longer inherits from Python `bool`. #1307

  - Migrated build system from legacy `setup.py` to `cmake` and `scikit-build-core`. 

  - Added initial support and testing for Python 3.14. #1338

  - Updated `pyproject.toml` metadata for PEP 639 license compliance. #1337

  - Fixed a race condition in cross-module mutex initialization. #1333

  - Fixed `PySlice_CheckFull` for 32-bit architectures. #1336

  - Fixed unknown references in `dbapi2` module. #1342

  - Fixed regression in relative classpath resolution and modernized `org.jpype.jar` discovery.

  - Optimized Azure CI pipelines with improved pip caching.

  - Added documentation for building tracing-instrumented extensions.

  - Added a support script to validate wheels.

  - Fixed compatibility with NumPy 2.3. #1320

  - Fixed a race condition upon JPype import on Windows. #1316

  - Made jedi support optional

- **1.6.0 - 2025-01-20**

  - Java components have been converted to maven style module.
  
  - JArray is now registered as a Sequence.

  - Fixed conversion of float16 for subnormal numbers.

  - Fixed segmentation fault on null String.

  - Fixed bugs with java.util.List concat and repeat methods.

  - Enhancement to JProxy to handle wrapping an existing Python object with a Java
    interface.  

  - Fixed bug in which using an interface the derived from Map with JProxy failed.

  - Fixed a bug in which JPype did not respect a JConversion between two Java classes.

  - Support for minimum_version argument on startJVM.

  - Enhancement in convertToDirectBuffer to support wrapping bytes and readonly
    memoryviews as readonly java ByteBuffers.


- **1.5.2 - 2025-01-20**

  - Roll back agent change due to misbehaving JVM installs.

  - Correct issues with non-ascii path for jdbc connections and forName.

- **1.5.1 - 2024-11-09**

  - Future proofing for Python 3.14

  - Support for Python 3.13

  - Allow access to default methods implemented in interfaces when using ``@JImplements``.

  - Added support for typing ``JArray`` (Java type only), e.g. ``JArray[java.lang.Object]`` ``"JArray[java.lang.Object]"``

  - Fixed uncaught exception while setting traceback causing issues in Python 3.11/3.12.

  - Use PEP-518 and PEP-660 configuration for the package, allowing editable and
    configurable builds using modern Python packaging tooling.
    Where before ``python setup.py --enable-tracing develop``, now can be done with
    ``pip install --editable ./ --config-setting="--install-option=--enable-tracing"``.
    The old setup.py usage remains, but is discouraged, and the arguments are now passed
    after the command (previously they were specified before).

  - Use PEP-518 configuration for the package, allowing
    configurable builds using more up-to-date Python packaging tooling.
    For editable installs, ``python setup.py --enable-tracing develop``
    must now be done with ``python setup.py develop --enable-tracing``.

  - Update for tests for numpy 2.0.

  - Support of np.float16 conversion with arrays.

  - Fixed a problem that caused ``dir(jpype.JPackage("mypackage"))`` to fail if
    the class path contained non-ascii characters. See issue #1194.

  - Fixed ``BufferOverflowException`` in ``JUnpickler`` when decoding
    multiple Java objects.


- **1.5.0 - 2023-04-03**

  - Support for Python 3.12

  - Switched ``__eq__`` and ``__ne__`` operator to use ``equals`` rather than
    ``compareTo`` for comparable objects to avoid exception when comparing
    object of different types.

  - Fixed segmentation fault when comparing Java Comparable to primitives.

  - Java exceptions that occur in inequality comparisons now map to Python
    TypeError.

- **1.4.2_dev0 - 2022-10-26**

  - Fixed crash when calling subscript on JArray.

  - Fixed direct byte buffers not reporting nbytes correctly when cast to
    memoryview.

  - Expand the defintion for Functional interface to include classes without
    FunctionInterface annotation.

  - Add additional matching level for derived types to resolve ambiguities when
    a derived type is used in place of base class when determining the method
    overload.  This will resolve some previous ambiguities between methods.  

- **1.4.1 - 2022-10-26**
  
  - Fixed issue with startJVM changing locale settings.

  - Changes to support Python 3.11

  - Fix truncation of strings on null when using convert strings.

  - Replaced distutil with packaging


- **1.4.0 - 2022-05-14**

  - Support for all different buffer type conversions.

    - Improved buffer transfers to numpy as guaranteed to match Java types.
      However, exact dtype for conversions is os/numpy version dependent.

    - Support for byte order channels on buffer transfers.

    - Byte size for buffers now fixed to Java definitions.
      
    - When directly accessing Java arrays using memory view, Python requires a
      cast from buffers.  Required because Python does not support memory view
      alterations on non-native sizes.

  - Fix crash when comparing JChar.

     - Order handling for numerical operations with JChar fixed.

  - Improved matching for Java functors based on parameter count.

  - Dropped support for Python 3.5 and 3.6

  - dbapi2 handles drivers that don't support autocommit.

  - Fixed issue when Java classes with dunder methods such as  ``__del__`` 
    caused conflicts in Python type system.   Java method which match dunder 
    patterns are longer translated to Python.

  - Fix issue with numpy arrays with no dimensions resulting in crash.

  - Support for user defined conversions for java.lang.Class and array types.

  - Fixed issue with ssize_t on Windows for Python 3.10.


- **1.3.0 - 2021-05-19**

  - Fixes for memory issues found when upgrading to Python 3.10 beta.

  - Add additional diagnositics for importing of non-public class.

  - Fixed issue with classes with unsatified dependencies leading to a crash
    on windows.
  
  - Fixed a bug with arrays created using the short cut.  The wrong type
    was being returned.

- **1.2.1 - 2021-01-02**

  - Missing stub files added.

  - Python 3.9 issues are resolved on Windows.

  - JPype scans jar files and rebuilding missing directories to allow imports
    from stripped and obfuscated jar files.

- **1.2.0 - 2020-11-29**

  - Added builds for Python 3.9.  Python 3.9 on Windows is currently failing
    due to issue in Python.

  - Fixed bug when importing from multi-release jars.  The directory was
    being truncated to only those classes in the overlay.

  - addClassPath can add jar files after the JVM is started.  The default
    loader for JPype class is ``org.jpype.classloader.DynamicClassLoader``.

  - Build support of z/OS added.

  - Bug causing ambiguity between primitives and variadic arguments in method
    resolution was corrected.

  - Boolean was inadvertently left out of method resolution.  ``boolean``
    now properly matched with boxed types.

  - Support for PyInstaller was added.

- **1.1.2 - 2020-10-23**

  - Linux binaries are now stripped for size.

  - Add importlib.util to address instability in Python importlib boot process.
    Certain versions of Python such as 3.9 appear to not properly load this
    module resulting in unexpected errors during startJVM.

- **1.1.1 - 2020-10-21**

  - Fixed packaging problem on linux.  

- **1.1.0 - 2020-10-13**
  
  - Correct bug resulting in reporting ambiguous overloads when resolving
    methods with variadic arguments.

  - Ctrl+C behavior is switchable with interrupt flag to startJVM.
    If True, process will halt on Ctrl-C.  If False, the process
    will transfer control to Python rather than halting.  If
    not specified JPype will assume false if Python is  started as an
    interactive shell.

  - Fixed crash with Ctrl+C when multiple exceptions were generated.

  - Removed extraneous exception when calling Ctrl+C before Java code is 
    executed for methods and fields.

  - Fixed memory leak with string cache.

  - Fixed crash when manually creating wrappers for anonymous classes.

  - Fixed reference count problem in stackframes used for exceptions.

  - Errors report `*static*` when the matching with a static method
    so that it is clear when a member method was called statically.

  - java.lang.String slices function like Python string slice.

  - Java packages now operate as normal Python modules.  Removed restrictions
    regarding setattr.  All package instances for the same package name are
    shared so that functionality added to one instance is shared wiht all
    instances.

- **1.0.2 - 2020-07-27**

  - The wrapper for Throwable was getting the wrapper for Object rather than
    the expected wrapper resulting in odd conversions from Python classes.

  - Typos within the import system resulting in "jname" not found corrected.

  - ^C propogates to a KeyboardInterrupt properly.

  - Added cache to the method dispatch to bypass resolution of overloads.
    This reduces the cost of method resolution significantly especially if
    the same overload is hit repeatedly such as during loop operations.

  - Improved speed on transfer of lists, tuples, buffers to arrays of Java
    primitives by a factor of 4 to 100 depending on the data type.  The
    conversion uses optimized path for memory buffers, rather than the 
    Sequence API.  When a Python buffer is encountered only the
    first element is checked for conversion as Python buffers are homogeneous. 

  - Corrected symbol problem with Python 3.5.3.  PySlice_Unpack was introduced
    in a later patch release and should not have been used.

  - **shutdown** The behavior log entry for changes on shutdown were lost in
    the 1.0 release.  JPype now calls the JVM shutdown routine which tries to
    gracefully exit when shutdown is called.  This results in several changes
    in behavior.  Non daemon threads can now hold open the JVM until they have
    completed.  Proxy calls will hold the shutdown until the call is completed
    but will receive an interrupt message. Files now close properly and will
    flush if the threads properly handle the exception.  Resource clean up
    hooks and finalizers are executed.  AtExit hooks in the JVM are called as
    spawned threads.  Automatic attachment of threads by use of the JVM from
    Python are done as daemon but can be reattached as user threads on demand.
    Buggy code that fails to properly handle thread clean up will likely hang
    on shutdown.  Additional documentation is located in the user guide.

  - A bug was reported with numpy.linalg.inv resulting in crashes.  This was
    traced to an interaction with threading between the JVM and some compilations
    of numpy.  The workaround appears to be calling numpy.linalg.inv prior to 
    starting the JVM.

- **1.0.1 - 2020-07-16**

  - Workarounds for Python 3.8.4 release.  Python altered logic regarding the
    use of ``__setattr__`` for object and type, preventing it from being used
    to alter derived classes.  Also the checking for errors was delegated from
    the ``__setattr__`` method so exception types on some sanity checks 
    needed to be updated accordingly.

- **1.0.0 - 2020-07-12**

  - ``JChar`` is supported as a return type, thus rather than returning a
    string where a ``JChar`` is expected.  For compatiblity ``JChar`` is
    derived from ``str`` and implements implicit conversion to an ``int`` when
    used in numeric operations. Therefore, it passes the return, argument, and
    field contracts.  But that means it is no longer considered a numerical
    type to Python and thus ``isinstance(c, int)`` is False.  This is
    consistent with the Java type conversion rules.

  - Introduced Python operator for Java casting.  In Java to cast
    to a type you would use ``(Type) obj``, but Python does not support
    anything similar.  Therefore, we are enlisting the rarely used 
    ``matmul`` operator as to allow an easy way to cast an object
    to a Java type.  When a cast to a Java type is required, use
    ``Type@obj`` or ``(Type)@obj``.  

  - Introduced array notation to create Java arrays.  In earlier versions,
    JArray factory was required to make a new array type.  But this is
    tedious to read.  In Java the notation would be ``Type[]`` to declare
    a type or ``new Type[sz]`` to make a new array.  Python does not 
    directly support this notation, but it does allow for unspecifed 
    array sizes using a slice.  All Java class types support
    ``Type[sz]`` to create an array of a fixed size and ``Type[:]`` to 
    create an array type which can be intiated later.   This call be applied
    to multiple dimensions to create fixed sized arrays ``Type[s1][s2][s3]``
    to declare multidimension array types ``Type[:][:][:]`` or to 
    create a new multi dimensional array with unspecified dimensions
    ``Type[sz][:][:]``.  Applying a slice with limits to a class is
    unsupported.

  - Java classes annotated with ``@FunctionalInterface`` can be 
    converted from any Python object that implements ``__call__``. 
    This allows functions, lambdas, and class constructors to be used
    whereever Java accepts a lambda.

  - Support for Protocol on type conversions.  Attribute based
    conversions deprecated in favor of Protocol.  Internal API
    for stubbing.

  - Deprecated class and functions were removed.  ``JIterator``,
    use of ``JException`` as a factory,  ``get_default_jvm_path``,
    ``jpype.reflect`` module.

  - Default for starting JVM is now to return Java strings rather
    than convert.

  - Python deprecated ``__int__`` so implicit conversions between
    float and integer types will produce a ``TypeError``.

  - Use of ``JException`` is discouraged.  To catch all exceptions
    or test if an object is a Java exception type, 
    use ``java.lang.Throwable``.

  - Chained Java exception causes are now reflected in the Python stackframes.

  - Use of ``JString`` is discouraged.  To create a Java string or
    test if an object is a Java string type, use ``java.lang.String``.

  - Updated the repr methods on Java classes.

  - ``java.util.List`` completes the contract for ``collections.abc.Sequence``
    and ``collections.abc.MutableSequence``.

  - ``java.util.Collection`` completes the contract for ``collections.abc.Collection``.
  
  - Java classes are closed and will raise ``TypeError`` if extended in Python.

  - Handles Control-C gracefully.  Previous versions crash whenever
    Java handles the Control-C signal as they would shutdown Java
    during a call.  Now JPype will produce a ``InterruptedException``
    when returning from Java.  Control-C will not break out of large
    Java procedures as currently implemented as Java does not have
    a specific provision for this.

- **0.7.5 - 2020-05-10**

  - Updated docs.

  - Fix corrupt conda release.

- **0.7.4 - 4-28-2020**

  - Corrected a resource leak in arrays that affects array initialization, and variable
    argument methods.  

  - Upgraded diagnostic tracing and JNI checks to prevent future resource leaks.

- **0.7.3 - 4-17-2020**

  - **Replaced type management system**, memory management for internal
    classes is now completely in Java to allow enhancements for
    buffer support and revised type conversion system.

  - Python module ``jpype.reflect`` will be removed in the next release.  
    
  - ``jpype.startJVM`` option ``convertStrings`` default will become False
    in the next release.

  - Undocumented feature of using a Python type in ``JObject(obj, type=tp)`` 
    is deprecated to support casting to Python wrapper types in Java in a 
    future release.

  - Dropped support for Cygwin platform.

  - ``JFloat`` properly follows Java rules for conversion from ``JDouble``.
    Floats outside of range map to inf and -inf.

  - ``java.lang.Number`` converts automatically from Python and Java numbers.
    Java primitive types will cast to their proper box type when passed
    to methods and fields taking Number.

  - ``java.lang.Object`` and ``java.lang.Number`` box signed, sized numpy types
    (int8, int16, int32, int64, float32, float64) to the Java boxed type
    with the same size automatically.  Architecture dependent numpy
    types map to Long or Double like other Python types.

  - Explicit casting using primitives such as JInt will not produce an
    ``OverflowError``.  Implicit casting from Python types such as int or float
    will.

  - Returns for number type primitives will retain their return type
    information.  These are derived from Python ``int`` and ``float`` types
    thus no change in behavior unless chaining from a Java methods
    which is not allowed in Java without a cast.
    ``JBoolean`` and ``JChar`` still produce Python types only.

  - Add support for direct conversion of multi-dimensional primitive arrays
    with ``JArray.of(array, [dtype=type])``

  - ``java.nio.Buffer`` derived objects can convert to memoryview if they
    are direct.  They can be converted to NumPy arrays with
    ``numpy.asarray(memoryview(obj))``.

  - Proxies created with ``@JImplements`` properly implement ``toString``, 
    ``hashCode``, and ``equals``.

  - Proxies pass Python exceptions properly rather converting to
    ``java.lang.RuntimeException``

  - ``JProxy.unwrap()`` will return the original instance object for proxies
    created with JProxy.  Otherwise will return the proxy.

  - JProxy instances created with the ``convert=True`` argument will automatic
    unwrap when passed from Java to Python.

  - JProxy only creates one copy of the invocation handler per
    garbage collection rather than once per use.  Thus proxy objects
    placed in memory containers will have the same object id so long
    as Java holds on to it.

  - jpype.imports and JPackage verify existance of packages and classes.
    Imports from Java packages support wildcards.  

  - Bug with JPackage that imported private and protected classes
    inappropriately has been corrected.  Protected classes can still be
    imported using JClass.

  - Undocumented feature of using a Python type in ``JObject(obj, type=tp)`` 
    is deprecated to support casting to Python wrapper types in Java in a 

  - ``@JImplements`` with keyword argument ``deferred`` can be started 
    prior to starting the JVM.  Methods are checked at first object
    creation.

  - Fix bug that was causing ``java.lang.Comparable``, ``byte[]``,
    and ``char[]`` to be unhashable.

  - Fix bug causing segfault when throwing Exceptions which lack a
    default constructor.

  - Fixed segfault when methods called by proxy have incorrect number of
    arguments.

  - Fixed stack overflow crash on iterating ImmutableList

  - ``java.util.Map`` conforms to Python ``collections.abc.Mapping`` API.

  - ``java.lang.ArrayIndexOutOfBoundsException`` can be caught with
    ``IndexError`` for consistency with Python exception usage.

  - ``java.lang.NullPointerException`` can be caught with ``ValueError``
    for consistency with Python exception usage.

  - **Replaced type conversion system**, type conversions test conversion
    once per type improving speed and increasing flexiblity.

  - User defined implicit conversions can be created with ``@JConversion``
    decorator on Python function taking Java class and Python object.
    Converter function must produce a Java class instance.

  - ``pathlib.Path`` can be implicitly converted into ``java.lang.File``
    and ``java.lang.Path``.  

  - ``datetime.datatime`` can implicitly convert to ``java.time.Instant``.

  - ``dict`` and ``collections.abc.Mapping`` can convert to ``java.util.Map``
    if all element are convertable to Java.  Otherwise, ``TypeError`` is
    raised.

  - ``list`` and ``collections.abc.Sequence`` can convert to ``java.util.Collection``
    if all elements are convertable to Java.  Otherwise, ``TypeError`` is
    raised.

- **0.7.2 - 2-28-2020**

  - C++ and Java exceptions hold the traceback as a Python exception
    cause.  It is no longer necessary to call stacktrace() to retrieve
    the traceback information.

  - Speed for call return path has been improved by a factor of 3.

  - Multidimensional array buffer transfers increase speed transfers
    to numpy substantially (orders of magnitude).  Multidimension primitive
    transfers are read-only copies produced inside the JVM with C contiguous
    layout.

  - All exposed internals have been replaced with CPython implementations
    thus symbols `__javaclass__`, `__javavalue__`, and `__javaproxy__`
    have been removed.  A dedicated Java slot has been added to all CPython
    types derived from `_jpype` class types.  All private tables have been
    moved to CPython.  Java types must derive from the metaclass `JClass`
    which enforces type slots.  Mixins of Python base classes is not
    permitted.  Objects, Proxies, Exceptions, Numbers, and Arrays
    derive directly from internal CPython implementations.
    See the `ChangeLog-0.7.2` for details of all changes.

  - Internal improvements to tracing and exception handling.

  - Memory leak in convertToDirectBuffer has been corrected.

  = Arrays slices are now a view which support writeback to the original
    like numpy array.  Array slices are no longer covariant returns of
    list or numpy.array depending on the build procedure.

  - Array slices support steps for both set and get.

  - Arrays now implement `__reversed__`

  - Incorrect mapping of floats between 0 and 1 to False in setting
    Java boolean array members is corrected.

  - Java arrays now properly assert range checks when setting elements
    from sequences.

  - Java arrays support memoryview API and no longer required NumPy
    to transfer buffer contents.

  - Numpy is no longer an optional extra.  Memory transfer to NumPy
    is available without compiling for numpy support.

  - JInterface is now a meta class.  Use ``isinstance(cls, JInterface)``
    to test for interfaces.

  - Fixed memory leak in Proxy invocation

  - Fixed bug with Proxy not converting when passed as an argument to
    Python functions during execution of proxies

  - Missing tlds "mil", "net", and "edu" added to default imports.

  - Enhanced error reporting for UnsupportedClassVersion during startup.

  - Corrections for collection methods to improve complience with
    Python containers.

    - java.util.Map gives KeyError if the item is not found.  Values that
      are ``null`` still return ``None`` as expected.  Use ``get()`` if
      empty keys are to be treated as ``None``.

    - java.util.Collection ``__delitem__`` was removed as it overloads
      oddly between ``remove(Object)`` and ``remove(int)`` on Lists.
      Use Java ``remove()`` method to access the original Java behavior,
      but a cast is strongly recommended to to handle the overload.

  - java.lang.IndexOutOfBoundsException can be caught with IndexError
    for complience when accessing ``java.util.List`` elements.


- **0.7.1 - 12-16-2019**

  - Updated the keyword safe list for Python 3.

  - Automatic conversion of CharSequence from Python strings.

  - java.lang.AutoCloseable supports Python "with" statement.

  - Hash codes for boxed types work properly in Python 3 and can be
    used as dictionary keys again (same as JPype 0.6).  Java arrays
    have working hash codes, but as they are mutable should not
    be used as dictionary keys.  java.lang.Character, java.lang.Float,
    and java.lang.Double all work as dictionary keys, but due to
    differences in the hashing algorithm do not index to the same
    location as Python native types and thus may cause issues
    when used as dictionary keys.

  - Updated getJVMVersion to work with JDK 9+.

  - Added support for pickling of Java objects using optional module
    ``jpype.pickle``

  - Fixed incorrect string conversion on exceptions.  `str()` was
    incorrectly returning `getMessage` rather than `toString`.

  - Fixed an issue with JDK 12 regarding calling methods with reflection.

  - Removed limitations having to do with CallerSensitive methods. Methods
    affected are listed in :doc:`caller_sensitive`. Caller sensitive
    methods now receive an internal JPype class as the caller

  - Fixed segfault when converting null elements while accessing a slice
    from a Java object array.

  - PyJPMethod now supports the FunctionType API.

  - Tab completion with Jedi is supported.  Jedi is the engine behind
    tab completion in many popular editors and shells such as IPython.
    Jedi version 0.14.1 is required for tab completion as earlier versions
    did not support annotations on compiled classes.  Tab completion
    with older versions requires use of the IPython greedy method.

  - JProxy objects now are returned from Java as the Python objects
    that originate from. Older style proxy classes return the
    inst or dict. New style return the proxy class instance.
    Thus proxy classes can be stored on generic Java containers
    and retrieved as Python objects.

- **0.7.0 - 2019**

  - Doc strings are generated for classes and methods.

  - Complete rewrite of the core module code to deal unattached threads,
    improved hardening, and member management.  Massive number of internal
    bugs were identified during the rewrite and corrected.
    See the `ChangeLog-0.7` for details of all changes.

  - API breakage:

     - Java strings conversion behavior has changed.  The previous behavior was
       switchable, but only the default convert to Python was working.
       Converting to automatically lead to problems in which is was impossible
       to work with classes like StringBuilder in Java. To convert a Java
       string use ``str()``. Therefore, string conversion is currently selected
       by a switch at the start of the JVM.  The default shall be False
       starting in JPype 0.8.  New code is encouraged to use the future default
       of False.  For the transition period the default will be True with a
       warning if not policy was selected to encourage developers to pick the
       string conversion policy that best applies to their application.

     - Java exceptions are now derived from Python exception. The old wrapper
       types have been removed. Catch the exception with the actual Java
       exception type rather than ``JException``.

     - Undocumented exceptions issued from within JPype have been mapped to the
       corresponding Python exception types such as ``TypeError`` and
       ``ValueError`` appropriately.  Code catching exceptions from previous
       versions should be checked to make sure all exception paths are being
       handled.

     - Undocumented property import of Java bean pattern get/set accessors was
       removed as the default. It is available with ``import jpype.beans``, but
       its use is discouraged.

  - API rework:

     - JPype factory methods now act as base classes for dynamic
       class trees.
     - Static fields and methods are now available in object
       instances.
     - Inner classes are now imported with the parent class.
     - ``jpype.imports`` works with Python 2.7.
     - Proxies and customizers now use decorators rather than
       exposing internal classes.  Existing ``JProxy`` code
       still works.
     - Decorator style proxies use ``@JImplements`` and ``@JOverload``
       to create proxies from regular classes.
     - Decorator style customizers use ``@JImplementionFor``
     - Module ``jpype.types`` was introduced containing only
       the Java type wrappers. Use ``from jpype.types import *`` to
       pull in this subset of JPype.

  - ``synchronized`` using the Python ``with`` statement now works
    for locking of Java objects.

  - Previous bug in initialization of arrays from list has been
    corrected.

  - Added extra verbiage to the to the raised exception when an overloaded
    method could not be matched.  It now prints a list of all possible method
    signatures.

  - The following is now DEPRECATED

    - ``jpype.reflect.*`` - All class information is available with ``.class_``
    - Unncessary ``JException`` from string now issues a warning.

  - The followind is now REMOVED

    - Python thread option for ``JPypeReferenceQueue``.  References are always handled with
      with the Java cleanup routine.  The undocumented ``setUsePythonThreadForDaemon()``
      has been removed.
    - Undocumented switch to change strings from automatic to manual
      conversion has been removed.
    - Artifical base classes ``JavaClass`` and ``JavaObject`` have been removed.
    - Undocumented old style customizers have been removed.
    - Many internal jpype symbols have been removed from the namespace to
      prevent leakage of symbols on imports.

  - promoted *`--install-option`* to a *`--global-option`* as it applies to the build as well
    as install.
  - Added *`--enable-tracing`* to setup.py to allow for compiling with tracing
    for debugging.
  - Ant is required to build jpype from source, use ``--ant=`` with setup.py
    to direct to a specific ant.

- **0.6.3 - 2018-04-03**

  - Java reference counting has been converted to use JNI
    PushLocalFrame/PopLocalFrame.  Several resource leaks
    were removed.

  - ``java.lang.Class<>.forName()`` will now return the java.lang.Class.
    Work arounds for requiring the class loader are no longer needed.
    Customizers now support customization of static members.

  - Support of ``java.lang.Class<>``

    - ``java.lang.Object().getClass()`` on Java objects returns a java.lang.Class
      rather than the Python class
    - ``java.lang.Object().__class__`` on Java objects returns the python class
      as do all python objects
    - ``java.lang.Object.class_`` maps to the java statement ``java.lang.Object.class`` and
      returns the ``java.lang.Class<java.lang.Object>``
    - java.lang.Class supports reflection methods
    - private fields and methods can be accessed via reflection
    - annotations are avaiable via reflection

  - Java objects and arrays will not accept setattr unless the
    attribute corresponds to a java method or field whith
    the exception of private attributes that begin with
    underscore.

  - Added support for automatic conversion of boxed types.

     - Boxed types automatically convert to python primitives.
     - Boxed types automatically convert to java primitives when resolving functions.
     - Functions taking boxed or primitives still resolve based on closest match.

  - Python integer primitives will implicitly match java float and double as per
    Java specification.

  - Added support for try with resources for ``java.lang.Closeable``.
    Use python "with MyJavaResource() as resource:" statement
    to automatically close a resource at the end of a block.

- **0.6.2 - 2017-01-13**

  - Fix JVM location for OSX.
  - Fix a method overload bug.
  - Add support for synthetic methods

- **0.6.1 - 2015-08-05**

  - Fix proxy with arguments issue.
  - Fix Python 3 support for Windows failing to import winreg.
  - Fix non matching overloads on iterating java collections.

- **0.6.0 - 2015-04-13**

  - Python3 support.
  - Fix OutOfMemoryError.

- **0.5.7 - 2014-10-29**

  - No JDK/JRE is required to build anymore due to provided jni.h. To
    override this, one needs to set a JAVA_HOME pointing to a JDK
    during setup.
  - Better support for various platforms and compilers (MinGW, Cygwin,
    Windows)

- **0.5.6 - 2014-09-27**

  - *Note*: In this release we returned to the three point number
    versioning scheme.
  - Fix #63: 'property' object has no attribute 'isBeanMutator'
  - Fix #70: python setup.py develop does now work as expected
  - Fix #79, Fix #85: missing declaration of 'uint'
  - Fix #80: opt out NumPy code dependency by '--disable-numpy'
    parameter to setup.  To opt out with pip
    append --install-option="--disable-numpy".
  - Use JVMFinder method of @tcalmant to locate a Java runtime

- **0.5.5.4 - 2014-08-12**

  - Fix: compile issue, if numpy is not available (NPY_BOOL
    n/a). Closes #77

- **0.5.5.3 - 2014-08-11**

  - Optional support for NumPy arrays in handling of Java arrays. Both
    set and get slice operators are supported. Speed improvement of
    factor 10 for setting and factor 6 for getting. The returned
    arrays are typed with the matching NumPy type.
  - Fix: add missing wrapper type 'JShort'
  - Fix: Conversion check for unsigned types did not work in array
    setters (tautological compare)

- **0.5.5.2 - 2014-04-29**

  - Fix: array setter memory leak (ISSUE: #64)

- **0.5.5.1 - 2014-04-11**

  - Fix: setup.py now runs under MacOSX with Python 2.6 (referred to
    missing subprocess function)

- **0.5.5 - 2014-04-11**

  - *Note* that this release is *not* compatible with Python 2.5 anymore!
  - Added AHL changes

    * replaced Python set type usage with new 2.6.x and higher
    * fixed broken Python slicing semantics on JArray objects
    * fixed a memory leak in the JVM when passing Python lists to
      JArray constructors
    * prevent ctrl+c seg faulting
    * corrected new[]/delete pairs to stop valgrind complaining
    * ship basic PyMemoryView implementation (based on numpy's) for Python 2.6 compatibility

  - Fast sliced access for primitive datatype arrays (factor of 10)
  - Use setter for Java bean property assignment even if not having a
    getter by @baztian
  - Fix public methods not being accessible if a Java bean property
    with the same name exists by @baztian (*Warning*: In rare cases
    this change is incompatibile to previous releases. If you are
    accessing a bean property without using the get/set method and the
    bean has a public method with the property's name you have to
    change the code to use the get/set methods.)
  - Make jpype.JException catch exceptions from subclasses by @baztian
  - Make more complex overloaded Java methods accessible (fixes
    https://sourceforge.net/p/jpype/bugs/69/) by @baztian and
    anonymous
  - Some minor improvements inferring unnecessary copies in extension
    code
  - Some JNI cleanups related to memory
  - Fix memory leak in array setters
  - Fix memory leak in typemanager
  - Add userguide from sourceforge project by @baztian

- **0.5.4.5 - 2013-08-25**

  - Added support for OSX 10.9 Mavericks by @rmangino (#16)

- **0.5.4.4 - 2013-08-10**

  - Rewritten Java Home directory Search by @marsam (#13, #12 and #7)
  - Stylistic cleanups of setup.py

- **0.5.4.3 - 2013-07-27**

  - Initial pypi release with most fixes for easier installation
