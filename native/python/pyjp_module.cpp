// --- file: python/pyjp_module.cpp ---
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
#include "jp_primitive_accessor.h"
#include "jp_gc.h"
#include "jp_proxy.h"

#ifdef WIN32
#include <Windows.h>
#endif

void PyJPModule_installGC(PyObject* module);

bool _jp_cpp_exceptions = false;

static PyObject *PyJPModule_convertBuffer(JPContext* context, JPPyBuffer& buffer, PyObject *dtype, PyObject *source);
static PyObject *PyJPModule_convertBufferFallback(PyObject *source, PyObject *dtype);

// _jpype lifecycle for Python launch:
//   INIT - The init creates all the basic types
//   CONFIG - jpype module then has to be initialized which will then insert addition resources.
//   GC - Garbage collection hooks are installed.
//   PRE - PyJPModule_loadResources is then called to pick up resources typically at startJVM time>
//   START - JVM is started.
//   POST - when the startJVM is completed then PyJPModule_ready is called to get the last resources.
//   RUN - all resources are available
//   STOP - Ends the JVM and frees all resources in Java side releasing Java referenced Python resources.
//   FREE - Module held resources are released.
//
// Bootstrapping order is critical as exception reporting depends on resources that are loaded in the
// start stage.  Errors between START and POST may be fatal if the exception path is incomplete.

// To ensure no leaks (requires C++ linkage)

class JPViewWrapper
{
public:

	JPViewWrapper()
	{
		view = new Py_buffer();
	}

	~JPViewWrapper()
	{
		delete view;
	}
	Py_buffer *view;
} ;

PyObject* _JArray = nullptr;
PyObject* _JChar = nullptr;
PyObject* _JObject = nullptr;
PyObject* _JInterface = nullptr;
PyObject* _JException = nullptr;
PyObject* _JClassPre = nullptr;
PyObject* _JClassPost = nullptr;
PyObject* _JClassDoc = nullptr;
PyObject* _JMethodDoc = nullptr;
PyObject* _JMethodAnnotations = nullptr;
PyObject* _JMethodCode = nullptr;
PyObject* _JObjectKey = nullptr;
PyObject* _JVMNotRunning = nullptr;

