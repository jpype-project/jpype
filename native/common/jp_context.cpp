/*****************************************************************************
   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

		http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.

   See NOTICE file for details.
 *****************************************************************************/
#include "jpype.h"
#include "pyjp.h"
#include "jp_typemanager.h"
#include "jp_stringtype.h"
#include "jp_classloader.h"
#include "jp_proxy.h"
#include "jp_platform.h"
#include "jp_gc.h"
#include <atomic>
#include <thread>

#ifdef WIN32
#include <Windows.h>
#else
#if defined(_HPUX) && !defined(_IA64)
#include <dl.h>
#else
#include <dlfcn.h>
#endif // HPUX
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <pthread.h>
#endif


JPResource::~JPResource() = default;

#ifndef WIN32
// HotSpot depends on its own SIGSEGV/SIGBUS/SIGILL/SIGFPE handlers to service
// safepoint polls and implicit null checks in compiled code.  Python tooling
// that saves and restores signal handlers around the JVM's lifetime (e.g.
// faulthandler via pytest's default plugin) reinstalls the pre-JVM handlers,
// after which the first armed safepoint kills the process with a raw SIGSEGV.
// Snapshot the handlers the JVM installs and reinstate them before driving
// shutdown, which is when safepoints are guaranteed to arm.
static const int jvmSignals[] = {SIGSEGV, SIGBUS, SIGILL, SIGFPE};
static const size_t jvmSignalCount = sizeof (jvmSignals) / sizeof (jvmSignals[0]);
static struct sigaction preJVMSignalSnapshot[jvmSignalCount];
static struct sigaction jvmSignalSnapshot[jvmSignalCount];
static bool preJVMSignalsSaved = false;
static bool jvmSignalsSaved = false;

// The JVM also replaces the handlers for SIGINT, SIGTERM and SIGHUP unless
// the signal is ignored or -Xrs is given, and for SIGQUIT (thread dumps)
// unless -Xrs is given.  After DestroyJavaVM they hand the signal to a
// dispatcher that is gone, so the signal is dropped.
static const int userSignals[] = {SIGINT, SIGTERM, SIGHUP, SIGQUIT};
static const size_t userSignalCount = sizeof (userSignals) / sizeof (userSignals[0]);
static struct sigaction preJVMUserSignals[userSignalCount];
static struct sigaction jvmUserSignals[userSignalCount];

static void snapshotUserSignals(struct sigaction* dest)
{
	for (size_t i = 0; i < userSignalCount; i++)
		sigaction(userSignals[i], nullptr, &dest[i]);
}

static void snapshotSignals(struct sigaction* dest)
{
	// Querying a valid signal cannot fail, so no error handling here.
	for (size_t i = 0; i < jvmSignalCount; i++)
		sigaction(jvmSignals[i], nullptr, &dest[i]);
}

// sa_handler and sa_sigaction may share storage, so a handler must be read
// from the field selected by SA_SIGINFO.
static void* activeHandler(const struct sigaction& sa)
{
	if ((sa.sa_flags & SA_SIGINFO) != 0)
		return (void*) sa.sa_sigaction;
	return (void*) sa.sa_handler;
}

static void restoreJVMSignals()
{
	// Only reachable without a snapshot in embedded mode, where startJVM
	// never ran; restoring a zeroed snapshot would install SIG_DFL and
	// cause the very crash this guards against.
	if (!jvmSignalsSaved)
		return;  // GCOVR_EXCL_LINE
	bool changed = false;
	for (size_t i = 0; i < jvmSignalCount; i++)
	{
		struct sigaction current;
		if (sigaction(jvmSignals[i], nullptr, &current) != 0)
			continue;  // GCOVR_EXCL_LINE
		if (activeHandler(current) == activeHandler(jvmSignalSnapshot[i]))
			continue;
		changed = true;
		sigaction(jvmSignals[i], &jvmSignalSnapshot[i], nullptr);
	}
	if (changed)
		fprintf(stderr, "JPype: the JVM's signal handlers were replaced while it was"
				" running (faulthandler?); restoring them for JVM shutdown.\n");
}

// Once the JVM is destroyed its handlers point into a dead VM, so return the
// process to the handlers it had before startJVM (faulthandler's, or the
// defaults).  The JVM's lifetime is thereby handler-transparent.  Safe
// because VM_Exit parks all remaining daemon threads at the final safepoint;
// nothing executes Java code after DestroyJavaVM returns.
static void restorePreJVMSignals()
{
	if (!preJVMSignalsSaved)
		return;  // GCOVR_EXCL_LINE
	for (size_t i = 0; i < jvmSignalCount; i++)
		sigaction(jvmSignals[i], &preJVMSignalSnapshot[i], nullptr);
	// Only where the JVM's handler is still installed: one set since, such
	// as Python's signal.signal(), is kept.
	if (!jvmSignalsSaved)
		return;  // GCOVR_EXCL_LINE
	for (size_t i = 0; i < userSignalCount; i++)
	{
		struct sigaction current;
		if (sigaction(userSignals[i], nullptr, &current) != 0)
			continue;  // GCOVR_EXCL_LINE
		if (activeHandler(current) != activeHandler(jvmUserSignals[i])
				|| activeHandler(current) == activeHandler(preJVMUserSignals[i]))
			continue;
		sigaction(userSignals[i], &preJVMUserSignals[i], nullptr);
	}
}
#endif


#define USE_JNI_VERSION JNI_VERSION_1_4

