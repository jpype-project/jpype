Installation
============

JPype is available either as a pre-compiled binary for Anaconda, or may be
built from source though various methods.


Binary Install
--------------

JPype can be installed as pre-compiled binary if you are using the `Anaconda
<https://anaconda.org>`_ Python stack. Binaries are available for Linux, OSX,
and Windows on conda-forge.

1. Ensure you have installed Anaconda/Miniconda. Instructions can be found
   `here <http://conda.pydata.org/docs/install/quick.html>`__.
2. Install from
   the conda-forge software channel::

    conda install -c conda-forge jpype1


Source Install
--------------

Installing from source requires:

Python
  JPype works with CPython 3.8 or later. Both the runtime and the development
  package are required.

Java
  Either the Sun/Oracle JDK/JRE Variant or OpenJDK.

  JPype source distribution includes a copy of the Java JNI header
  and precompiled Java code, thus the Java Development Kit (JDK) is not required.
  JPype requires Java 11 or later.

C++
  A C++ compiler which matches the ABI used to build CPython.

JDK
  *(Optional)* JPype contains sections of Java code. These sections are
  precompiled in the source distribution, but must be built when installing 
  directly from the git repository.

Once these requirements have been met, one can use pip to build from either the
source distribution or directly from the repository.  Specific requirements for
different architectures are listed below_.


Build using pip
~~~~~~~~~~~~~~~

JPype may be built and installed with one step using pip.

To install the latest JPype, use: ::

  pip install JPype1

This will install JPype either from source or binary distribution, depending on
your operating system and pip version.

To install from the current github master use: ::

  pip install git+https://github.com/jpype-project/jpype.git

More details on installing from git can be found at `Pip install
<https://pip.pypa.io/en/stable/reference/pip_install/#git>`__.  The git version
does not include a prebuilt jar the JDK is required.


Build and install manually
~~~~~~~~~~~~~~~~~~~~~~~~~~

JPype can be built entirely from source.

**1. Get the JPype source**

The JPype source may be acquired from either 
`github <https://github.com/jpype-project/jpype>`__ or
from `PyPi <http://pypi.python.org/pypi/JPype1>`__. 

**2. Build the source with desired options**

Compile JPype using the `build <https://pypi.org/project/build/>`__ module (this will produce a wheel): ::

  python -m build /path/to/source

JPype's build is driven by CMake (via `scikit-build-core
<https://scikit-build-core.readthedocs.io/>`__), so additional options are
passed through as CMake defines using ``-C``/``--config-setting``:

``-DENABLE_BUILD_JAR=ON``
  Force the build to recreate the jar from scratch (default: on).

``-DENABLE_TRACING=ON``
  Build a version of JPype with full JNI-call logging to the console.
  This can be used to diagnose tricky JNI issues.

``-DENABLE_COVERAGE=ON``
  Build with instrumentation for coverage measurement and fault
  injection (see :ref:`instrumentation`).

For example::

    python -m build /path/to/source -C cmake.args="-DENABLE_TRACING=ON"

After building, JPype can be tested using the test bench. The test
bench requires JDK to build.

**3. Install the built wheel with:** ::

    pip install /path/to/wheel

**4. Test JPype with (optional):** ::

    python -m pytest



If it fails...
~~~~~~~~~~~~~~

Most failures happen when setup.py is unable to find the JDK home directory
which should be set in the environment variable ``JAVA_HOME``.  If this
happens, perform the following steps:

1. Identify the location of your systems JDK installation and explicitly passing
   it to setup.py. ::

     JAVA_HOME=/usr/lib/java/jdk1.8.0/ python -m build .

2. If that setup.py still fails please create an Issue `on
   github <https://github.com/jpype-project/jpype/issues?state=open>`__ and
   post the relevant logs.


.. _below:

Platform Specific requirements
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

JPype is known to work on Linux, OSX, and Windows.  To make it easier to those
who have not built CPython modules before here are some helpful tips for
different machines.

Debian/Ubuntu
:::::::::::::

Debian/Ubuntu users will have to install ``g++`` and ``python3-dev``.
Use:

    sudo apt-get install g++ python3-dev

Alpine Linux and other musl based distributions
:::::::::::::::::::::::::::::::::::::::::::::::

JPype does not publish binary wheels for musl based distributions such as
Alpine, so pip builds JPype from the source distribution.  Install a C++
compiler, the Python headers and a JDK first.  The source distribution
includes the prebuilt JAR, so Ant is not required. ::

    apk add build-base python3-dev openjdk17-jdk
    pip install JPype1

The JDK is needed at runtime anyway, since JPype starts the JVM from it.

On musl the JVM's own libraries cannot find ``libjvm.so`` unless its
directory is on the library search path, and ``startJVM()`` fails with
``Error loading shared library libjvm.so: No such file or directory
(needed by .../lib/libjava.so)``.  Set ``LD_LIBRARY_PATH`` before starting
Python::

    export JAVA_HOME=/usr/lib/jvm/default-jvm
    export LD_LIBRARY_PATH=$JAVA_HOME/lib/server