#ifdef __cplusplus
extern "C"
{
#endif



static int PyJPModule_clear(PyObject *module);
static inline PyJPModuleState* PyJPModule_getState(PyObject* module)
{
	return reinterpret_cast<PyJPModuleState*>(PyModule_GetState(module));
}

// GCOVR_EXCL_START
// This is used exclusively during startup

void PyJP_SetStringWithCause(PyObject *exception,
		const char *str)
{
	// See _PyErr_TrySetFromCause
	PyObject *exc1, *val1, *tb1;
	PyErr_Fetch(&exc1, &val1, &tb1);
	// A caller may have nothing pending (e.g. it was already claimed
	// elsewhere) - PyErr_NormalizeException() is a no-op on a null type,
	// so exc1/val1 stay null too; guard rather than assume one is set.
	if (exc1 != nullptr)
	{
		PyErr_NormalizeException(&exc1, &val1, &tb1);
		if (tb1 != nullptr)
		{
			PyException_SetTraceback(val1, tb1);
			Py_DECREF(tb1);
		}
		Py_DECREF(exc1);
	}
	PyErr_SetString(exception, str);
	PyObject *exc2, *val2, *tb2;
	PyErr_Fetch(&exc2, &val2, &tb2);
	PyErr_NormalizeException(&exc2, &val2, &tb2);
	PyException_SetCause(val2, val1);
	PyErr_Restore(exc2, val2, tb2);
}
// GCOVR_EXCL_STOP

PyObject* PyJP_GetAttrDescriptor(PyTypeObject *type, PyObject *attr_name)
{
	JP_PY_TRY("Py_GetAttrDescriptor");
	if (type->tp_mro == nullptr)
		return nullptr;  // GCOVR_EXCL_LINE

	// Grab the mro
	PyObject *mro = type->tp_mro;

	// mro should be a tuple
	Py_ssize_t n = PyTuple_Size(mro);

	// Search the tuple for the attribute
	for (Py_ssize_t i = 0; i < n; ++i)
	{
		auto *type2 = (PyTypeObject*) PyTuple_GetItem(mro, i);

		// Skip objects without a functioning dictionary
		if (type2->tp_dict == NULL)
			continue;

		PyObject *res = PyDict_GetItem(type2->tp_dict, attr_name);
		if (res)
		{
			Py_INCREF(res);
			return res;
		}
	}

	// Last check is id in the parent
	{
		PyObject *res = PyDict_GetItem(Py_TYPE(type)->tp_dict, attr_name);
		if (res)
		{
			Py_INCREF(res);
			return res;
		}
	}

	return nullptr;
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject* loadAttr(PyObject* module, const char* name)
{
	PyObject* obj = PyObject_GetAttrString(module, name);
	JP_PY_CHECK();
	return obj;
}

static PyObject* loadAttrFrom(PyObject* obj, const char* name)
{
	PyObject* out = PyObject_GetAttrString(obj, name);
	JP_PY_CHECK();
	return out;
}

// This must only deal with resources from loadResources
static void PyJPModule_clearResources(PyObject *module)
{
	PyJPModuleState *st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(module));
	if (st == nullptr)
		return;
	Py_CLEAR(st->JObject);
	Py_CLEAR(st->JInterface);
	Py_CLEAR(st->JArray);
	Py_CLEAR(st->JChar);
	Py_CLEAR(st->JException);
	Py_CLEAR(st->JDeprecationWarning);
	Py_CLEAR(st->JClassPre);
	Py_CLEAR(st->JClassPost);
	Py_CLEAR(st->JClassDoc);
	Py_CLEAR(st->JMethodDoc);
	Py_CLEAR(st->JMethodAnnotations);
	Py_CLEAR(st->JMethodCode);
	Py_CLEAR(st->JObjectKey);

	Py_CLEAR(st->python_gc);
	Py_CLEAR(st->gc_callbacks);
	Py_CLEAR(st->collect);

	Py_CLEAR(st->concreteDict);
	Py_CLEAR(st->protocolDict);
	Py_CLEAR(st->methodsDict);
	Py_CLEAR(st->cacheDict);
	Py_CLEAR(st->cacheInterfacesDict);
	Py_CLEAR(st->cacheMethodsDict);

	Py_CLEAR(st->abc_sequence);
	Py_CLEAR(st->abc_mapping);
	Py_CLEAR(st->abc_generator);
	Py_CLEAR(st->abc_iterator);
	Py_CLEAR(st->abc_iterable);
	Py_CLEAR(st->abc_coroutine);
	Py_CLEAR(st->abc_awaitable);
	Py_CLEAR(st->abc_set);
	Py_CLEAR(st->abc_mutable_set);
	Py_CLEAR(st->abc_collection);
	Py_CLEAR(st->abc_container);

	Py_CLEAR(st->numpy_generic_type);
	Py_CLEAR(st->numpy_bool_type);
	Py_CLEAR(st->numpy_int8_type);
	Py_CLEAR(st->numpy_int16_type);
	Py_CLEAR(st->numpy_int32_type);

	for (int i = 0; i < 16; ++i)
	{
		Py_CLEAR(st->protocol_pipeline[i]);
	}

}

// Run before JVM starts but after jpype has loaded
void PyJPModule_loadResources(PyObject* module, PyJPModuleState *st)
{
	try
	{
		PyJPModule_clearResources(module);

		st->numpy_typepos = 0;
		st->numpy_genericpos = 0;

		// Frontends
		st->JObject = loadAttr(module, "JObject");
		st->JInterface = loadAttr(module, "JInterface");
		st->JArray = loadAttr(module, "JArray");
		st->JChar = loadAttr(module, "JChar");
		st->JException = loadAttr(module, "JException");
		st->JDeprecationWarning = loadAttr(module, "JPypeDeprecationWarning");

		// Class (jpype._jclass)
		st->JClassPre = loadAttr(module, "_jclassPre");
		st->JClassPost = loadAttr(module, "_jclassPost");

		// Cache (jpype._core)
		st->cacheDict = loadAttr(module, "_cache");
		st->cacheInterfacesDict = loadAttr(module, "_cache_interfaces");
		st->cacheMethodsDict = loadAttr(module, "_cache_methods");
		st->methodsDict = loadAttr(module, "_methods");

		// Doc (jpype._jmethod)
		st->JClassDoc = loadAttr(module, "_jclassDoc");
		st->JMethodDoc = loadAttr(module, "getMethodDoc");
		st->JMethodAnnotations = loadAttr(module, "getMethodAnnotations");
		st->JMethodCode = loadAttr(module, "getMethodCode");

		// GC
		JPPyObject gc_mod = JPPyObject::call(PyImport_ImportModule("gc"));
		if (gc_mod.isValid())
		{
			st->python_gc = gc_mod.keep(); // Pin the module to the state
			st->gc_callbacks = loadAttrFrom(st->python_gc, "callbacks");
		}
		else
		{
			PyErr_SetString(PyExc_RuntimeError, "Failed to import Python 'gc' module");
			JP_RAISE_PYTHON();
		}
		st->collect = loadAttr(module, "_collect");

		// Guards	
		st->JObjectKey = PyCapsule_New(module, "constructor key", nullptr);
		JP_PY_CHECK();

		// Bridge (jpype._core)
		st->concreteDict = loadAttr(module, "_concrete");
		st->protocolDict = loadAttr(module, "_protocol");
		JPPyObject abc_module = JPPyObject::accept(PyImport_ImportModule("collections.abc"));
		if (abc_module.isValid())
		{
			st->abc_sequence = loadAttrFrom(abc_module.get(), "Sequence");
			st->abc_mapping = loadAttrFrom(abc_module.get(), "Mapping");
			st->abc_generator = loadAttrFrom(abc_module.get(), "Generator");
			st->abc_iterator = loadAttrFrom(abc_module.get(), "Iterator");
			st->abc_iterable = loadAttrFrom(abc_module.get(), "Iterable");
			st->abc_coroutine = loadAttrFrom(abc_module.get(), "Coroutine");
			st->abc_awaitable = loadAttrFrom(abc_module.get(), "Awaitable");
			st->abc_set = loadAttrFrom(abc_module.get(), "Set");
			st->abc_mutable_set = loadAttrFrom(abc_module.get(), "MutableSet");
			st->abc_collection = loadAttrFrom(abc_module.get(), "Collection");
			st->abc_container = loadAttrFrom(abc_module.get(), "Container");
		}
		else
		{
			PyErr_Clear();
		}

		// Numpy
		JPPyObject numpy = JPPyObject::accept(PyImport_ImportModule("numpy"));
		if (numpy.isValid())
		{
			st->numpy_generic_type = PyObject_GetAttrString(numpy.get(), "generic");
			PyErr_Clear();
			st->numpy_bool_type = PyObject_GetAttrString(numpy.get(), "bool_");
			PyErr_Clear();
			st->numpy_int8_type = PyObject_GetAttrString(numpy.get(), "int8");
			PyErr_Clear();
			st->numpy_int16_type = PyObject_GetAttrString(numpy.get(), "int16");
			PyErr_Clear();
			st->numpy_int32_type = PyObject_GetAttrString(numpy.get(), "int32");
			PyErr_Clear();

			if (st->numpy_int32_type != nullptr && st->numpy_generic_type != nullptr)
			{
				st->numpy_typepos =
						PyTuple_GET_SIZE(((PyTypeObject*) st->numpy_int32_type)->tp_mro);
				st->numpy_genericpos =
						PyTuple_GET_SIZE(((PyTypeObject*) st->numpy_generic_type)->tp_mro);
			}
		}
		else
		{
			PyErr_Clear();
		}
	}
	catch (JPBaseError&)
	{
		PyJP_SetStringWithCause(PyExc_RuntimeError, "JPype resource is missing");
		JP_RAISE_PYTHON();
	}
}

static int PyJPModule_clear(PyObject *module)
{
	PyJPModuleState *st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(module));
	if (st == nullptr)
		return 0;

	PyJPModule_clearResources(module);

	// Clear type references
	Py_CLEAR(st->PyJPClass_Type);
	Py_CLEAR(st->PyJPObject_Type);
	Py_CLEAR(st->PyJPException_Type);
	Py_CLEAR(st->PyJPComparable_Type);
	Py_CLEAR(st->PyJPArray_Type);
	Py_CLEAR(st->PyJPArrayPrimitive_Type);
	Py_CLEAR(st->PyJPArrayIter_Type);
	Py_CLEAR(st->PyJPBuffer_Type);
	Py_CLEAR(st->PyJPChar_Type);
	Py_CLEAR(st->PyJPField_Type);
	Py_CLEAR(st->PyJPMethod_Type);
	Py_CLEAR(st->PyJPMonitor_Type);
	Py_CLEAR(st->PyJPProxy_Type);
	Py_CLEAR(st->PyJPNumberLong_Type);
	Py_CLEAR(st->PyJPNumberFloat_Type);
	Py_CLEAR(st->PyJPNumberBool_Type);
	Py_CLEAR(st->PyJPClassHints_Type);
	Py_CLEAR(st->PyJPPackage_Type);

	// Clear dynamic state properties
	Py_CLEAR(st->class_magic);
	Py_CLEAR(st->class_magic_concrete);
	Py_CLEAR(st->Py_JP_CALL);
	Py_CLEAR(st->strings_dict);
	Py_CLEAR(st->package_dict);
	Py_CLEAR(st->boolSingleton[0]);
	Py_CLEAR(st->boolSingleton[1]);
	return 0;
}


// Run after JVM starts
static PyObject* PyJPModule_ready(PyObject* self, PyObject* args)
{
	JP_TRACE_IN("PyJPModule_ready");

	auto* st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(self));
	if (st == nullptr || st->context == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state or context is not available.");
		return nullptr;
	}

	JPContext* context = st->context;
	if (context == nullptr || !context->isRunning())
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype engine context is not active.");
		return nullptr;
	}

	if (st == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "Failed to extract extension module state.");
		return nullptr;
	}

	PyObject* module_dict = PyModule_GetDict(self);
	if (module_dict == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "Failed to extract extension module dictionary.");
		return nullptr;
	}

	// Late-bind C++ exception converter callback
	JPPyObject exc_func = JPPyObject::use(PyDict_GetItemString(module_dict, "_pyexc_convert"));
	if (exc_func.isValid())
	{
		if (context->m_PyExcConvert != nullptr)
			Py_DECREF(context->m_PyExcConvert);
		context->m_PyExcConvert = exc_func.keep();
	}

	for (int i = 0; i < 16; ++i)
		Py_CLEAR(st->protocol_pipeline[i]);

	if (st->protocolDict != nullptr)
	{
		static const char* names[] = {
			"callable", "buffer", "sequence", "mapping", "iterable",
			"iter", "generator", "coroutine", "awaitable", "abstract_set",
			"collection", "container", "index", "number", "combinable",
			"mutable_set"
		};

		for (int i = 0; i < 16; ++i)
		{
			PyObject* proto = PyDict_GetItemString(st->protocolDict, names[i]);
			Py_XINCREF(proto);
			st->protocol_pipeline[i] = proto;
		}
	}

	Py_RETURN_NONE;
	JP_TRACE_OUT;
}

