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
#include "jp_proxy.h"
#include "jp_classloader.h"
#include "jp_reference_queue.h"
#include "jp_primitive_accessor.h"
#include "jp_boxedtype.h"
#include "jp_functional.h"
#include <chrono>
#include <cstdio>
#include <thread>
#ifdef WIN32
#include <Windows.h>
#elif defined(__linux__)
#include <sys/syscall.h>
#include <unistd.h>
#endif

// NumPy before 2.3 gives numpy.bool_ an __index__, so the integer conversions
// take it as implicit.  It is not an integer, so a proxy may not return it for
// one without a stated conversion, whatever the NumPy version.
static bool isNumPyBoolForInteger(JPClass* cls, PyObject* value)
{
	if (!PyJP_IsInstanceSingle(value, (PyTypeObject*) _numpy_bool_type))
		return false;
	JPContext *context = JPContext_global;
	return cls == context->_byte || cls == context->_java_lang_Byte
			|| cls == context->_short || cls == context->_java_lang_Short
			|| cls == context->_int || cls == context->_java_lang_Integer
			|| cls == context->_long || cls == context->_java_lang_Long;
}

// A proxy return value must convert implicitly to the declared Java return
// type; an explicit conversion (a narrowing such as float to int) is refused,
// the same as for a method argument.
static void requireImplicitReturn(JPClass* cls, JPMatch& match)
{
	JPMatch::Type type = cls->findJavaConversion(match);
	if (type == JPMatch::_explicit
			|| (type > JPMatch::_explicit && isNumPyBoolForInteger(cls, match.object)))
		JP_RAISE(PyExc_TypeError, "Return value requires an explicit conversion to the required type.");
	if (type < JPMatch::_implicit)
		JP_RAISE(PyExc_TypeError, "Return value is not compatible with required type.");
}

JPPyObject getArgs(jlongArray parameterTypePtrs,
		jobjectArray args, PyObject* self, int addSelf)
{
	JP_TRACE_IN("JProxy::getArgs");
	JPJavaFrame frame = JPJavaFrame::outer();
	jsize argLen = frame.GetArrayLength(parameterTypePtrs);
	jsize extra = addSelf?1:0;
	JPPyObject pyargs = JPPyObject::call(PyTuple_New(argLen+extra));
	JPPrimitiveArrayAccessor<jlongArray, jlong*> accessor(frame, parameterTypePtrs,
			&JPJavaFrame::GetLongArrayElements, &JPJavaFrame::ReleaseLongArrayElements);

	if (addSelf)
	{
		Py_IncRef(self);
		PyTuple_SetItem(pyargs.get(), 0, self);
	}
	jlong* types = accessor.get();
	for (jsize i = 0; i < argLen; i++)
	{
		jobject obj = frame.GetObjectArrayElement(args, i);
		JPClass* type = frame.findClassForObject(obj);
		if (type == nullptr)
			type = reinterpret_cast<JPClass*> (types[i]);
		JPValue val = type->getValueFromObject(frame, JPValue(type, obj));
		PyTuple_SetItem(pyargs.get(), i+extra, type->convertToPythonObject(frame, val, false).keep());
	}
	return pyargs;
	JP_TRACE_OUT;
}

