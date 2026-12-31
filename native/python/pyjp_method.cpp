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
#include "jp_methoddispatch.h"
#include "jp_method.h"

#ifdef __cplusplus
extern "C"
{
#endif

struct PyJPMethod
{
	PyFunctionObject func;
	JPMethodDispatch* m_Method;
	PyObject* m_Instance;
	PyObject* m_Doc;
	PyObject* m_Annotations;
	PyObject* m_CodeRep;
} ;

// _JMethod derives from Python's function type, so each instance also has
// the function's fields.  JPype doesn't fill most of them, but Python code
// can (m.x = 1 fills func_dict, m.__type_params__ = ... fills
// func_typeparams, FunctionType.__module__.__set__(m, ...) fills
// func_module), so
// they are visited and released here as function's own dealloc would.
// That dealloc can't be used, as it expects func_code and func_globals.
#if PY_VERSION_HEX >= 0x030E0000
#define PYJP_FUNC_EXTRA_3_14(X) X(func_annotate)
#else
#define PYJP_FUNC_EXTRA_3_14(X)
#endif
#if PY_VERSION_HEX >= 0x030C0000
#define PYJP_FUNC_EXTRA_3_12(X) X(func_typeparams)
#else
#define PYJP_FUNC_EXTRA_3_12(X)
#endif
#if PY_VERSION_HEX >= 0x030A0000
#define PYJP_FUNC_EXTRA_3_10(X) X(func_builtins)
#else
#define PYJP_FUNC_EXTRA_3_10(X)
#endif
#define PYJP_FUNC_FIELDS(X) \
	X(func_code) X(func_globals) X(func_defaults) X(func_kwdefaults) \
	X(func_closure) X(func_doc) X(func_name) X(func_dict) X(func_module) \
	X(func_annotations) X(func_qualname) \
	PYJP_FUNC_EXTRA_3_10(X) PYJP_FUNC_EXTRA_3_12(X) PYJP_FUNC_EXTRA_3_14(X)

static int PyJPMethod_traverse(PyJPMethod *self, visitproc visit, void *arg)
{
#if PY_VERSION_HEX >= 0x03090000
	Py_VISIT(Py_TYPE(self));
#endif
#define PYJP_VISIT_FUNC(f) Py_VISIT(self->func.f);
	PYJP_FUNC_FIELDS(PYJP_VISIT_FUNC)
#undef PYJP_VISIT_FUNC
	Py_VISIT(self->m_Instance);
	// tp_traverse must hand the visitor's own result back, not a fixed -1.
	int r = PyJPSlot_visit((PyObject*) self, &self->m_Doc, visit, arg);
	if (r != 0)
		return r;
	r = PyJPSlot_visit((PyObject*) self, &self->m_Annotations, visit, arg);
	if (r != 0)
		return r;
	return PyJPSlot_visit((PyObject*) self, &self->m_CodeRep, visit, arg);
}

static int PyJPMethod_clear(PyJPMethod *self)
{
#define PYJP_CLEAR_FUNC(f) Py_CLEAR(self->func.f);
	PYJP_FUNC_FIELDS(PYJP_CLEAR_FUNC)
#undef PYJP_CLEAR_FUNC
	Py_CLEAR(self->m_Instance);
	PyObject *doc = PyJPSlot_take((PyObject*) self, &self->m_Doc);
	Py_XDECREF(doc);
	PyObject *annotations = PyJPSlot_take((PyObject*) self, &self->m_Annotations);
	Py_XDECREF(annotations);
	PyObject *code = PyJPSlot_take((PyObject*) self, &self->m_CodeRep);
	Py_XDECREF(code);
	return 0;
}

static void PyJPMethod_dealloc(PyJPMethod *self)
{
	JP_PY_TRY("PyJPMethod_dealloc");
	PyTypeObject *type = Py_TYPE(self);
	PyObject_GC_UnTrack(self);
	Py_TRASHCAN_BEGIN(self, PyJPMethod_dealloc)
	// The type supports weak references (inherited from function), so
	// they must be cleared before the memory is freed.
	PyObject_ClearWeakRefs((PyObject*) self);
	PyJPMethod_clear(self);
	type->tp_free(self);
	// Instances of a heap type hold a reference to it.
	Py_DECREF(type);
	Py_TRASHCAN_END
	JP_PY_CATCH_NONE(); // GCOVR_EXCL_LINE
}


static PyObject *PyJPMethod_get(PyJPMethod *self, PyObject *obj, PyObject *type)
{
	JP_PY_TRY("PyJPMethod_get");
	PyJPModule_getContext();
	if (obj == nullptr)
	{
		Py_INCREF((PyObject*) self);
		JP_TRACE_PY("method get (inc)", (PyObject*) self);
		return (PyObject*) self;
	}
	PyJPMethod *out = (PyJPMethod*) PyJPMethod_create(self->m_Method, obj).keep();
	// "out" is not shared yet, so it can be filled without a lock; the references come from peek.
	out->m_Doc = PyJPSlot_peek((PyObject*) self, &self->m_Doc);
	out->m_Annotations = PyJPSlot_peek((PyObject*) self, &self->m_Annotations);
	return (PyObject*) out;
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_call(PyJPMethod *self, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPMethod_call");
	JPJavaFrame frame = JPJavaFrame::outer();
	JP_TRACE(self->m_Method->getName());
	// Clear any pending interrupts if we are on the main thread
	if (hasInterrupt())
		frame.clearInterrupt(false);
	PyObject *out = nullptr;
	if (self->m_Instance == nullptr)
	{
		JPPyObjectVector vargs(args);
		out = self->m_Method->invoke(frame, vargs, false).keep();
	} else
	{
		JPPyObjectVector vargs(self->m_Instance, args);
		out = self->m_Method->invoke(frame, vargs, true).keep();
	}
	return out;
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_matches(PyJPMethod *self, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPMethod_matches");
	JPJavaFrame frame = JPJavaFrame::outer();
	JP_TRACE(self->m_Method->getName());
	if (self->m_Instance == nullptr)
	{
		JPPyObjectVector vargs(args);
		return PyBool_FromLong(self->m_Method->matches(frame, vargs, false));
	} else
	{
		JPPyObjectVector vargs(self->m_Instance, args);
		return PyBool_FromLong(self->m_Method->matches(frame, vargs, true));
	}
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_str(PyJPMethod *self)
{
	JP_PY_TRY("PyJPMethod_str");
	JPJavaFrame frame = JPJavaFrame::outer();
	// %U takes objects decoded like __name__, so a name with an unpaired
	// surrogate reads the same in every spelling.  The class part is spelled
	// like __name__ of the class, with the surrogate escaped.
	JPPyObject cname = JPPyString::fromClassNameUTF8(self->m_Method->getClass()->getCanonicalName());
	JPPyObject mname = JPPyString::fromNameUTF8(self->m_Method->getName());
	return PyUnicode_FromFormat("%U.%U", cname.get(), mname.get());
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_repr(PyJPMethod *self)
{
	JP_PY_TRY("PyJPMethod_repr");
	PyJPModule_getContext();
	JPPyObject mname = JPPyString::fromNameUTF8(self->m_Method->getName());
	JPPyObject cname = JPPyString::fromClassNameUTF8(self->m_Method->getClass()->getCanonicalName());
	return PyUnicode_FromFormat("<java %smethod '%U' of '%U'>",
			(self->m_Instance != nullptr) ? "bound " : "",
			mname.get(), cname.get());
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_getSelf(PyJPMethod *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getSelf");
	PyJPModule_getContext();
	if (self->m_Instance == nullptr)
		Py_RETURN_NONE;
	Py_INCREF(self->m_Instance);
	return self->m_Instance;
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_getNone(PyJPMethod *self, void *ctxt)
{
	Py_RETURN_NONE;
}

static PyObject *PyJPMethod_getName(PyJPMethod *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getName");
	PyJPModule_getContext();
	return JPPyString::fromNameUTF8(self->m_Method->getName()).keep();
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_getQualName(PyJPMethod *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getQualName");
	PyJPModule_getContext();
	JPPyObject cname = JPPyString::fromClassNameUTF8(self->m_Method->getClass()->getCanonicalName());
	JPPyObject mname = JPPyString::fromNameUTF8(self->m_Method->getName());
	return PyUnicode_FromFormat("%U.%U", cname.get(), mname.get());
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMethod_getDoc(PyJPMethod *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getDoc");
	JPContext *context = PyJPModule_getContext();
	JPJavaFrame frame = JPJavaFrame::outer();
	PyObject *cached = PyJPSlot_peek((PyObject*) self, &self->m_Doc);
	if (cached != nullptr)
		return cached;

	// Concurrent callers may each build it; the first one published wins (see PyJPSlot_publish). Never wait for
	// another builder: building enters Java and Python and may block on locks that builder's waiters hold.

	// Convert the overloads
	JP_TRACE("Convert overloads");
	const JPMethodList& overloads = self->m_Method->getMethodOverloads();
	JPPyObject ov = JPPyObject::call(PyTuple_New(overloads.size()));
	int i = 0;
	JPClass* methodClass = frame.findClassByName("java.lang.reflect.Method");
	for (auto iter = overloads.begin(); iter != overloads.end(); ++iter)
	{
		JP_TRACE("Set overload", i);
		jvalue v;
		v.l = (*iter)->getJava();
		JPPyObject obj(methodClass->convertToPythonObject(frame, v, true));
		PyTuple_SetItem(ov.get(), i++, obj.keep());
	}

	// Pack the arguments
	{
		JP_TRACE("Pack arguments");
		jvalue v;
		v.l = (jobject) self->m_Method->getClass()->getJavaClass();
		JPPyObject obj(context->_java_lang_Class->convertToPythonObject(frame, v, true));
		JPPyObject args = JPPyTuple_Pack(self, obj.get(), ov.get());
		JP_TRACE("Call Python");
		return PyJPSlot_publish((PyObject*) self, &self->m_Doc, PyObject_Call(_JMethodDoc, args.get(), nullptr));
	}
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}


int PyJPMethod_setDoc(PyJPMethod *self, PyObject *obj, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_setDoc");
	PyJPSlot_replace((PyObject*) self, &self->m_Doc, obj);
	return 0;
	JP_PY_CATCH(-1); // GCOVR_EXCL_LINE
}

PyObject *PyJPMethod_getAnnotations(PyJPMethod *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getAnnotations");
	JPContext *context = PyJPModule_getContext();
	JPJavaFrame frame = JPJavaFrame::outer();
	PyObject *cached = PyJPSlot_peek((PyObject*) self, &self->m_Annotations);
	if (cached != nullptr)
		return cached;

	// First published wins, as for __doc__.

	// Convert the overloads
	JP_TRACE("Convert overloads");
	const JPMethodList& overloads = self->m_Method->getMethodOverloads();
	JPPyObject ov = JPPyObject::call(PyTuple_New(overloads.size()));
	int i = 0;
	JPClass* methodClass = frame.findClassByName("java.lang.reflect.Method");
	for (auto iter = overloads.begin(); iter != overloads.end(); ++iter)
	{
		JP_TRACE("Set overload", i);
		jvalue v;
		v.l = (*iter)->getJava();
		JPPyObject obj(methodClass->convertToPythonObject(frame, v, true));
		PyTuple_SetItem(ov.get(), i++, obj.keep());
	}

	// Pack the arguments
	{
		JP_TRACE("Pack arguments");
		jvalue v;
		v.l = (jobject) self->m_Method->getClass()->getJavaClass();
		JPPyObject obj(context->_java_lang_Class->convertToPythonObject(frame, v, true));
		JPPyObject args = JPPyTuple_Pack(self, obj.get(), ov.get());
		JP_TRACE("Call Python");
		return PyJPSlot_publish((PyObject*) self, &self->m_Annotations, PyObject_Call(_JMethodAnnotations, args.get(), nullptr));
	}
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}


int PyJPMethod_setAnnotations(PyJPMethod *self, PyObject* obj, void *ctx)
{
	PyJPSlot_replace((PyObject*) self, &self->m_Annotations, obj);
	return 0;
}


PyObject *PyJPMethod_getCodeAttr(PyJPMethod *self, void *ctx, const char *attr)
{
	JP_PY_TRY("PyJPMethod_getCodeAttr");
	PyJPModule_getContext();
	PyObject *code = PyJPSlot_peek((PyObject*) self, &self->m_CodeRep);
	if (code == nullptr)
	{
		// First published wins, as for __doc__.
		JPPyObject args = JPPyTuple_Pack(self);
		JP_TRACE("Call Python");
		code = PyJPSlot_publish((PyObject*) self, &self->m_CodeRep, PyObject_Call(_JMethodCode, args.get(), nullptr));
		// Failed (e.g. at the recursion limit): its error is raised, and the
		// next access tries again.
		if (code == nullptr)
			return nullptr;
	}
	PyObject *out = PyObject_GetAttrString(code, attr);
	Py_DECREF(code);
	return out;
	JP_PY_CATCH(nullptr);
}

PyObject *PyJPMethod_getCode(PyJPMethod *self, void *ctxt)
{
	return PyJPMethod_getCodeAttr(self, ctxt, "__code__");
}

PyObject *PyJPMethod_getClosure(PyJPMethod *self, void *ctxt)
{
	return PyJPMethod_getCodeAttr(self, ctxt, "__closure__");
}

PyObject *PyJPMethod_getGlobals(PyJPMethod *self, void *ctxt)
{
	return PyJPMethod_getCodeAttr(self, ctxt, "__globals__");
}

PyObject *PyJPMethod_isBeanAccessor(PyJPMethod *self, PyObject *arg)
{
	JP_PY_TRY("PyJPMethod_isBeanAccessor");
	PyJPModule_getContext();
	return PyBool_FromLong(self->m_Method->isBeanAccessor());
	JP_PY_CATCH(nullptr);
}

PyObject *PyJPMethod_isBeanMutator(PyJPMethod *self, PyObject *arg)
{
	JP_PY_TRY("PyJPMethod_isBeanMutator");
	PyJPModule_getContext();
	return PyBool_FromLong(self->m_Method->isBeanMutator());
	JP_PY_CATCH(nullptr);
}

PyObject *PyJPMethod_matchReport(PyJPMethod *self, PyObject *args)
{
	JP_PY_TRY("PyJPMethod_matchReport");
	PyJPModule_getContext();
	JPPyObjectVector vargs(args);
	string report = self->m_Method->matchReport(vargs);
	// The report holds the parameter and return class names, spelled the way
	// the class __name__ is, so a surrogate in one does not raise.
	return JPPyString::fromClassNameUTF8(report).keep();
	JP_PY_CATCH(nullptr);
}

static PyMethodDef methodMethods[] = {
	{"_isBeanAccessor", (PyCFunction) (&PyJPMethod_isBeanAccessor), METH_NOARGS, ""},
	{"_isBeanMutator", (PyCFunction) (&PyJPMethod_isBeanMutator), METH_NOARGS, ""},
	{"matchReport", (PyCFunction) (&PyJPMethod_matchReport), METH_VARARGS, ""},
	// This is  currently private but may be promoted
	{"_matches", (PyCFunction) (&PyJPMethod_matches), METH_VARARGS, ""},
	{nullptr},
};

// __doc__ is installed separately after type creation, via
// PyJP_NewUnboundSafeGetSet (see pyjp_class.cpp), rather than as a plain
// entry here - see that function's comment for why.
struct PyGetSetDef methodGetSet[] = {
	{"__self__", (getter) (&PyJPMethod_getSelf), nullptr, nullptr, nullptr},
	{"__name__", (getter) (&PyJPMethod_getName), nullptr, nullptr, nullptr},
	{"__annotations__", (getter) (&PyJPMethod_getAnnotations), (setter) (&PyJPMethod_setAnnotations), nullptr, nullptr},
	{"__closure__", (getter) (&PyJPMethod_getClosure), nullptr, nullptr, nullptr},
	{"__code__", (getter) (&PyJPMethod_getCode), nullptr, nullptr, nullptr},
	{"__defaults__", (getter) (&PyJPMethod_getNone), nullptr, nullptr, nullptr},
	{"__kwdefaults__", (getter) (&PyJPMethod_getNone), nullptr, nullptr, nullptr},
	{"__globals__", (getter) (&PyJPMethod_getGlobals), nullptr, nullptr, nullptr},
	{"__qualname__", (getter) (&PyJPMethod_getQualName), nullptr, nullptr, nullptr},
	{nullptr},
};

static PyType_Slot methodSlots[] = {
	{Py_tp_dealloc,   (void*) PyJPMethod_dealloc},
	{Py_tp_traverse,  (void*) PyJPMethod_traverse},
	{Py_tp_clear,     (void*) PyJPMethod_clear},
	{Py_tp_repr,      (void*) PyJPMethod_repr},
	{Py_tp_call,      (void*) PyJPMethod_call},
	{Py_tp_str,       (void*) PyJPMethod_str},
	{Py_tp_descr_get, (void*) PyJPMethod_get},
	{Py_tp_methods,   (void*) methodMethods},
	{Py_tp_getset,    (void*) methodGetSet},
	{0}
};

PyTypeObject *PyJPMethod_Type = nullptr;
static PyType_Spec methodSpec = {
	"_jpype._JMethod",
	sizeof (PyJPMethod),
	0,
	Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE | Py_TPFLAGS_HAVE_GC,
	methodSlots
};

#ifdef __cplusplus
}
#endif

void PyJPMethod_initType(PyObject* module)
{
	// We inherit from PyFunction_Type just so we are an instance
	// for purposes of inspect and tab completion tools.  But
	// we will just ignore their memory layout as we have our own.
	JPPyObject tuple = JPPyTuple_Pack(&PyFunction_Type);
	unsigned long flags = PyFunction_Type.tp_flags;
	PyFunction_Type.tp_flags |= Py_TPFLAGS_BASETYPE;
	PyJPMethod_Type = (PyTypeObject*) PyType_FromSpecWithBases(&methodSpec, tuple.get());
	PyFunction_Type.tp_flags = flags;
	JP_PY_CHECK();

	PyObject *doc = PyJP_NewUnboundSafeGetSet(PyJPMethod_Type, (getter) PyJPMethod_getDoc, (setter) PyJPMethod_setDoc);
	JP_PY_CHECK();
	PyDict_SetItemString(PyJPMethod_Type->tp_dict, "__doc__", doc);
	Py_DECREF(doc);
	JP_PY_CHECK();
	PyType_Modified(PyJPMethod_Type);

	PyModule_AddObject(module, "_JMethod", (PyObject*) PyJPMethod_Type);
	JP_PY_CHECK();
}

JPPyObject PyJPMethod_create(JPMethodDispatch *m, PyObject *instance)
{
	JP_TRACE_IN("PyJPMethod_create");
	auto* self = (PyJPMethod*) PyJPMethod_Type->tp_alloc(PyJPMethod_Type, 0);
	JP_PY_CHECK();
	self->m_Method = m;
	self->m_Instance = instance;
	self->m_Doc = nullptr;
	self->m_Annotations = nullptr;
	self->m_CodeRep = nullptr;
	Py_XINCREF(self->m_Instance);
	return JPPyObject::claim((PyObject*) self);
	JP_TRACE_OUT; /// GCOVR_EXCL_LINE
}