void JPRef_failed()
{
	JP_RAISE(PyExc_SystemError, "NULL context in JPRef()");
}

JPContext::JPContext()
{
	m_Embedded = false;

	m_GC = new JPGarbageCollection();
}

JPContext::~JPContext()
{
	delete m_TypeManager;
	delete m_GC;
}

bool JPContext::isRunning()
{
	if (m_JavaVM == nullptr || !m_Running)
	{
		return false;
	}
	return true;
}

// The exception type is defined in Python, after the extension module has
// been imported, so it is fetched on first use.  A thread that needs it after
// the JNI interface is closed holds the GIL.
PyObject* JPContext_notRunningType()
{
	if (_JVMNotRunning == nullptr)
	{
		_JVMNotRunning = PyObject_GetAttrString(PyJPModule, "JVMNotRunning");
		JP_PY_CHECK();
		Py_INCREF(_JVMNotRunning);
	}
	return _JVMNotRunning;
}

bool JPContext::holdsRight()
{
	// The current thread state is set exactly while the thread holds the GIL
	// (is attached, on a free-threaded build).  It is never fatal to ask.
#if PY_VERSION_HEX >= 0x030d0000
	return PyThreadState_GetUnchecked() != nullptr;
#elif PY_VERSION_HEX >= 0x030c0000
	return _PyThreadState_UncheckedGet() != nullptr;
#else
	// Before 3.12 the current thread state is one process-wide value, so a
	// thread that never had a Python state (a Java thread) would read it
	// non-NULL whenever another thread holds the GIL.  Only the thread whose
	// own state is the current one holds the GIL.  A foreign thread has no
	// state of its own, so the non-NULL test also rejects NULL == NULL.
	PyThreadState* cur = _PyThreadState_UncheckedGet();
	return cur != nullptr && cur == PyGILState_GetThisThreadState();
#endif
}

void JPContext_raiseClosed(const JPStackInfo& info)
{
	throw JPInternalError(JPContext_notRunningType(), "Java Virtual Machine is not running", info);
}

static std::atomic<int> s_ParkedCount{0};

int JPContext_parkedCount()
{
	return s_ParkedCount.load();
}

void JPContext_parkAfterShutdown()
{
	s_ParkedCount.fetch_add(1);
	// Give up the right first: the interpreter must be able to continue and
	// to finalize without this thread, and a thread that holds the GIL
	// would stop every other Python thread for good.
	PyEval_SaveThread();
	JPPyThread_parkForever();
}

/**
	throw a JPInternalError if the JVM is not started
 */
void assertJVMRunning(JPContext* context, const JPStackInfo& info)
{
	JPContext_notRunningType();

	if (context == nullptr)
	{
		throw JPInternalError(_JVMNotRunning, "Java Context is null", info);
	}

	if (!context->isRunning())
	{
		throw JPInternalError(_JVMNotRunning, "Java Virtual Machine is not running", info);
	}
}

void JPContext::loadEntryPoints(const string& path)
{
	JP_TRACE_IN("JPContext::loadEntryPoints");
	JPPlatformAdapter *platform = JPPlatformAdapter::getAdapter();
	// Load symbols from the shared library
	platform->loadLibrary((char*) path.c_str());
	CreateJVM_Method = (jint(JNICALL *)(JavaVM **, void **, void *) )platform->getSymbol("JNI_CreateJavaVM");
	GetCreatedJVMs_Method = (jint(JNICALL *)(JavaVM **, jsize, jsize*))platform->getSymbol("JNI_GetCreatedJavaVMs");
	GetDefaultJavaVMInitArgs_Method = (jint(JNICALL *)(void*))platform->getSymbol("JNI_GetDefaultJavaVMInitArgs");
	JP_TRACE_OUT;
}

namespace
{

// Probe whether the JVM shared library supports JNI_VERSION_21 (JDK 21+).
// JNI_GetDefaultJavaVMInitArgs fills in the highest JNI version the JVM
// supports when asked for a version it doesn't recognize, so requesting
// 21 and checking for success tells us the JDK version without needing
// to launch the JVM first (the option we want to add is a launch option).
bool isJDK21OrLater(jint(JNICALL *getDefaultArgs)(void*))
{
	if (getDefaultArgs == nullptr)
		return false;
	JavaVMInitArgs scout;
	memset(&scout, 0, sizeof (scout));
	scout.version = 0x00150000; // JNI_VERSION_21
	return getDefaultArgs(&scout) == JNI_OK;
}

} // namespace