// GCOVR_EXCL_START
// A daemon-thread proxy can still be blocked inside the Python call below
// when shutdownJVM() runs: DestroyJavaVM() only waits for non-daemon Java
// threads, so it returns - and JPContext::shutdownJVM() then frees every
// JPClass/context resource - while this thread is still parked. Once that
// has happened we can neither convert a return value/exception back to
// Java (the classes needed to do so are gone) nor safely return into the
// JNI call stack we were invoked from (it belongs to a destroyed JVM), so
// this thread must never execute another instruction that touches JVM or
// JPype state. Warn once, then get this thread off the JVM's corpse for
// good - by hard-terminating it where that is safe, or parking it forever
// where it is not.
//
// Coverage is excluded: exercising this requires destroying the JVM out
// from under a live thread, which by design never returns.
[[noreturn]] static void abandonThreadAfterShutdown(PyObject* rawReturn)
{
	Py_XDECREF(rawReturn);
	fprintf(stderr, "JPype: Application error, blocked python proxy attached "
			"as a daemon thread and called after JVM shutdown. %s\n",
#if defined(WIN32) || defined(__linux__)
			"Terminating thread."
#else
			"Parking thread permanently."
#endif
			);
	fflush(stderr);

	// Release the GIL we are still holding (via the caller's outer
	// JPPyCallAcquire) with a direct C-API call rather than letting that
	// RAII object's destructor do it during a stack unwind. Skipping this
	// step entirely and terminating while still holding the GIL would hard
	// freeze the rest of the interpreter forever, since no other Python
	// thread could ever acquire it again.
	PyEval_SaveThread();

	// pthread_exit() is deliberately not used here: on glibc it unwinds the
	// C++ stack via the same forced-unwind mechanism as pthread_cancel(),
	// which would run JPJavaFrame's/JPPyCallAcquire's destructors (touching
	// the destroyed JVM) as it passes through them - and, independently of
	// that, JNI flatly forbids letting any exception cross back out through
	// the JVM's own native-method call stub beneath us, which a forced
	// unwind would attempt to do. We must not unwind through that stack at
	// all, only step around it.
#if defined(WIN32)
	// Terminates only this thread - no destructors run, no SEH unwinding -
	// and unlike a pthread stack, Windows itself reclaims the thread's
	// stack on the way out. Clean and safe for exactly this "abandon
	// everything left on this stack" situation.
	ExitThread(1);
#elif defined(__linux__)
	// The raw exit syscall (as opposed to glibc's exit()/exit_group()
	// wrapper, which would tear down the whole process) terminates only the
	// calling thread, with no unwinding and no cleanup handlers run. The
	// trade-off is that it also skips NPTL's own stack teardown, so this
	// thread's stack is leaked for the remaining life of the process - a
	// small, bounded, one-time cost, and the only way on this platform to
	// guarantee we never execute another instruction on top of a destroyed
	// JVM. Not extended to other POSIX platforms (e.g. macOS): raw syscall
	// numbers are not a stable ABI there, and getting this wrong risks
	// tearing down the whole process instead of just this thread.
	syscall(SYS_exit, 0);
#endif

	// Either this thread was just terminated above, or (on platforms
	// without a verified-safe hard-terminate primitive) fall back to
	// parking: it must never execute another instruction that touches JVM
	// or JPype state, but it is safe to simply never do so again.
	for (;;)
		std::this_thread::sleep_for(std::chrono::hours(24));
}
// GCOVR_EXCL_STOP

extern "C" JNIEXPORT jobject JNICALL Java_org_jpype_proxy_JPypeProxy_hostInvoke(
		JNIEnv *env, jclass clazz,
		jlong contextPtr, jstring name,
		jlong hostObj,
		jlong returnTypePtr,
		jlongArray parameterTypePtrs,
		jobjectArray args,
		jobject missing)
{
	JPJavaFrame frame = JPJavaFrame::entry(env);

	// We need the resources to be held for the full duration of the proxy.
	JPPyCallAcquire callback;

	// The shutdown hook may have run while this thread waited for the GIL.
	// It releases the Python objects that Java holds, the proxy for this
	// call among them, so nothing passed in may be used.
	if (!JPContext_global->isRunning())
		abandonThreadAfterShutdown(nullptr); // GCOVR_EXCL_LINE

	try
	{
		JP_TRACE_IN("JPype_InvocationHandler_hostInvoke");
		JP_TRACE("hostObj", (void*) hostObj);
		try
		{
			// GCOVR_EXCL_START
			// Sanity check, should never be hit
			if (hostObj == 0)
			{
				JP_JNI_PARK();
				env->functions->ThrowNew(env, JPContext_global->m_RuntimeException.get(),
						"host reference is null");
				return nullptr;
			}
			// GCOVR_EXCL_STOP

			string cname = frame.toStringUTF8(name);
			JP_TRACE("Get callable for", cname);

			// Get the callable object
			int addSelf = 0;
			JPProxy* proxy = (JPProxy*) hostObj;
			JPPyObject callable(proxy->getCallable(cname, addSelf));

			// If method can't be called, throw an exception
			if (callable.isNull() || callable.get() == Py_None)
			{
				// getCallable may have run Python code that gave up the GIL.
				JP_JNI_PARK();
				return missing;
			}

			// Find the return type
			auto* returnClass = (JPClass*) returnTypePtr;
			JP_TRACE("Get return type", returnClass->getCanonicalName());

			// convert the arguments into a python list
			JP_TRACE("Convert arguments");
			JPPyObject pyargs = getArgs(parameterTypePtrs, args, proxy->m_Instance->m_Target, addSelf);

			JP_TRACE("Call Python");
			PyObject* rawReturn = nullptr;
			try
			{
				rawReturn = PyObject_Call(callable.get(), pyargs.get(), nullptr);
			}
			// The interpreter began to finalize while the Python code was
			// waiting without the GIL.  Nothing in this frame may be
			// destroyed and the Java frames beneath it may not be reached.
			JP_PY_CATCH_THREAD_EXIT

			// The JVM may have been destroyed while we were blocked in the
			// call above (see abandonThreadAfterShutdown()).
			if (!JPContext_global->isRunning())
				abandonThreadAfterShutdown(rawReturn); // GCOVR_EXCL_LINE

			JPPyObject returnValue = JPPyObject::call(rawReturn);

			JP_TRACE("Handle return", Py_TYPE(returnValue.get())->tp_name);
			if (returnClass == JPContext_global->_void)
			{
				JP_TRACE("Void return");
				return nullptr;
			}

			// This is a SystemError where the caller return null without
			// setting a Python error.
			if (returnValue.isNull())
			{
				JP_TRACE("Null return");
				JP_RAISE(PyExc_TypeError, "Return value is null when it cannot be");
			}

			// We must box here.
			JPMatch returnMatch(&frame, returnValue.get());
			// The return value is held to the same standard as a method
			// argument: an implicit conversion is accepted, but an explicit
			// one (such as narrowing 1.5 to an int) is not, as that would
			// silently change the value.
			if (returnClass->isPrimitive())
			{
				JP_TRACE("Box return");
				requireImplicitReturn(returnClass, returnMatch);
				jvalue res = returnMatch.convert();
				auto *boxed =  dynamic_cast<JPBoxedType *>( (dynamic_cast<JPPrimitiveType*>( returnClass))->getBoxedClass(frame));
				jvalue res2;
				res2.l = boxed->box(frame, res);
				return frame.keep(res2.l);
			}

			JP_TRACE("Check return conversion");
			requireImplicitReturn(returnClass, returnMatch);

			JP_TRACE("Convert return to", returnClass->getCanonicalName());
			jvalue res = returnMatch.convert();
			return frame.keep(res.l);
		} catch (JPBaseError& ex)
		{
			JP_TRACE("JPBaseError raised");
			// The shutdown hook stopped JPype while this call was in
			// progress.  The error cannot be converted for Java any more,
			// and the Java caller may not be resumed.
			if (!JPContext_global->isRunning())
				abandonThreadAfterShutdown(nullptr); // GCOVR_EXCL_LINE
			ex.toJava();
		} catch (...)  // GCOVR_EXCL_LINE
		{
			JP_TRACE("Other Exception raised");
			JP_JNI_PARK();
			env->functions->ThrowNew(env, JPContext_global->m_RuntimeException.get(),
					"unknown error occurred");
		}
		return nullptr;
		JP_TRACE_OUT;  // GCOVR_EXCL_LINE
	}
	catch (...) // JP_TRACE_OUT implies a throw but that is not allowed. 
	{}
	return NULL;
}