``LD_LIBRARY_PATH`` must be set in the environment that starts Python;
setting ``os.environ`` from within Python is too late.  It must name the
same JDK that JPype starts: if you pass ``jvmpath`` to ``startJVM()`` or
use several JDKs, point it at that JDK's ``lib/server`` directory.

Windows
:::::::

CPython modules must be built with the same C++ compiler used to build Python.
The tools listed below work for Python 3.8 and later.  Check with `Python dev guide
<https://devguide.python.org/setup/>`_ for the latest instructions.

1. Install your desired version of Python (3.8 or higher), e.g., `Miniconda
   <https://docs.conda.io/en/latest/miniconda.html#windows-installers>`_ is a good choice for users not yet
   familiar with the language
2. Install Visual Studio 2017 or later.  `Microsoft Visual Studio Community
   Edition <https://visualstudio.microsoft.com/downloads/>`_ is known to work;
   the JPype CI builds with Visual Studio 2022.

From the Python developer page: 

   When installing Visual Studio, select the Python development workload and
   the optional Python native development tools component to obtain all of the
   necessary build tools. If you do not already have git installed, you can find
   git for Windows on the Individual components tab of the installer.

When building for windows you must use the Visual Studio developer command
prompt.


Path requirements
-----------------

On certain systems such as Windows 2016 Server, the JDK will not load properly
despite JPype properly locating the JVM library.  The work around for this
issue is add the JRE bin directory to the system PATH.  Apparently, the
shared library requires dependencies which are located in the bin directory.
If a JPype fails to load despite having the correct JAVA_HOME and
system architecture, it may be this issue.


macOS: ``JVM DLL not found`` on Apple Silicon
----------------------------------------------

This is one of the most frequently reported installation problems on macOS,
and the error message is misleading - despite saying "not found", the
library file is usually present. Debug output added by affected users (and
confirmed by re-running the failing load with tracing) showed the actual
failure is ``dlopen`` refusing to load the library because of a **CPU
architecture mismatch** between the Python interpreter and the installed
JDK/JRE, e.g.::

    dlopen(.../libjvm.dylib, 9): no suitable image found. Did find:
        .../libjvm.dylib: mach-o, but wrong architecture

This happens easily on Apple Silicon (M1/M2/M3/...) Macs, where it is easy
to end up with an x86_64 JDK installed alongside a native arm64 Python (or
vice versa) without noticing, since Rosetta lets an x86_64 JDK install and
run standalone without complaint.

To check for a mismatch::

    python3 -c "import platform; print(platform.machine())"
    file "$(/usr/libexec/java_home)/lib/server/libjvm.dylib"

If these report different architectures (``arm64`` vs. ``x86_64``), install
a JDK build matching Python's architecture and point ``JAVA_HOME`` at it.

This is the same underlying requirement as the mixed 32-bit/64-bit
limitation below - Python and the JVM must be built for the same
architecture - just easier to hit unintentionally on Apple Silicon.
Windows: ``ImportError: DLL load failed while importing _jpype``
------------------------------------------------------------------

This error happens while importing the ``_jpype`` extension module itself,
before JPype ever gets to looking for a JVM, so it is not a ``JAVA_HOME`` or
``PATH`` problem like the one above. ``_jpype`` is a compiled C++ extension,
and on Windows it depends on the Microsoft Visual C++ runtime DLLs. If those
are missing, Python reports the failure as an opaque ``DLL load failed``
rather than naming the missing runtime library.

The fix is to install the `Microsoft Visual C++ Redistributable
<https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist>`__
(the x64 version, for a 64-bit Python) and retry the import. This has
resolved the error for every user who has hit it, including on fresh Windows
installs where no other C++ software had been installed yet.


Known Bugs/Limitations
----------------------

-  Java classes outside of a package (in the ``<default>``) cannot be
   imported.
-  Because of lack of JVM support, you cannot shutdown the JVM and then
   restart it.  Nor can you start more than one copy of the JVM.
-  Mixing 64 bit Python with 32 bit Java and vice versa crashes on import 
   of the jpype module.
-  Free-threaded Python (3.13t, 3.14t, 3.15t) is not supported yet; support
   is planned for JPype 1.9.  From 1.8.0 on, importing JPype on a
   free-threaded Python turns the GIL back on, and Python prints a
   ``RuntimeWarning`` saying so.  JPype then works as on a regular Python.
   Do not override this with ``PYTHON_GIL=0`` or ``-X gil=0``.  JPype 1.5.1
   to 1.7.1 wrongly declared that they are safe without the GIL; with these
   versions, start Python with ``PYTHON_GIL=1`` (or ``python -X gil=1``), or
   upgrade.