PyTypeObject* PyJP_GetNumPyBaseType(PyJPModuleState* st, PyTypeObject* type)
{
	if (st == nullptr || type == nullptr)
		return nullptr;

	PyObject* mro = type->tp_mro;
	if (mro == nullptr || st->numpy_generic_type == nullptr)
		return nullptr;

	Py_ssize_t n = PyTuple_GET_SIZE(mro);

	// 1. Check the Gate using cached generic position
	// If n < 2, it's a raw object/type.
	// If the item at (n - st->numpy_genericpos) isn't generic, it's not NumPy.
	if (st->numpy_genericpos <= 0 || n < st->numpy_genericpos ||
			PyTuple_GET_ITEM(mro, n - st->numpy_genericpos) != st->numpy_generic_type)
		return nullptr;

	// 2. Resolve the concrete base using cached type position.
	// If the user subclassed it, n will be > st->numpy_typepos.
	if (st->numpy_typepos > 0 && n >= st->numpy_typepos)
		return (PyTypeObject*) PyTuple_GET_ITEM(mro, n - st->numpy_typepos);

	// 3. Fallback for types with shallower MROs, like bool_ or generic itself.
	return type;
}


#ifndef ANDROID
extern JNIEnv *Android_JNI_GetEnv();

JPContext* PyJPModule_getContext(PyObject* self)
{
	return reinterpret_cast<PyJPModuleState*>(PyModule_GetState(self))->context;
}

static PyObject* PyJPModule_startup(PyObject* self, PyObject* pyargs)
{
	JP_PY_TRY("PyJPModule_startup");

	auto* st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(self));
	if (st == nullptr || st->context == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state or context is not available.");
		return nullptr;
	}

	JPContext* context = st->context;

	PyObject* vmOpt;
	PyObject* vmPath;
	char ignoreUnrecognized = true;
	char convertStrings = false;
	char interrupt = false;
	PyObject* tmp;

	if (!PyArg_ParseTuple(pyargs, "OO!bbbO", &vmPath, &PyTuple_Type, &vmOpt,
			&ignoreUnrecognized, &convertStrings, &interrupt, &tmp))
		return nullptr;

	if (tmp != Py_None)
	{
		if (!(JPPyString::check(tmp)))
		{
			PyErr_SetString(PyExc_TypeError, "Java jar path must be a string");
			return nullptr;
		}
		delete st->jarTmpPath;
		st->jarTmpPath = new std::string(JPPyString::asStringUTF8(tmp));
	}

	if (!(JPPyString::check(vmPath)))
	{
		PyErr_SetString(PyExc_TypeError, "Java JVM path must be a string");
		return nullptr;
	}

	string cVmPath = JPPyString::asStringUTF8(vmPath);
	JP_TRACE("vmpath", cVmPath);

	StringVector args;
	JPPySequence seq = JPPySequence::use(vmOpt);

	for (int i = 0; i < seq.size(); i++)
	{
		JPPyObject obj(seq[i]);

		if (JPPyString::check(obj.get()))
		{
			// TODO support unicode
			string v = JPPyString::asStringUTF8(obj.get());
			JP_TRACE("arg", v);
			args.emplace_back(v);
		} else
		{
			PyErr_SetString(PyExc_TypeError, "VM Arguments must be strings");
			return nullptr;
		}
	}

	// This section was moved down to make it easier to cover error cases
	if (context->isRunning())
	{
		PyErr_SetString(PyExc_OSError, "JVM is already started");
		return nullptr;
	}

	// install the gc hook
	PyJPModule_installGC(self);
	PyJPModule_loadResources(self, st);
	context->startJVM(cVmPath, args, ignoreUnrecognized != 0, convertStrings != 0, interrupt != 0);

	// The resources the collector hooks into were loaded above, and the JVM
	// it measures and triggers is now running.  (The embedded launch path in
	// jp_bridge.cpp does the same after its own loadResources.)
	{
		JPJavaFrame frame = JPJavaFrame::outer(context);
		context->m_GC->init(frame);
	}

	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyObject* PyJPModule_shutdown(PyObject* self, PyObject* pyargs, PyObject* kwargs)
{
	JP_PY_TRY("PyJPModule_shutdown");
	auto* st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(self));
	if (st == nullptr || st->context == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state or context is not available.");
		return nullptr;
	}

	JPContext* context = st->context;
	char destroyJVM = true;
	char freeJVM = true;

	if (!PyArg_ParseTuple(pyargs, "bb", &destroyJVM, &freeJVM))
		return nullptr;

	context->shutdownJVM(destroyJVM, freeJVM);

#ifdef WIN32
	// Thus far this doesn't work on WINDOWS.  The issue is a bug in the JVM
	// is holding the file open and there is no apparent method to close it
	// so that this can succeed
	if (st->jarTmpPath != nullptr)
		remove(st->jarTmpPath->c_str());
#else
	if (st->jarTmpPath != nullptr)
		unlink(st->jarTmpPath->c_str());
#endif
	delete st->jarTmpPath;
	st->jarTmpPath = nullptr;

	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}
#endif

static PyObject* PyJPModule_isStarted(PyObject* module)
{
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	return PyBool_FromLong(context->isRunning());
}

#ifndef ANDROID