void JPContext::startJVM(const string& vmPath, const StringVector& args,
		bool ignoreUnrecognized, bool convertStrings, bool interrupt)
{
	JP_TRACE_IN("JPContext::startJVM");

	JP_TRACE("Convert strings", convertStrings);
	m_ConvertStrings = convertStrings;

	// Get the entry points in the shared library
	JP_TRACE("Load entry points");
	loadEntryPoints(vmPath);

	// As of JDK 22, loading native code (which JPype's support jar does via
	// System.load) from a jar on the classpath (an unnamed module) prints a
	// "restricted method" warning unless native access is explicitly
	// enabled, see https://inside.java/2024/12/09/quality-heads-up/ (#1310).
	// Default that on for JDK 21+ unless the caller already specified their
	// own --enable-native-access option.
	//
	// The option exists since JDK 17, but only 21+ can be recognized here
	// (JNI has no version constant between 10 and 19).  On a JDK that can't
	// be identified, a caller's option is passed on and the JVM is told to
	// ignore options it doesn't recognize: JDK 17 to 20 apply it, and an
	// older JDK, which would refuse to start with it, skips it.
	bool jdk21 = isJDK21OrLater(GetDefaultJavaVMInitArgs_Method);
	bool hasNativeAccessOption = false;
	for (const auto& opt : args)
	{
		if (opt.rfind("--enable-native-access", 0) == 0)
			hasNativeAccessOption = true;
	}
	StringVector finalArgs(args);
	if (jdk21 && !hasNativeAccessOption)
		finalArgs.push_back("--enable-native-access=ALL-UNNAMED");
	if (!jdk21 && hasNativeAccessOption)
	{
		JP_TRACE("JDK not known to be 21+, ignoring unrecognized options");
		ignoreUnrecognized = true;
	}

	// Determine the memory requirements
#define PAD(x) ((x+31)&~31)
	size_t mem = PAD(sizeof(JavaVMInitArgs));
	size_t oblock = mem;
	mem += PAD(sizeof(JavaVMOption)*finalArgs.size() + 1);
	size_t sblock = mem;
	for (size_t i = 0; i < finalArgs.size(); i++)
	{
		mem += PAD(finalArgs[i].size()+1);
	}

	// Pack the arguments
	JP_TRACE("Pack arguments");
	char *block = (char*) malloc(mem);
	JavaVMInitArgs* jniArgs = (JavaVMInitArgs*) block;
	memset(jniArgs, 0, mem);
	jniArgs->options = (JavaVMOption*)(&block[oblock]);

	// prepare this ...
	jniArgs->version = USE_JNI_VERSION;
	jniArgs->ignoreUnrecognized = ignoreUnrecognized;
	JP_TRACE("IgnoreUnrecognized", ignoreUnrecognized);

	jniArgs->nOptions = (jint) finalArgs.size();
	JP_TRACE("NumOptions", jniArgs->nOptions);
	size_t j = sblock;
	for (size_t i = 0; i < finalArgs.size(); i++)
	{
		JP_TRACE("Option", finalArgs[i]);
		strncpy(&block[j], finalArgs[i].c_str(), finalArgs[i].size());
		jniArgs->options[i].optionString = (char*) &block[j];
		j += PAD(finalArgs[i].size()+1);
	}

	// Launch the JVM
	JNIEnv* env = nullptr;
	JP_TRACE("Create JVM");
#ifndef WIN32
	snapshotSignals(preJVMSignalSnapshot);
	snapshotUserSignals(preJVMUserSignals);
	preJVMSignalsSaved = true;
#endif
	try
	{
		CreateJVM_Method(&m_JavaVM, (void**) &env, (void*) jniArgs);
	} catch (...)
	{
		JP_TRACE("Exception in CreateJVM?");
	}
	JP_TRACE("JVM created");
	free(jniArgs);

	if (m_JavaVM == nullptr)
	{
		JP_TRACE("Unable to start");
		JP_RAISE(PyExc_RuntimeError, "Unable to start JVM");
	}

	// Mark running for assert
	m_Running = true;

#ifndef WIN32
	snapshotSignals(jvmSignalSnapshot);
	snapshotUserSignals(jvmUserSignals);
	jvmSignalsSaved = true;
#endif

	jint jni_version = env->GetVersion();
	if (jni_version < 0x00090000)
	{
		JP_RAISE(PyExc_RuntimeError, "Java version too old. Java 9 or later is required");
	}
	initializeResources(env, interrupt);
	JP_TRACE_OUT;
}

void JPContext::attachJVM(JNIEnv* env)
{
	env->GetJavaVM(&m_JavaVM);
#ifndef ANDROID
	m_Embedded = true;
#endif
	// isRunning() (and thus assertJVMRunning(), checked on every subsequent
	// JPJavaFrame::outer()) requires m_Running - startJVM() sets this after
	// a successful launch, but attachJVM() (currently only called from
	// PyJPModule_bootstrap() on Android) never did, so every Java call
	// after a successful Android bootstrap failed with JVMNotRunning.
	m_Running = true;
	initializeResources(env, false);
}

std::string getShared()
{
#ifdef WIN32
	wchar_t wpath[MAX_PATH];
	HMODULE hm = NULL;
	if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
		GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
		(LPCWSTR) &getShared, &hm) != 0 &&
		GetModuleFileNameW(hm, wpath, MAX_PATH) != 0)
	{
		wchar_t wShortPath[MAX_PATH];
		long len = GetShortPathNameW(wpath, wShortPath, MAX_PATH);
		wchar_t* finalWPath = (len != 0) ? wShortPath : wpath;
		int utf8Len = WideCharToMultiByte(CP_UTF8, 0, finalWPath, -1, NULL, 0, NULL, NULL);
		if (utf8Len > 0) {
			std::string result(utf8Len - 1, '\0');
			WideCharToMultiByte(CP_UTF8, 0, finalWPath, -1, &result[0], utf8Len, NULL, NULL);
			return result;
		} else {
			std::cout << "[ERROR] WideCharToMultiByte failed." << std::endl;
		}
	} else {
		std::cout << "[ERROR] GetModuleFileNameW failed." << std::endl;
	}
#else
	// Linux specific
	Dl_info info;
	if (dladdr((void*)getShared, &info))
		return info.dli_fname;