JPProxy::JPProxy(PyJPProxy* inst, JPClassList& intf)
: m_Instance(inst), m_InterfaceClasses(intf)
{
	JP_TRACE_IN("JPProxy::JPProxy");
	JPJavaFrame frame = JPJavaFrame::outer();

	// Convert the interfaces to a Class[]
	jobjectArray ar = frame.NewObjectArray((int) intf.size(),
			JPContext_global->_java_lang_Class->getJavaClass(), nullptr);
	for (unsigned int i = 0; i < intf.size(); i++)
	{
		frame.SetObjectArrayElement(ar, i, intf[i]->getJavaClass());
	}
	jvalue v[4];
	v[0].l = JPContext_global->getJavaContext();
	v[1].j = (jlong) this;
	v[2].j = (jlong) & JPProxy::releaseProxyPython;
	v[3].l = ar;

	// Create the proxy
	jobject proxy = frame.CallStaticObjectMethodA(JPContext_global->m_ProxyClass.get(),
			JPContext_global->m_Proxy_NewID, v);
	m_Proxy = JPObjectRef(proxy);
	m_Ref = nullptr;
	JP_TRACE_OUT;
}

JPProxy::~JPProxy()
{
	try
	{
		if (m_Ref != nullptr && JPContext_global->isRunning())
		{
			JPContext_global->ReleaseWeakGlobalRef(m_Ref);
		}
	} catch (...)  // GCOVR_EXCL_LINE
	{
		// Cannot throw
	}
}

void JPProxy::releaseProxyPython(void* host)
{
	Py_XDECREF(((JPProxy*) host)->m_Instance);
}

jvalue JPProxy::getProxy()
{
	JP_TRACE_IN("JPProxy::getProxy");
	JPJavaFrame frame = JPJavaFrame::inner();

	jobject instance = nullptr;
	if (m_Ref != nullptr)
	{
		instance = frame.NewLocalRef(m_Ref);
	}

	if (instance == nullptr)
	{
		// The previous instance was collected.  A cleared weak global
		// reference still holds its JNI handle until it is deleted, so
		// release it before it is replaced.  Cleared first so that a failure
		// below cannot leave a deleted handle for the destructor.
		if (m_Ref != nullptr)
		{
			jweak old = m_Ref;
			m_Ref = nullptr;
			frame.DeleteWeakGlobalRef(old);
		}

		// Use the proxy to make an instance
		JP_TRACE("Create handler");
		// The matching decref lives in releaseProxyPython, which only
		// ever runs via the Java-side phantom-ref callback on m_Ref --
		// that callback can't fire unless both calls below succeed. If
		// either throws (Proxy.newInstance() failing on the Java side,
		// or the weak-global-ref creation itself raising), the incref
		// must be undone here instead or m_Instance leaks one reference
		// permanently.
		Py_INCREF(m_Instance);
		try
		{
			instance = frame.CallObjectMethodA(m_Proxy.get(),
					JPContext_global->m_Proxy_NewInstanceID, nullptr);
			m_Ref = frame.NewWeakGlobalRef(instance);
		} catch (...)
		{
			Py_DECREF(m_Instance);
			throw;
		}
	}
	jvalue out;
	out.l = frame.keep(instance);
	return out;
	JP_TRACE_OUT;
}