static PyObject* PyJPModule_attachThread(PyObject* module)
{
	JP_PY_TRY("PyJPModule_attachThread");
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	context->attachCurrentThread();
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyObject* PyJPModule_attachThreadAsDaemon(PyObject* module)
{
	JP_PY_TRY("PyJPModule_attachThreadAsDaemon");
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	context->attachCurrentThreadAsDaemon();
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyObject* PyJPModule_detachThread(PyObject* module)
{
	JP_PY_TRY("PyJPModule_detachThread");
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	if (context->isRunning())
		context->detachCurrentThread();
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}
#endif

static PyObject* PyJPModule_isThreadAttached(PyObject* module)
{
	JP_PY_TRY("PyJPModule_isThreadAttached");
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	if (!context->isRunning())
		return PyBool_FromLong(0); // GCOVR_EXCL_LINE
	return PyBool_FromLong(context->isThreadAttached());
	JP_PY_CATCH(nullptr);
}

// Cleanup hook for Py_buffer

static void releaseView(void* view)
{
	if (view != nullptr)
	{
		PyBuffer_Release((Py_buffer*) view);
		delete (Py_buffer*) view;
	}
}

static PyObject* PyJPModule_convertToDirectByteBuffer(PyObject* module, PyObject* args)
{
	JP_PY_TRY("PyJPModule_convertToDirectByteBuffer");

	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	JPJavaFrame frame = JPJavaFrame::outer(context);

	PyObject *src;
	int ro;
	if (!PyArg_ParseTuple(args, "Op", &src, &ro))
		return nullptr;

	if (PyObject_CheckBuffer(src))
	{
		JPViewWrapper vw;
		if (PyObject_GetBuffer(src, vw.view, ro ? 0 : PyBUF_WRITABLE) == -1)
			return nullptr;

		jvalue v;
		v.l = frame.NewDirectByteBuffer(vw.view->buf, vw.view->len);

		if (vw.view->readonly)
			v.l = frame.asReadOnlyBuffer(v.l);

		frame.registerRef(v.l, vw.view, &releaseView);
		vw.view = nullptr;

		JPClass *type = frame.findClassForObject(v.l);
		return type->convertToPythonObject(frame, v, false).keep();
	}

	PyErr_SetString(PyExc_TypeError, "convertToDirectByteBuffer requires buffer support");
	JP_PY_CATCH(nullptr);
}

static PyObject* PyJPModule_enableStacktraces(PyObject* module, PyObject* src)
{
	auto* st = PyJPModule_getState(module);
	if (st == nullptr)
		return nullptr;

	st->cpp_exceptions = PyObject_IsTrue(src);
	if (st->cpp_exceptions == -1)
		return nullptr;

	Py_RETURN_TRUE;
}

PyObject *PyJPModule_newArrayType(PyObject *module, PyObject *args)
{
	JP_PY_TRY("PyJPModule_newArrayType");

	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	JPJavaFrame frame = JPJavaFrame::outer(context);

	PyObject *type, *dims;
	if (!PyArg_ParseTuple(args, "OO", &type, &dims))
		return nullptr;

	if (!PyIndex_Check(dims))
	{
		PyErr_SetString(PyExc_TypeError, "dims must be an integer");
		return nullptr;
	}

	long d = PyLong_AsLong(dims);
	if (d == -1 && PyErr_Occurred())
		return nullptr;

	JPClass* cls = PyJPClass_getJPClass(type);
	if (cls == nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java class required");
		return nullptr;
	}

	JPClass* arraycls = cls->newArrayType(frame, d);
	return PyJPClass_create(frame, arraycls).keep();
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPModule_getClass(PyObject* module, PyObject *obj)
{
	JP_PY_TRY("PyJPModule_getClass");

	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	JPJavaFrame frame = JPJavaFrame::outer(context);

	JPClass* cls;
	if (JPPyString::check(obj))
	{
		// String From Python
		cls = frame.findClassByName(JPPyString::asStringUTF8(obj));
		if (cls == nullptr)
		{
			PyErr_SetString(PyExc_ValueError, "Unable to find Java class");
			return nullptr;
		}
	}
	else
	{
		// From an existing java.lang.Class object
		JPClass *valueCls = PyJPValue_getJPClass(obj);
		if (valueCls == nullptr || valueCls != context->_java_lang_Class)
		{
			PyErr_Format(PyExc_TypeError,
					"JClass requires str or java.lang.Class instance, not '%s'",
					Py_TYPE(obj)->tp_name);
			return nullptr;
		}
		cls = frame.findClass((jclass) PyJPValue_getJValue(frame, obj).l);
		if (cls == nullptr)
		{
			PyErr_SetString(PyExc_ValueError, "Unable to find class");
			return nullptr;
		}
	}

	return PyJPClass_create(frame, cls).keep();
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPModule_reflectMethod(PyObject* module, PyObject *obj)
{
	JP_PY_TRY("PyJPModule_reflectMethod");

	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	JPClass *cls = PyJPValue_getJPClass(obj);
	if (cls == nullptr || cls != context->_java_lang_reflect_Method)
	{
		PyErr_Format(PyExc_TypeError,
				"reflectMethod requires a java.lang.reflect.Method instance, not '%s'",
				Py_TYPE(obj)->tp_name);
		return nullptr;
	}

	JPJavaFrame frame = JPJavaFrame::outer(context);
	JPMethodDispatch* dispatch = context->getTypeManager()->methodFromReflect(
			frame, PyJPValue_getJValue(frame, obj).l);
	if (dispatch == nullptr)
		return nullptr;

	return PyJPMethod_create(frame, dispatch, nullptr).keep();
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPModule_hasClass(PyObject* self, PyObject *obj)
{
	JP_PY_TRY("PyJPModule_hasClass");
	auto* st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(self));
	if (st == nullptr || st->context == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state or context is not available.");
		return nullptr;
	}

	JPContext* context = st->context;
	if (!context->isRunning())
		Py_RETURN_FALSE; // GCOVR_EXCL_LINE

	if (context == nullptr)
		return nullptr;
	JPJavaFrame frame = JPJavaFrame::outer(context);

	JPClass* cls;
	if (JPPyString::check(obj))
	{
		// String From Python
		cls = frame.findClassByName(JPPyString::asStringUTF8(obj));
		if (cls == nullptr)
		{
			PyErr_SetString(PyExc_ValueError, "Unable to find Java class");
			return nullptr;
		}
	} else
	{
		PyErr_Format(PyExc_TypeError, "str is required, not '%s'", Py_TYPE(obj)->tp_name);
		return nullptr;
	}

	auto *host = (PyObject*) cls->getHost();
	return PyBool_FromLong(host != nullptr);
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPModule_arrayFromBuffer(PyObject *module, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPModule_arrayFromBuffer");

	PyObject *source = nullptr;
	PyObject *dtype = nullptr;
	if (!PyArg_ParseTuple(args, "OO", &source, &dtype))
		return nullptr;

	if (!PyObject_CheckBuffer(source))
	{
		PyErr_Format(PyExc_TypeError, "'%s' does not support buffers", Py_TYPE(source)->tp_name);
		return nullptr;
	}

	JPContext* context = PyJPModule_getContext(module);
	PyJPModuleState* st = context->modulestate;

	// NUMPy does a series of probes looking for the best supported format,
	// we will do the same.
	{
		JPPyBuffer buffer(source, PyBUF_FULL_RO);
		if (buffer.valid())
			return PyJPModule_convertBuffer(context, buffer, dtype, source);
	}
	{
		JPPyBuffer buffer(source, PyBUF_RECORDS_RO);
		if (buffer.valid())
			return PyJPModule_convertBuffer(context, buffer, dtype, source);
	}
	{
		JPPyBuffer buffer(source, PyBUF_ND | PyBUF_FORMAT);
		if (buffer.valid())
			return PyJPModule_convertBuffer(context, buffer, dtype, source);
	}

	PyErr_Format(PyExc_TypeError, "buffer protocol for '%s' not supported", Py_TYPE(source)->tp_name);
	return nullptr;
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPModule_collect(PyObject* module, PyObject *obj)
{
	// This is a gc.callbacks entry, invoked by Python's own cyclic GC
	// whenever it happens to run - which can be in the middle of unwinding
	// from an unrelated pending exception (GC isn't aware of, or triggered
	// by, our own exception-handling code; enough temporary objects
	// created/destroyed during unwind can cross its allocation threshold).
	// The RSS-based bookkeeping in onStart/onEnd (including the JNI call to
	// System.gc() onEnd may make) is a heuristic, not safety-critical - it's
	// not worth the risk of touching Java/global state while some unrelated
	// exception is already in flight on this thread, so just skip this
	// invocation entirely rather than try to save/restore around it.
	if (PyErr_Occurred())
		Py_RETURN_NONE;
	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	if (!context->isRunning())
		Py_RETURN_NONE;

	PyObject *a1 = PyTuple_GetItem(obj, 0);
	if (!PyUnicode_Check(a1))
	{
		PyErr_SetString(PyExc_TypeError, "Bad callback argument");
		return nullptr;
	}

	if (PyUnicode_ReadChar(a1, 2) == 'a')
		context->m_GC->onStart();
	else
		context->m_GC->onEnd();

	Py_RETURN_NONE;
}

// GCOVR_EXCL_START

static PyObject *PyJPModule_gcStats(PyObject* module, PyObject *obj)
{
	JPContext *context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;

	JPGCStats stats;
	context->m_GC->getStats(stats);

	// 1. Secure the dictionary allocation immediately
	JPPyObject out = JPPyObject::call(PyDict_New());

	// 2. Explicitly sequence the allocations on the stack.
	//	Each container is guaranteed to stay alive until the loop/function block ends,
	//	meaning the reference count remains perfectly stable while PyDict runs.
	JPPyObject value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.current_rss));
	PyDict_SetItemString(out.get(), "current", value.get());
	value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.java_rss));
	PyDict_SetItemString(out.get(), "java", value.get());
	value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.python_rss));
	PyDict_SetItemString(out.get(), "python", value.get());
	value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.max_rss));
	PyDict_SetItemString(out.get(), "max", value.get());
	value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.min_rss));
	PyDict_SetItemString(out.get(), "min", value.get());
	value = JPPyObject::call(PyLong_FromSsize_t((Py_ssize_t) stats.python_triggered));
	PyDict_SetItemString(out.get(), "triggered", value.get());

	return out.keep();
}