#endif
	// Generic
	JPPyObject import = JPPyObject::use(PyImport_AddModule("importlib.util"));
	JPPyObject jpype = JPPyObject::call(PyObject_CallMethod(import.get(), "find_spec", "s", "_jpype"));
	JPPyObject origin = JPPyObject::call(PyObject_GetAttrString(jpype.get(), "origin"));
	return JPPyString::asStringUTF8(origin.get());
}

void JPContext::initializeResources(JNIEnv* env, bool interrupt)
{
	JPJavaFrame frame = JPJavaFrame::external(env);
	// This is the only frame that we can use until the system
	// is initialized.  Any other frame creation will result in an error.

	jclass throwableClass = (jclass) frame.FindClass("java/lang/Throwable");
	m_Throwable_GetCauseID = frame.GetMethodID(throwableClass, "getCause", "()Ljava/lang/Throwable;");
	m_Throwable_GetMessageID = frame.GetMethodID(throwableClass, "getMessage", "()Ljava/lang/String;");

	// After the JVM is created but before the context is started, we need
	// to set up all the services that the context will need.
	JP_TRACE("Initialize");

	// We need these first because if anything goes south this is the first
	// thing that will get hit.
	jclass objectClass = frame.FindClass("java/lang/Object");
	m_Object_ToStringID = frame.GetMethodID(objectClass, "toString", "()Ljava/lang/String;");
	m_Object_EqualsID = frame.GetMethodID(objectClass, "equals", "(Ljava/lang/Object;)Z");
	m_Object_HashCodeID = frame.GetMethodID(objectClass, "hashCode", "()I");
	m_Object_GetClassID = frame.GetMethodID(objectClass, "getClass", "()Ljava/lang/Class;");

	m_RuntimeException = JPClassRef(frame, (jclass) frame.FindClass("java/lang/RuntimeException"));

	jclass stringClass = frame.FindClass("java/lang/String");
	m_String_ToCharArrayID = frame.GetMethodID(stringClass, "toCharArray", "()[C");

	jclass classClass = frame.FindClass("java/lang/Class");
	m_Class_GetNameID = frame.GetMethodID(classClass, "getName", "()Ljava/lang/String;");

	// Bootloader needs to go first so we can load classes
	m_ClassLoader = new JPClassLoader(frame);

	JP_TRACE("Install native");
	// Start the rest of the services
	m_TypeManager = new JPTypeManager(frame);

	// Prepare to launch
	JP_TRACE("Start Context");
	m_ContextClass = JPClassRef(frame, (jclass) m_ClassLoader->findClass(frame, "org.jpype.JPypeContext"));
	jclass contextClass = m_ContextClass.get();
	m_Context_GetStackFrameID = frame.GetMethodID(contextClass, "getStackTrace",
			"(Ljava/lang/Throwable;Ljava/lang/Throwable;)[Ljava/lang/Object;");

	jmethodID startMethod = frame.GetStaticMethodID(contextClass, "createContext",
			"(JLjava/lang/ClassLoader;Ljava/lang/String;Z)Lorg/jpype/JPypeContext;");

	// Launch
	jvalue val[4];
	val[0].j = (jlong) this;
	val[1].l = m_ClassLoader->getBootLoader();
	val[2].l = nullptr;
	val[3].z = interrupt;

	if (!m_Embedded)
	{
		std::string shared = getShared();
		val[2].l = frame.fromStringUTF8(shared);
	}

	// Required before launch
	m_Context_GetFunctionalID = frame.GetStaticMethodID(contextClass,
			"getFunctional",
			"(Ljava/lang/Class;)Ljava/lang/String;");

	m_JavaContext = JPObjectRef(frame, frame.CallStaticObjectMethodA(contextClass, startMethod, val));

	// Post launch
	JP_TRACE("Connect resources");
	// Hook up the type manager
	jmethodID getTypeManager = frame.GetMethodID(contextClass, "getTypeManager",
			"()Lorg/jpype/manager/TypeManager;");
	m_TypeManager->m_JavaTypeManager = JPObjectRef(frame,
			frame.CallObjectMethodA(m_JavaContext.get(), getTypeManager, nullptr));

	// Set up methods after everything is start so we get better error
	// messages
	jclass reflectorClass = frame.FindClass("org/jpype/JPypeReflector");
	jfieldID reflectorField = frame.GetFieldID(contextClass, "reflector", "Lorg/jpype/JPypeReflector;");
	m_Reflector = JPObjectRef(frame, frame.GetObjectField(m_JavaContext.get(), reflectorField));
	m_CallMethodID = frame.GetMethodID(reflectorClass, "callMethod",
			"(Ljava/lang/reflect/Method;Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;");
	m_Context_collectRectangularID = frame.GetMethodID(contextClass,
			"collectRectangular",
			"(Ljava/lang/Object;)[Ljava/lang/Object;");

	m_Context_assembleID = frame.GetMethodID(contextClass,
			"assemble",
			"([ILjava/lang/Object;)Ljava/lang/Object;");

	m_Context_CreateExceptionID = frame.GetMethodID(contextClass, "createException",
			"(JJ)Ljava/lang/Exception;");
	m_Context_GetExcClassID = frame.GetMethodID(contextClass, "getExcClass",
			"(Ljava/lang/Throwable;)J");
	m_Context_GetExcValueID = frame.GetMethodID(contextClass, "getExcValue",
			"(Ljava/lang/Throwable;)J");
	m_Context_OrderID = frame.GetMethodID(contextClass, "order", "(Ljava/nio/Buffer;)Z");
	m_Context_IsPackageID = frame.GetMethodID(contextClass, "isPackage", "(Ljava/lang/String;)Z");
	m_Context_GetPackageID = frame.GetMethodID(contextClass, "getPackage", "(Ljava/lang/String;)Lorg/jpype/pkg/JPypePackage;");
	m_Context_ClearInterruptID = frame.GetStaticMethodID(contextClass, "clearInterrupt", "(Z)V");

	jclass packageClass = m_ClassLoader->findClass(frame, "org.jpype.pkg.JPypePackage");
	m_Package_GetObjectID = frame.GetMethodID(packageClass, "getObject",
			"(Ljava/lang/String;)Ljava/lang/Object;");
	m_Package_GetContentsID = frame.GetMethodID(packageClass, "getContents",
			"()[Ljava/lang/String;");
	m_Context_NewWrapperID = frame.GetMethodID(contextClass, "newWrapper",
			"(J)V");

	m_Array = JPClassRef(frame, frame.FindClass("java/lang/reflect/Array"));
	m_Array_NewInstanceID = frame.GetStaticMethodID(m_Array.get(), "newInstance",
			"(Ljava/lang/Class;[I)Ljava/lang/Object;");
	m_System = JPClassRef(frame, frame.FindClass("java/lang/System"));
	m_System_ArrayCopyID = frame.GetStaticMethodID(m_System.get(), "arraycopy",
			"(Ljava/lang/Object;ILjava/lang/Object;II)V");

	jclass bufferClass = frame.FindClass("java/nio/Buffer");
	m_Buffer_IsReadOnlyID = frame.GetMethodID(bufferClass, "isReadOnly",
			"()Z");

	jclass bytebufferClass = frame.FindClass("java/nio/ByteBuffer");
	m_Buffer_AsReadOnlyID = frame.GetMethodID(bytebufferClass, "asReadOnlyBuffer",
			"()Ljava/nio/ByteBuffer;");

	jclass comparableClass = frame.FindClass("java/lang/Comparable");
	m_CompareToID = frame.GetMethodID(comparableClass, "compareTo",
			"(Ljava/lang/Object;)I");

	jclass proxyClass = getClassLoader()->findClass(frame, "org.jpype.proxy.JPypeProxy");
	m_ProxyClass = JPClassRef(frame, proxyClass);
	m_Proxy_NewID = frame.GetStaticMethodID(m_ProxyClass.get(),
			"newProxy",
			"(Lorg/jpype/JPypeContext;JJ[Ljava/lang/Class;)Lorg/jpype/proxy/JPypeProxy;");
	m_Proxy_NewInstanceID = frame.GetMethodID(m_ProxyClass.get(),
			"newInstance",
			"()Ljava/lang/Object;");

	m_GC->init(frame);

	_java_nio_ByteBuffer = this->getTypeManager()->findClassByName("java.nio.ByteBuffer");

	// Testing code to make sure C++ exceptions are handled.
	// FIXME find a way to call this from instrumentation.
	// throw std::runtime_error("Failed");
	// Everything is started.
}