JPProxyType::JPProxyType(JPJavaFrame& frame,
		jclass clss,
		const string& name,
		JPClass* super,
		JPClassList& interfaces,
		jint modifiers)
: JPClass(frame, clss, name, super, interfaces, modifiers)
{
	jclass proxyClass = frame.FindClass("java/lang/reflect/Proxy");
	m_ProxyClass = JPClassRef(frame, proxyClass);
	m_GetInvocationHandlerID = frame.GetStaticMethodID(proxyClass, "getInvocationHandler",
			"(Ljava/lang/Object;)Ljava/lang/reflect/InvocationHandler;");
	m_InstanceID = frame.GetFieldID(clss, "instance", "J");
}

JPProxyType::~JPProxyType()
= default;

JPPyObject JPProxyType::convertToPythonObject(JPJavaFrame& frame, jvalue val, bool cast)
{
	JP_TRACE_IN("JPProxyType::convertToPythonObject");
	jobject ih = frame.CallStaticObjectMethodA(m_ProxyClass.get(),
			m_GetInvocationHandlerID, &val);

	JPProxy *proxy = (JPProxy*) frame.GetLongField(ih, m_InstanceID);
	PyJPProxy *pproxy = proxy->m_Instance;

	// Is it a native Python object
	if (pproxy->m_Convert && pproxy->m_Target != Py_None)
		return JPPyObject::use(pproxy->m_Target);

	// Is it a user extended class
	if (pproxy->m_Dispatch == Py_None)
		return JPPyObject::use((PyObject*) pproxy);

	// Return the Proxy itself
	JP_TRACE("Target", pproxy);
	return JPPyObject::use((PyObject*) pproxy);
	JP_TRACE_OUT;  // GCOVR_EXCL_LINE
}

JPProxyDirect::JPProxyDirect(PyJPProxy* inst, JPClassList& intf)
: JPProxy(inst, intf)
{
}

JPProxyDirect::~JPProxyDirect()
= default;

/** Look up an attribute by a Java method name.  The name may hold an
 * unpaired surrogate, which PyObject_GetAttrString (strict UTF-8) cannot
 * spell, so the name is decoded with surrogatepass first.
 */
static PyObject *getAttrByName(PyObject *obj, const string& name)
{
	PyObject *key = PyUnicode_DecodeUTF8(name.c_str(), (Py_ssize_t) name.size(), "surrogatepass");
	if (key == nullptr)
		return nullptr;
	PyObject *out = PyObject_GetAttr(obj, key);
	Py_DECREF(key);
	return out;
}

JPPyObject JPProxyDirect::getCallable(const string& cname, int& addSelf)
{
	return JPPyObject::accept(getAttrByName((PyObject*) m_Instance, cname));
}

JPProxyIndirect::JPProxyIndirect(PyJPProxy* inst, JPClassList& intf)
: JPProxy(inst, intf)
{
}

JPProxyIndirect::~JPProxyIndirect()
= default;

JPPyObject JPProxyIndirect::getCallable(const string& cname, int& addSelf)
{
	JPPyObject out = JPPyObject::accept(getAttrByName(m_Instance->m_Dispatch, cname));
	if (!out.isNull())
	{
		addSelf = (m_Instance->m_Dispatch != m_Instance->m_Target) && (m_Instance->m_Target != Py_None);
		return out;
	}
	return JPPyObject::accept(getAttrByName((PyObject*) m_Instance, cname));
}

JPProxyFunctional::JPProxyFunctional(PyJPProxy* inst, JPClassList& intf)
: JPProxy(inst, intf)
{
	m_Functional = dynamic_cast<JPFunctional*>( intf[0]);
}

JPProxyFunctional::~JPProxyFunctional()
= default;

JPPyObject JPProxyFunctional::getCallable(const string& cname, int& addSelf)
{
	if (cname == m_Functional->getMethod())
		return JPPyObject::accept(PyObject_GetAttrString(m_Instance->m_Dispatch, "__call__"));
	return JPPyObject::accept(getAttrByName((PyObject*) m_Instance, cname));
}