// GCOVR_EXCL_STOP

static PyObject* PyJPModule_isPackage(PyObject *module, PyObject *pkg)
{
	JP_PY_TRY("PyJPModule_isPackage");
	if (!PyUnicode_Check(pkg))
	{
		PyErr_Format(PyExc_TypeError, "isPackage required unicode");
		return nullptr;
	}

	JPContext* context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	JPJavaFrame frame = JPJavaFrame::outer(context);
	return PyBool_FromLong(frame.isPackage(JPPyString::asStringUTF8(pkg)));
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

/** Code to determine what interfaces are required based on the
 * dunder methods.
 */
static PyObject* module_probe(PyObject *module, PyObject *obj)
{
	JP_PY_TRY("probe");

	PyJPModuleState* st = PyJPModule_getState(module);
	if (st == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state is not available");
		return nullptr;
	}

	PyTypeObject *type = Py_TYPE(obj);
	PyObject* result = PyJP_probe(st, type);

	// Safety check: If a nullptr comes back, ensure the exception state is set
	if (result == nullptr)
	{
		if (!PyErr_Occurred())
		{
			PyErr_Format(PyExc_RuntimeError,
				"JPype Engine Error: Probe failed for type '%s' without setting an explicit exception.",
				type->tp_name);
		}
		return nullptr;
	}

	return result;
	JP_PY_CATCH(nullptr);
}

static PyObject* module_pyobject(PyObject *module, PyObject *args_in)
{
	JP_PY_TRY("PyJPModule_pyobject");

	auto* st = PyJPModule_getState(module);
	if (st == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "JPype module state is not available");
		return nullptr;
	}

	PyObject* target_type = nullptr;
	PyObject* object_to_cast = nullptr;

	// Parse the incoming arguments: Type first, Object second
	// Note: PyArg_ParseTuple sets its own exception (TypeError) on failure,
	// so returning nullptr here is perfectly safe.
	if (!PyArg_ParseTuple(args_in, "OO", &target_type, &object_to_cast))
		return nullptr;

	// Execute the core bridge casting routine
	PyObject* result = PyJP_pyobject(st, (PyTypeObject*) target_type, object_to_cast);

	// Defensive Guard: Ensure an exception is set if a nullptr bubbles up
	if (result == nullptr)
	{
		if (!PyErr_Occurred())
		{
			PyTypeObject* target_py_type = (PyTypeObject*) target_type;
			PyTypeObject* source_py_type = Py_TYPE(object_to_cast);
			PyErr_Format(PyExc_TypeError,
				"JPype Bridge Error: Failed to cast Python object of type '%s' to target Java proxy type '%s' without setting an explicit exception.",
				source_py_type->tp_name,
				target_py_type->tp_name);
		}
		return nullptr;
	}

	return result;
	JP_PY_CATCH(nullptr);
}

#if 1
// GCOVR_EXCL_START
// This code was used in testing the Java slot memory layout.  It serves no purpose outside of debugging that issue.
PyObject* examine(PyObject *module, PyObject *other)
{
	(void) module;
	JP_PY_TRY("examine");
	int ret = 0;
	PyTypeObject *type;
	if (PyType_Check(other))
		type = (PyTypeObject*) other;
	else
		type = Py_TYPE(other);

	printf("======\n");
	int offset = 0;
	if (!PyType_Check(other))
	{
		offset = PyJPValue_getJavaSlotOffset(other);
		printf("  Object:\n");
		printf("	size: %d\n", (int) Py_SIZE(other));
		printf("	dictoffset: %d\n", (int) ((long long) _PyObject_GetDictPtr(other)-(long long) other));
		printf("	javaoffset: %d\n", offset);
	}
	printf("  Type: %p\n", type);
	printf("	name: %s\n", type->tp_name);
	printf("	typename: %s\n", Py_TYPE(type)->tp_name);
	printf("	gc: %d\n", (type->tp_flags & Py_TPFLAGS_HAVE_GC) == Py_TPFLAGS_HAVE_GC);
	printf("	basicsize: %d\n", (int) type->tp_basicsize);
	printf("	itemsize: %d\n", (int) type->tp_itemsize);
	printf("	dictoffset: %d\n", (int) type->tp_dictoffset);
	printf("	weaklistoffset: %d\n", (int) type->tp_weaklistoffset);
	printf("	hasJavaSlot: %d\n", PyJPValue_hasJavaSlot(type));
	printf("	getattro: %p\n", type->tp_getattro);
	printf("	setattro: %p\n", type->tp_setattro);
	printf("	getattr: %p\n", type->tp_getattr);
	printf("	setattr: %p\n", type->tp_setattr);
	printf("	alloc: %p\n", type->tp_alloc);
	printf("	free: %p\n", type->tp_free);
	printf("	finalize: %p\n", type->tp_finalize);
	long v = _PyObject_VAR_SIZE(type, 1)+(PyJPValue_hasJavaSlot(type)?sizeof (jvalue):0);
	printf("	size?: %ld\n",v);
	printf("======\n");

	return PyBool_FromLong(ret);
	JP_PY_CATCH(nullptr);
}
// GCOVR_EXCL_STOP
#endif

// GCOVR_EXCL_START

// This one is used only in debugging and does not need to be subinterpreter safe
int _PyJPModule_trace;
static PyObject* PyJPModule_trace(PyObject *module, PyObject *args)
{
	long value = PyLong_AsLong(args);
	if (value == -1 && PyErr_Occurred())
		return nullptr;

	long old = _PyJPModule_trace;
	_PyJPModule_trace = (int) value;
	return PyLong_FromLong(old);
}
// GCOVR_EXCL_STOP

#ifdef JP_INSTRUMENTATION
extern uint32_t _PyJPModule_fault_code;
static PyObject* PyJPModule_fault(PyObject *module, PyObject *args)
{
	// Arming (or disarming) a fault must force the next findJavaConversion
	// resolution to actually run findJavaConversionImpl again -- otherwise a
	// cache hit can silently skip right over the instrumented matches() call
	// the test is targeting, leaving the fault armed-but-never-triggered to
	// go off unexpectedly in some later, unrelated call. Reuse the same
	// generation-counter invalidation JPClassHints mutation uses.
	++JPClassHints::s_Generation;
	if (args == Py_None)
	{
		_PyJPModule_fault_code = 0;
		Py_RETURN_NONE;
	}

	string code = JPPyString::asStringUTF8(args);
	uint32_t u = 0;
	for (size_t i = 0; i < code.size(); ++i)
		u = u * 0x1a481023 + code[i];

	_PyJPModule_fault_code = u;
	return PyLong_FromUnsignedLong((unsigned long) _PyJPModule_fault_code);
}
#endif