void JPContext::onShutdown()
{
	m_Running = false;
	m_GC->shutdown();
}

void JPContext::closeJNI()
{
	// Python may have gone already (the JVM exits on its own while Python
	// finalizes); there is then no GIL to order against.
#if PY_VERSION_HEX >= 0x030d0000
	if (!Py_IsInitialized() || Py_IsFinalizing())
#else
	if (!Py_IsInitialized() || _Py_IsFinalizing())
#endif
	{
		// GCOVR_EXCL_START
		m_JNIClosed.store(true);
		return;
		// GCOVR_EXCL_STOP
	}
	try
	{
		// This thread was created by the JVM and has no Python state.  The
		// state made here is dropped again by the release, and nothing is
		// kept for the thread.
		PyGILState_STATE state = PyGILState_Ensure();
		// Any thread that holds the GIL either finished its JNI region or
		// reads the flag; nothing runs between the check and the call.
		m_JNIClosed.store(true);
		PyGILState_Release(state);
	}
	// The interpreter began to finalize while this thread waited.
	JP_PY_CATCH_THREAD_EXIT
}

void JPContext::shutdownJVM(bool destroyJVM, bool freeJVM)
{
	JP_TRACE_IN("JPContext::shutdown");
	if (m_JavaVM == nullptr)
		JP_RAISE(PyExc_RuntimeError, "Attempt to shutdown without a live JVM");
	// The atexit hook shuts down again after an explicit shutdownJVM().  The
	// JVM is gone by then, so leave the signal handlers alone and don't
	// destroy it twice.
	if (m_Destroyed)
		return;
	//	if (m_Embedded)
	//		JP_RAISE(PyExc_RuntimeError, "Cannot shutdown from embedded Python");

#ifndef WIN32
	// Shutdown arms safepoints while hook threads run compiled code; make
	// sure the JVM's signal handlers are still in place before starting.
	restoreJVMSignals();
#endif

	// Wait for all non-demon threads to terminate
	if (destroyJVM)
	{
		JP_TRACE("Destroy JVM");
		{
			JPPyCallRelease call;
			m_JavaVM->DestroyJavaVM();
		}
		// The Java shutdown hook normally clears m_Running, but it is skipped
		// if a user shutdown hook throws first; the JVM is gone either way.
		m_Destroyed = true;
		m_Running = false;
		// This thread holds the GIL again.  The hook normally closed the
		// interface already; set it here for a hook that did not get to it.
		m_JNIClosed.store(true);
#ifndef WIN32
		restorePreJVMSignals();
#endif
	}

	// unload the jvm library
	if (freeJVM)
	{
		JP_TRACE("Unload JVM");
		m_JavaVM = nullptr;
		JPPlatformAdapter::getAdapter()->unloadLibrary();
	}

	JP_TRACE("Delete resources");
	for (auto & m_Resource : m_Resources)
	{
		delete m_Resource;
	}
	m_Resources.clear();

	JP_TRACE_OUT;
}

void JPContext::ReleaseGlobalRef(jobject obj)
{
	JP_TRACE_IN("JPContext::ReleaseGlobalRef", obj);
	// Check if the JVM is already shutdown
	if (m_JavaVM == nullptr)
		return;
	JP_JNI_NOOP();

	// Get the environment and release the resource if we can.
	// Do not attach the thread if called from an unattached thread it is
	// likely a shutdown anyway.
	JNIEnv* env;
	jint res = m_JavaVM->functions->GetEnv(m_JavaVM, (void**) &env, USE_JNI_VERSION);
	if (res != JNI_EDETACHED)
		env->functions->DeleteGlobalRef(env, obj);
	JP_TRACE_OUT;
}

void JPContext::ReleaseWeakGlobalRef(jweak obj)
{
	JP_TRACE_IN("JPContext::ReleaseWeakGlobalRef", obj);
	// Check if the JVM is already shutdown
	if (m_JavaVM == nullptr)
		return;  // GCOVR_EXCL_LINE
	JP_JNI_NOOP();

	// As with ReleaseGlobalRef, do not attach the thread if called from an
	// unattached thread.  This runs from destructors, and attaching here
	// would leave a thread that the user detached attached again.  On an
	// unattached thread the weak global handle is left allocated until JVM
	// teardown; it does not keep its referent alive.
	JNIEnv* env;
	jint res = m_JavaVM->functions->GetEnv(m_JavaVM, (void**) &env, USE_JNI_VERSION);
	if (res == JNI_OK)
		env->functions->DeleteWeakGlobalRef(env, obj);
	JP_TRACE_OUT;  // GCOVR_EXCL_LINE
}

/*****************************************************************************/
// Thread code
//
// AttachCurrentThread{,AsDaemon}() registers the calling native thread with
// the JVM; JNI has no mechanism of its own to notice when that thread later
// exits. A thread that JPype attached (either explicitly via
// attachCurrentThread()/attachCurrentThreadAsDaemon(), or implicitly via
// getEnv() the first time an arbitrary native thread happens to call into
// Java -- e.g. a plain Python threading.Thread that touches a Java object
// once and returns) but that never calls detachCurrentThread() before
// exiting leaks its JVM-side thread attachment permanently: HotSpot has no
// way to detect that the underlying OS thread is gone. This is a real,
// unbounded leak proportional to thread count, not call count -- confirmed
// via the leak-sweep harness on jpype.synchronized() driven from a
// short-lived worker-thread pool (test_synchronized.py's testSynchronized).
//
// Fixed with a per-thread destructor callback (pthread TLS on POSIX, fiber
// local storage on Windows -- TlsAlloc has no destructor callback, FLS
// does) that runs automatically when the OS thread exits, whether or not
// anything else ran on that thread's way out. The callback detaches for
// us if we're still attached at that point.
namespace
{
#ifdef WIN32

	VOID WINAPI autoDetachOnThreadExit(PVOID value)
	{
		// FLS's callback contract guarantees this is only called with the
		// actual stored value, which registerAutoDetach() never sets to
		// null -- this can't be exercised without violating that
		// contract, kept purely as defense-in-depth.
		if (value == nullptr)
			return;  // GCOVR_EXCL_LINE
		// The JVM may have been shut down -- and its shared library
		// unloaded (JPPlatformAdapter::unloadLibrary(), called from
		// JPContext::shutdownJVM() when freeJVM is set) -- in the time
		// between this thread's attach and its eventual exit, since
		// nothing orders those two events relative to each other. Calling
		// through the JavaVM* captured at attach time in that case would
		// dereference a dangling pointer into a library that may no
		// longer be mapped at all. JPContext_global is only ever null
		// before the very first JVM start, long before any thread could
		// have registered this callback -- checked anyway, since touching
		// the stale pointer on the (believed-impossible) chance it
		// happened would be unsafe rather than merely redundant.
		if (JPContext_global == nullptr)
			return;  // GCOVR_EXCL_LINE
		if (!JPContext_global->isRunning())
			return;
		JavaVM* vm = (JavaVM*) value;
		// AttachCurrentThread{,AsDaemon}() is documented to be a no-op if
		// this thread is already attached, so calling it first -- rather
		// than assuming we know this thread's current attachment state --
		// guarantees the DetachCurrentThread below is always valid to
		// call, regardless of what may have happened to this thread's
		// attachment between registerAutoDetach() and now.
		JNIEnv* env;
		vm->AttachCurrentThreadAsDaemon((void**) &env, nullptr);
		vm->DetachCurrentThread();
	}

	DWORD autoDetachSlot()
	{
		static DWORD slot = FlsAlloc(autoDetachOnThreadExit);
		return slot;
	}