#ifdef ANDROID
static PyObject *PyJPModule_bootstrap(PyObject *module)
{
	JP_PY_TRY("PyJPModule_bootstrap");
	// After all the internals are created we can connect the API with the internal module
	PyJPModuleState *st = PyJPModule_getState(module);
	JNIEnv * env = Android_JNI_GetEnv();
	st->context->attachJVM(env);
	PyJPModule_installGC(module);
	PyJPModule_loadResources(module, st);
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}
#endif

static PyObject *PyJPModule_context(PyObject* module, PyObject *obj)
{
	JPContext *context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	JPJavaFrame frame = JPJavaFrame::outer(context);
	jvalue v;
	v.l = context->getJavaContext();
	return context->_java_lang_Object->convertToPythonObject(frame, v, false).keep();
}

static PyObject *PyJPModule_interpreter(PyObject* module, PyObject *obj)
{
	JPContext *context = PyJPModule_getContext(module);
	if (context == nullptr)
		return nullptr;
	JPJavaFrame frame = JPJavaFrame::outer(context);
	jvalue v;
	v.l = context->m_Interpreter;
	return context->_java_lang_Object->convertToPythonObject(frame, v, false).keep();
}


static int PyJPModule_traverse(PyObject *module, visitproc visit, void *arg)
{
	PyJPModuleState *st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(module));
	if (st == nullptr)
		return 0;

	// Traverse all the type object references
	Py_VISIT(st->PyJPClass_Type);
	Py_VISIT(st->PyJPObject_Type);
	Py_VISIT(st->PyJPException_Type);
	Py_VISIT(st->PyJPComparable_Type);
	Py_VISIT(st->PyJPArray_Type);
	Py_VISIT(st->PyJPArrayPrimitive_Type);
	Py_VISIT(st->PyJPArrayIter_Type);
	Py_VISIT(st->PyJPBuffer_Type);
	Py_VISIT(st->PyJPChar_Type);
	Py_VISIT(st->PyJPField_Type);
	Py_VISIT(st->PyJPMethod_Type);
	Py_VISIT(st->PyJPMonitor_Type);
	Py_VISIT(st->PyJPProxy_Type);
	Py_VISIT(st->PyJPNumberLong_Type);
	Py_VISIT(st->PyJPNumberFloat_Type);
	Py_VISIT(st->PyJPNumberBool_Type);
	Py_VISIT(st->PyJPClassHints_Type);
	Py_VISIT(st->PyJPPackage_Type);

	// Traverse runtime helpers and internal hooks
	Py_VISIT(st->class_magic);
	Py_VISIT(st->class_magic_concrete);
	Py_VISIT(st->Py_JP_CALL);
	Py_VISIT(st->strings_dict);

	Py_VISIT(st->JObject);
	Py_VISIT(st->JInterface);
	Py_VISIT(st->JArray);
	Py_VISIT(st->JChar);
	Py_VISIT(st->JException);
	Py_VISIT(st->JDeprecationWarning);
	Py_VISIT(st->JClassPre);
	Py_VISIT(st->JClassPost);
	Py_VISIT(st->JClassDoc);
	Py_VISIT(st->JMethodDoc);
	Py_VISIT(st->JMethodAnnotations);
	Py_VISIT(st->JMethodCode);
	Py_VISIT(st->JObjectKey);

	Py_VISIT(st->python_gc);
	Py_VISIT(st->gc_callbacks);
	Py_VISIT(st->collect);
	Py_VISIT(st->boolSingleton[0]);
	Py_VISIT(st->boolSingleton[1]);

	// Traverse internal dictionaries
	Py_VISIT(st->concreteDict);
	Py_VISIT(st->protocolDict);
	Py_VISIT(st->methodsDict);
	Py_VISIT(st->cacheDict);
	Py_VISIT(st->cacheInterfacesDict);
	Py_VISIT(st->cacheMethodsDict);
	Py_VISIT(st->package_dict);

	// Traverse collections and collections.abc wrappers
	Py_VISIT(st->abc_sequence);
	Py_VISIT(st->abc_mapping);
	Py_VISIT(st->abc_generator);
	Py_VISIT(st->abc_iterator);
	Py_VISIT(st->abc_iterable);
	Py_VISIT(st->abc_coroutine);
	Py_VISIT(st->abc_awaitable);
	Py_VISIT(st->abc_set);
	Py_VISIT(st->abc_mutable_set);
	Py_VISIT(st->abc_collection);
	Py_VISIT(st->abc_container);

	// Traverse NumPy integration handles
	Py_VISIT(st->numpy_generic_type);
	Py_VISIT(st->numpy_bool_type);
	Py_VISIT(st->numpy_int8_type);
	Py_VISIT(st->numpy_int16_type);
	Py_VISIT(st->numpy_int32_type);

	// Traverse the protocol pipeline array
	for (int i = 0; i < 16; ++i)
	{
		Py_VISIT(st->protocol_pipeline[i]);
	}

	return 0;
}

static void PyJPModule_free(void *module)
{
	PyObject *mod_obj = reinterpret_cast<PyObject*>(module);
	PyJPModuleState *st = reinterpret_cast<PyJPModuleState*>(PyModule_GetState(mod_obj));
	if (st != nullptr)
	{
		// Clean up the execution loop layers
		PyJPModule_clear(mod_obj);

		// We can destroy the context here
		if (st->context != nullptr)
		{
			delete st->context;
			st->context = nullptr;
		}

		delete st->jarTmpPath;
		st->jarTmpPath = nullptr;
	}
}