	void registerAutoDetach(JavaVM* vm)
	{
		DWORD slot = autoDetachSlot();
		if (FlsGetValue(slot) == nullptr)
			FlsSetValue(slot, vm);
	}

	void unregisterAutoDetach()
	{
		FlsSetValue(autoDetachSlot(), nullptr);
	}

#else

	void autoDetachOnThreadExit(void* value)
	{
		// pthread's destructor contract guarantees this is only called
		// with the actual stored value, which registerAutoDetach() never
		// sets to null -- this can't be exercised without violating that
		// contract, kept purely as defense-in-depth.
		if (value == nullptr)
			return;  // GCOVR_EXCL_LINE
		// The JVM may have been shut down -- and its shared library
		// unloaded (JPPlatformAdapter::unloadLibrary(), called from
		// JPContext::shutdownJVM() when freeJVM is set) -- in the time
		// between this thread's attach and its eventual exit, since
		// nothing orders those two events relative to each other. Calling
		// through the JavaVM* captured at attach time in that case would
		// dereference a dangling pointer into a library that may no
		// longer be mapped at all. JPContext_global is only ever null
		// before the very first JVM start, long before any thread could
		// have registered this callback -- checked anyway, since touching
		// the stale pointer on the (believed-impossible) chance it
		// happened would be unsafe rather than merely redundant.
		if (JPContext_global == nullptr)
			return;  // GCOVR_EXCL_LINE
		if (!JPContext_global->isRunning())
			return;
		JavaVM* vm = (JavaVM*) value;
		// AttachCurrentThread{,AsDaemon}() is documented to be a no-op if
		// this thread is already attached, so calling it first -- rather
		// than assuming we know this thread's current attachment state --
		// guarantees the DetachCurrentThread below is always valid to
		// call, regardless of what may have happened to this thread's
		// attachment between registerAutoDetach() and now.
		JNIEnv* env;
		// Same header divergence as in JPContext::attachCurrentThread():
		// Android's NDK jni.h wants JNIEnv**, desktop jni.h wants void**.
#ifdef ANDROID
		vm->AttachCurrentThreadAsDaemon(&env, nullptr);
#else
		vm->AttachCurrentThreadAsDaemon((void**) &env, nullptr);
#endif
		vm->DetachCurrentThread();
	}

	pthread_key_t autoDetachKey()
	{
		static pthread_key_t key = []() {
			pthread_key_t k;
			pthread_key_create(&k, autoDetachOnThreadExit);
			return k;
		}();
		return key;
	}

	void registerAutoDetach(JavaVM* vm)
	{
		pthread_key_t key = autoDetachKey();
		if (pthread_getspecific(key) == nullptr)
			pthread_setspecific(key, vm);
	}

	void unregisterAutoDetach()
	{
		pthread_setspecific(autoDetachKey(), nullptr);
	}

#endif
} // namespace

void JPContext::attachCurrentThread()
{
	JP_JNI_RAISE();
	JNIEnv* env;
	// AttachCurrentThread's declared penv type differs by platform: the
	// standard Oracle/OpenJDK jni.h (desktop) declares it `void**`, while
	// Android's NDK jni.h declares it `JNIEnv**` - a genuine, incompatible
	// header divergence (not a style choice), so a single cast expression
	// can't satisfy both without triggering a compile error on one side.
#ifdef ANDROID
	jint res = m_JavaVM->functions->AttachCurrentThread(m_JavaVM, &env, nullptr);
#else
	jint res = m_JavaVM->functions->AttachCurrentThread(m_JavaVM, (void**) &env, nullptr);
#endif
	if (res != JNI_OK)
		JP_RAISE(PyExc_RuntimeError, "Unable to attach to thread");
	registerAutoDetach(m_JavaVM);
}

void JPContext::attachCurrentThreadAsDaemon()
{
	JP_JNI_RAISE();
	JNIEnv* env;
#ifdef ANDROID
	jint res = m_JavaVM->functions->AttachCurrentThreadAsDaemon(m_JavaVM, &env, nullptr);
#else
	jint res = m_JavaVM->functions->AttachCurrentThreadAsDaemon(m_JavaVM, (void**) &env, nullptr);
#endif
	if (res != JNI_OK)
		JP_RAISE(PyExc_RuntimeError, "Unable to attach to thread as daemon");
	registerAutoDetach(m_JavaVM);
}

bool JPContext::isThreadAttached()
{
	JP_JNI_NOOP(false);
	JNIEnv* env;
	return JNI_OK == m_JavaVM->functions->GetEnv(m_JavaVM, (void**) &env, USE_JNI_VERSION);
}

void JPContext::detachCurrentThread()
{
	JP_JNI_NOOP();
	m_JavaVM->functions->DetachCurrentThread(m_JavaVM);
	unregisterAutoDetach();
}

JNIEnv* JPContext::getEnv()
{
	JP_JNI_RAISE();
	JNIEnv* env = nullptr;
	if (m_JavaVM == nullptr)
	{
		JP_RAISE(PyExc_RuntimeError, "JVM is null");
	}

	// Get the environment
	jint res = m_JavaVM->functions->GetEnv(m_JavaVM, (void**) &env, USE_JNI_VERSION);

	// If we don't have an environment then we are in a thread, so we must attach
	if (res == JNI_EDETACHED)
	{
		// We will attach as daemon so that the newly attached thread does
		// not deadlock the shutdown.  The user can convert later if they want.
#ifdef ANDROID
		res = m_JavaVM->AttachCurrentThreadAsDaemon(&env, nullptr);
#else
		res = m_JavaVM->AttachCurrentThreadAsDaemon((void**) &env, nullptr);
#endif
		if (res != JNI_OK)
		{
			JP_RAISE(PyExc_RuntimeError, "Unable to attach to local thread");
		}
		registerAutoDetach(m_JavaVM);
	}
	return env;
}