static PyMethodDef moduleMethods[] = {
	// Startup and initialization
	{"isStarted", (PyCFunction) PyJPModule_isStarted, METH_NOARGS, ""},
#ifdef ANDROID
	{"bootstrap", (PyCFunction) PyJPModule_bootstrap, METH_NOARGS, ""},
#else
	{"startup", (PyCFunction) PyJPModule_startup, METH_VARARGS, ""},
	{"ready", (PyCFunction) PyJPModule_ready, METH_NOARGS, "Signal bootstrap completion" },
	{"shutdown", (PyCFunction) PyJPModule_shutdown, METH_VARARGS, ""},
#endif
	{"_getClass", (PyCFunction) PyJPModule_getClass, METH_O, ""},
	{"_hasClass", (PyCFunction) PyJPModule_hasClass, METH_O, ""},
	{"_reflectMethod", (PyCFunction) PyJPModule_reflectMethod, METH_O, ""},
	{"_newArrayType", (PyCFunction) PyJPModule_newArrayType, METH_VARARGS, ""},
	{"_collect", (PyCFunction) PyJPModule_collect, METH_VARARGS, ""},
	{"gcStats", (PyCFunction) PyJPModule_gcStats, METH_NOARGS, ""},
	{"context", (PyCFunction) PyJPModule_context, METH_NOARGS, ""},
	{"interpreter", (PyCFunction) PyJPModule_interpreter, METH_NOARGS, ""},

	// Threading
	{"isThreadAttachedToJVM", (PyCFunction) PyJPModule_isThreadAttached, METH_NOARGS, ""},
#ifndef ANDROID
	{"attachThreadToJVM", (PyCFunction) PyJPModule_attachThread, METH_NOARGS, ""},
	{"detachThreadFromJVM", (PyCFunction) PyJPModule_detachThread, METH_NOARGS, ""},
	{"attachThreadAsDaemon", (PyCFunction) PyJPModule_attachThreadAsDaemon, METH_NOARGS, ""},
#endif

	{"convertToDirectBuffer", (PyCFunction) PyJPModule_convertToDirectByteBuffer, METH_VARARGS, ""},
	{"arrayFromBuffer", (PyCFunction) PyJPModule_arrayFromBuffer, METH_VARARGS, ""},
	{"enableStacktraces", (PyCFunction) PyJPModule_enableStacktraces, METH_O, ""},
	{"isPackage", (PyCFunction) PyJPModule_isPackage, METH_O, ""},
	{"trace", (PyCFunction) PyJPModule_trace, METH_O, ""},
#ifdef JP_INSTRUMENTATION
	{"fault", (PyCFunction) PyJPModule_fault, METH_O, ""},
#endif
	{"examine", (PyCFunction) examine, METH_O, ""},
	{"probe", (PyCFunction) module_probe, METH_O, ""},
	{"pyobject", (PyCFunction) module_pyobject, METH_VARARGS, ""},

	// sentinel
	{nullptr}
};

static int PyJPModule_exec(PyObject* module);

static PyModuleDef_Slot jpype_slots[] = {
	{Py_mod_exec, (void*) PyJPModule_exec},
#if PY_VERSION_HEX>=0x030c0000
	// Declares eligibility for a genuinely isolated (own-GIL) subinterpreter
	// config. Requires multi-phase init (this slot array) to even be
	// offered.
	{Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED},
#endif
	// No {Py_mod_gil, Py_MOD_GIL_NOT_USED}: JPype is not safe without the
	// GIL yet, so on a free-threaded Python the import re-enables the GIL
	// (with a RuntimeWarning).  Add the slot once free-threading works
	// (#1515), and drop test_gil.py then.
	{0, nullptr}
};

static struct PyModuleDef moduledef = {
	PyModuleDef_HEAD_INIT,
	"_jpype",
	"jpype module",
	sizeof(PyJPModuleState),
	moduleMethods,
	jpype_slots,
	PyJPModule_traverse,
	PyJPModule_clear,
	PyJPModule_free
};

PyMODINIT_FUNC PyInit__jpype()
{
	return PyModuleDef_Init(&moduledef);
}

static int PyJPModule_exec(PyObject* module)
{
	JP_PY_TRY("PyJPModule_exec");

	auto* st = PyJPModule_getState(module);
	if (st == nullptr)
	{
		PyErr_SetString(PyExc_RuntimeError, "Failed to allocate JPype module state");
		return -1;
	}

	// Initialize module state
	memset(st, 0, sizeof(PyJPModuleState));
	st->module_dict = PyModule_GetDict(module);
	st->interp_state = PyThreadState_Get()->interp;
#if PY_VERSION_HEX>=0x030c0000
	// Mark if this is the main interpreter for Python 3.12+
	st->is_main_interpreter = (st->interp_state == PyInterpreterState_Main());
#else
	st->is_main_interpreter = true;  // Python < 3.12 only has main interpreter
#endif
	st->count = 1;
	st->held = 1;

	// TODO: we should probably pass the version directly from a scikit-build (cmake) defined macro.
	PyModule_AddStringConstant(module, "__version__", "1.8.2.dev0");

	// Our module will be used for PyFrame object and it is a requirement that
	// we have a builtins in our dictionary.
	PyObject *builtins = PyEval_GetBuiltins();
	Py_INCREF(builtins);
	PyModule_AddObject(module, "__builtins__", builtins);

	st->strings_dict = PyDict_New();
	JP_PY_CHECK();
	// Add to module so it's visible/reachable and cleared on shutdown
	PyModule_AddObject(module, "_strings", st->strings_dict);
	Py_INCREF(st->strings_dict);

	st->Py_JP_CALL = PyUnicode_InternFromString("__call__");
	JP_PY_CHECK();

	st->class_magic = PyDict_New();
	JP_PY_CHECK();
	st->class_magic_concrete = PyDict_New();
	JP_PY_CHECK();

	// Initialize each of the python extension types
	PyJPClass_initType(module, st);
	PyJPObject_initType(module, st);
	PyJPArray_initType(module, st);
	PyJPBuffer_initType(module, st);
	PyJPField_initType(module, st);
	PyJPMethod_initType(module, st);
	PyJPNumber_initType(module, st);
	PyJPMonitor_initType(module, st);
	PyJPProxy_initType(module, st);
	PyJPClassHints_initType(module, st);
	PyJPPackage_initType(module, st);
	PyJPChar_initType(module, st);

	st->context = new JPContext(st);
	return 0;
	JP_PY_CATCH(-1); // GCOVR_EXCL_LINE
}

#ifdef __cplusplus
}
#endif