extern "C" JNIEXPORT void JNICALL Java_org_jpype_JPypeContext_onShutdown
(JNIEnv *env, jobject obj, jlong contextPtr)
{
	((JPContext*) contextPtr)->onShutdown();
}

extern "C" JNIEXPORT void JNICALL Java_org_jpype_JPypeContext_closeJNI
(JNIEnv *env, jobject obj, jlong contextPtr)
{
	((JPContext*) contextPtr)->closeJNI();
}

/**********************************************************************
 * Interrupts are complex.   Both Java and Python want to handle the
 * interrupt, but only one can be in control.  Java starts later and
 * installs its handler over Python as a chain.  If Java handles it then
 * the JVM will terminate which leaves Python with a bunch of bad
 * references which tends to lead to segfaults.  So we need to disable
 * the Java one by routing it back to Python.  But if we do so then
 * Java wont respect Ctrl+C.  So we need to handle the interrupt, convert
 * it to a wait interrupt so that Java can break at the next I/O and
 * then trip Python signal handler so the Python gets the interrupt.
 *
 * But this leads to a few race conditions.
 *
 * If the control is in Java then it will get the interrupt next time
 * it hits Python code when the returned object is checked resulting
 * InterruptedException.  Now we have two exceptions on the stack,
 * the one from Java and the one from Python.  We check to see if
 * Python has a pending interrupt and eat the Java one.
 *
 * If the control is in Java and it hits an I/O call.  This generates
 * InterruptedException which again transfers control to Python where
 * the Exception is resolved.
 *
 * If the control is in Python when the interrupt occurs, then
 * we have a bogus Java interrupt sitting on the main thread that the next
 * Java call will trip over.  So we need to call clearInterrupt(false).
 * This checks clears the interrupt in C++ and in Java.
 *
 */

static std::atomic<int> interruptState{0};
// Nonzero while interruptPy() is between recording the signal and setting
// interruptState.  With the GIL nobody can observe that window, because
// interruptPy() holds the GIL across it.  On a free-threaded build the main
// thread keeps running, so hasInterrupt() waits for the window to close.
static std::atomic<int> interruptBusy{0};
extern "C" JNIEXPORT void JNICALL Java_org_jpype_JPypeSignal_interruptPy
(JNIEnv *env, jclass cls, jint signal, jobject mainThread)
{
	// This runs on the JVM's signal handler thread, which Python has never
	// seen.  PyErr_SetInterruptEx() compares the handler registered for the
	// signal with SIG_DFL and SIG_IGN, and that needs an attached thread state.
	// Without one the process crashes in PyObject_RichCompareBool() whenever
	// Python's handler is still the default (always true for SIGTERM in a
	// script).
	JPPyCallAcquire callback;
	// After the thread state is acquired: with the GIL, a main thread that
	// waited in hasInterrupt() while holding the GIL would deadlock with us.
	interruptBusy.fetch_add(1);
#if PY_MINOR_VERSION<10
	PyErr_SetInterrupt();
#else
	PyErr_SetInterruptEx((int) signal);
#endif
	// Wake the main thread while still holding the GIL.  The main thread can
	// only look at the signal that was just recorded, or make its next Java
	// call, after it has the GIL back, and by then its Java interrupt flag is
	// set.  Without a GIL, interruptBusy gives the same guarantee: the main
	// thread may handle the signal right away, but its next Java call waits
	// in hasInterrupt() until the flag and interruptState are set.
	// Waking it before recording the signal lets it convert the
	// InterruptedException before the signal is pending, and waking it after
	// releasing the GIL lets a main thread that already handled the signal
	// make a Java call that the late interrupt then hits.
	if (mainThread != nullptr && !JPContext_jniBlocked())
	{
		jmethodID interrupt = env->GetMethodID(env->GetObjectClass(mainThread), "interrupt", "()V");
		if (interrupt != nullptr)
			env->CallVoidMethod(mainThread, interrupt);
		if (env->ExceptionCheck())
			env->ExceptionClear();
	}
	// Last: interruptState tells the main thread's next Java call (see
	// PyJPMethod_call) to clear the Java interrupt flag, so it must not be set
	// before the flag it is meant to clear.  Set earlier, the next Java call of
	// a running main thread consumes it, finds nothing to clear, and the
	// interrupt that arrives afterwards stays on the main thread.
	interruptState.store(1);
	interruptBusy.fetch_sub(1);
}

extern "C" JNIEXPORT void JNICALL Java_org_jpype_JPypeSignal_acknowledgePy
(JNIEnv *env, jclass cls)
{
	interruptState.store(0);
}

int hasInterrupt()
{
#ifdef Py_GIL_DISABLED
	// interruptPy() is done in a few instructions and one JNI call, so yield
	// instead of locking.  Detached while waiting, so a stop-the-world request
	// is not held up.  Callers hold an attached thread state.
	while (interruptBusy.load() != 0)
	{
		Py_BEGIN_ALLOW_THREADS
		std::this_thread::yield();
		Py_END_ALLOW_THREADS
	}
#endif
	return interruptState.load() != 0;
}