void PyJPModule_rethrow(const JPStackInfo& info)
{
	JP_TRACE_IN("PyJPModule_rethrow");
	JP_TRACE(info.getFile(), info.getLine());
	try
	{
		throw;
	} catch (JPBaseError& ex)
	{
		ex.from(info); // this likely wont be necessary, but for now we will add the entry point.
		ex.toPython();
		return;
	} catch (std::exception &ex)
	{
		PyErr_Format(PyExc_RuntimeError, "Unhandled C++ exception occurred: %s", ex.what());
		return;
	} catch (...)
	{
		PyErr_Format(PyExc_RuntimeError, "Unhandled C++ exception occurred");
		return;
	}
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

static PyObject *PyJPModule_convertBuffer(JPContext* context, JPPyBuffer& buffer, PyObject *dtype, PyObject *source)
{
	JPJavaFrame frame = JPJavaFrame::outer(context);
	Py_buffer& view = buffer.getView();

	// Okay two possibilities here.  We have a valid dtype specified,
	// or we need to figure it out from the buffer.
	JPClass *cls = nullptr;

	if (view.suboffsets != nullptr && view.suboffsets[view.ndim - 1] > 0)
	{
		PyErr_Format(PyExc_TypeError, "last dimension is not contiguous");
		return nullptr;
	}

	// First lets find out what we are unpacking
	Py_ssize_t itemsize = view.itemsize;
	const char *format = view.format;
	if (format == nullptr)
		format = "B";
	// Standard size for 'l' is 4 in docs, but numpy uses format 'l' for long long
	if (itemsize == 8 && format[0] == 'l')
		format = "q";
	if (itemsize == 8 && format[0] == 'L')
		format = "Q";

	if (dtype != nullptr && dtype != Py_None )
	{
		cls = PyJPClass_getJPClass(dtype);
		if (cls == nullptr  || !cls->isPrimitive())
		{
			// Not a primitive type - use fallback path for element-by-element conversion
			return PyJPModule_convertBufferFallback(source, dtype);
		}
	} else
	{
		switch (format[0])
		{
			case '?': cls = context->_boolean;
			case 'c': break;
			case 'b': cls = context->_byte;
			case 'B': break;
			case 'h': cls = context->_short;
				break;
			case 'H': break;
			case 'i':
			case 'l': cls = context->_int;
				break;
			case 'I':
			case 'L': break;
			case 'q': cls = context->_long;
				break;
			case 'Q': break;
			case 'f': cls = context->_float;
				break;
			case 'd': cls = context->_double;
				break;
			case 'n':
			case 'N':
			case 'P':
			default:
				break;
		}
		if (cls == nullptr)
		{
			// Unrecognized buffer format - use fallback path
			PyErr_Format(PyExc_TypeError, "'%s' type code not supported without dtype specified", format);
			return nullptr;
		}
	}

	// Now we have a valid format code, so next lets get a converter for
	// the type.
	auto *pcls = dynamic_cast<JPPrimitiveType *>( cls);

	// A scalar buffer has no axis to index; the conversion below takes the
	// last dimension as the row length.
	if (view.ndim < 1)
	{
		PyErr_SetString(PyExc_TypeError, "0-dimensional buffers cannot be converted to a Java array");
		return nullptr;
	}

	// Flat (1D) source: route through the same bulk fast path
	// `setArrayRange`'s buffer branch (`tryFastBufferPush`,
	// `Support.fillFlatFromBuffer`) already gives the method-argument
	// push and the naive `JArray(JType)(numpyArray)` sequence
	// constructor (which also lands in `setArrayRange` -- numpy arrays
	// satisfy `PySequence_Check` too) -- one bulk JNI handoff instead of
	// the N-D `newMultiArray`/`convertMultiArrayObject` path's per-element
	// `pack(converter(src))` loop, which has no such shortcut and was
	// never meant to carry the common flat case. Measured: this closed a
	// ~5-6x regression where `JArray.of()` was slower than the "naive"
	// non-buffer constructor for the exact same input (see
	// project/benchmark/jpype/array_of.py).
	if (view.ndim == 1)
	{
		Py_ssize_t length = view.shape != nullptr ? view.shape[0] : view.len / view.itemsize;
		jarray arr = pcls->newArrayOf(frame, (jsize) length);
		pcls->setArrayRange(frame, arr, 0, (jsize) length, 1, source);
		JPClass *outType = frame.findClassForObject(arr);
		jvalue v;
		v.l = arr;
		return outType->convertToPythonObject(frame, v, false).keep();
	}

	// Convert the shape
	Py_ssize_t subs = 1;
	Py_ssize_t base = 1;
	jintArray jdims;
	if (view.shape != nullptr)
	{
		jdims = buildDimsArray(frame, view);
		for (int i = 0; i < view.ndim - 1; ++i)
		{
			subs *= view.shape[i];
		}
		base = view.shape[view.ndim - 1];
	} else
	{
		// Defensive only: every flag combo PyJPModule_arrayFromBuffer
		// probes with (PyBUF_FULL_RO, PyBUF_RECORDS_RO, PyBUF_ND |
		// PyBUF_FORMAT) implies PyBUF_ND, which guarantees a non-null
		// view.shape -- so this branch is not known to be reachable from
		// any real caller of this function.
		if (view.ndim > 1)
		{
			PyErr_Format(PyExc_TypeError, "buffer dims inconsistent");
			return nullptr;
		}
		jdims = (jintArray) context->_int->newArrayOf(frame, view.ndim);
		base = view.len / view.itemsize;
	}

	// An empty buffer has nothing to copy, and both conversion paths below
	// assume at least one row.  Array.newInstance builds the right shape,
	// for example int[0][3] or int[2][0][3].
	if (view.shape != nullptr)
	{
		for (int i = 0; i < view.ndim; ++i)
		{
			if (view.shape[i] == 0)
			{
				jobject empty = frame.newArrayInstance(pcls->getJavaClass(frame), jdims);
				JPClass *emptyType = frame.findClassForObject(empty);
				jvalue ev;
				ev.l = empty;
				return emptyType->convertToPythonObject(frame, ev, false).keep();
			}
		}
	}

	// Same bulk DirectByteBuffer handoff as the flat (1D) case above and
	// as JPConversionMultiArrayBuffer's own N-D method-argument push --
	// see tryFastMultiArrayBuffer (jp_convert.cpp). Falls back to the
	// older per-element newMultiArray/convertMultiArrayObject path
	// (unchanged below) for a non-contiguous source or genuine dtype
	// coercion.
	jarray fast = nullptr;
	if (tryFastMultiArrayBuffer(frame, pcls, buffer, jdims, fast))
	{
		JPClass *outType = frame.findClassForObject(fast);
		jvalue v;
		v.l = fast;
		return outType->convertToPythonObject(frame, v, false).keep();
	}

	return pcls->newMultiArray(frame, buffer, subs, base, (jobject) jdims);
}

static PyObject *PyJPModule_convertBufferFallback(PyObject *source, PyObject *dtype)
{
	JP_PY_TRY("PyJPModule_convertBufferFallback");

	// For non-primitive types or unrecognized buffer formats,
	// use Python-level conversion by calling the JArray constructor.
	// This is slower but handles all cases that the regular Python
	// conversion path supports (like strings, objects, etc.)

	// Get the shape to determine dimensions.  Plain buffers such as
	// bytearray have no shape attribute; treat those as 1D.  Any other
	// error from the attribute lookup propagates.
	PyObject *shape = PyObject_GetAttrString(source, "shape");
	if (shape == nullptr)
	{
		if (!PyErr_ExceptionMatches(PyExc_AttributeError))
			return nullptr;
		PyErr_Clear();
	}
	JPPyObject shape_obj = JPPyObject::accept(shape);
	Py_ssize_t ndim = 1;
	if (shape_obj.isValid() && PyTuple_Check(shape_obj.get()))
		ndim = PyTuple_Size(shape_obj.get());

	// Import jpype module to get JArray
	JPPyObject jpype_module = JPPyObject::call(PyImport_ImportModule("jpype"));
	if (jpype_module.isNull())
		return nullptr;

	JPPyObject JArray = JPPyObject::call(PyObject_GetAttrString(jpype_module.get(), "JArray"));
	if (JArray.isNull())
		return nullptr;

	// Create the array type: JArray(dtype, ndim)
	JPPyObject args = JPPyObject::call(Py_BuildValue("(Oi)", dtype, (int)ndim));
	if (args.isNull())
		return nullptr;

	JPPyObject array_type = JPPyObject::call(PyObject_CallObject(JArray.get(), args.get()));
	if (array_type.isNull())
		return nullptr;

	// Now construct the array with the source data
	JPPyObject constructor_args = JPPyObject::call(Py_BuildValue("(O)", source));
	if (constructor_args.isNull())
		return nullptr;

	return PyObject_CallObject(array_type.get(), constructor_args.get());
	JP_PY_CATCH(nullptr);
}

// PyJPModuleFault_check/PyJPModuleFault_throw are defined in pyjp_misc.cpp,
// alongside the _PyJPModule_fault_code state they operate on.

void PyJPModule_installGC(PyObject* module)
{
	// Get the Python garbage collector
	JPPyObject gc = JPPyObject::call(PyImport_ImportModule("gc"));

	// Find the callbacks
	JPPyObject callbacks = JPPyObject::call(PyObject_GetAttrString(gc.get(), "callbacks"));

	// Hook up our callback
	JPPyObject collect = JPPyObject::call(PyObject_GetAttrString(module, "_collect"));
	int installed = PySequence_Contains(callbacks.get(), collect.get());
	if (installed < 0)
		JP_PY_CHECK();
	if (installed == 0)
	{
		PyList_Append(callbacks.get(), collect.get());
		JP_PY_CHECK();
	}
}
