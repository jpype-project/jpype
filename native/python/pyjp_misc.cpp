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


#ifdef __cplusplus
extern "C" {
#endif

JNIEXPORT jlong JNICALL
Java_org_jpype_manager_StringManager_impl(JNIEnv *env, jclass obj, jlong contextPtr, jstring name)
{
	JPContext* context = reinterpret_cast<JPContext*>(contextPtr);
	PyJPModuleState* st = context->modulestate;
	JPJavaFrame frame = JPJavaFrame::external(env, context);
	JPPyCallAcquire callback(st);
	try
	{
		if (st->strings_dict == nullptr)
			return 0;


		string str = frame.toStringUTF8(name);
		auto len = static_cast<Py_ssize_t>(str.size());
		JPPyObject bytes = JPPyObject::call(PyBytes_FromStringAndSize(str.c_str(), len));

		// This messes with ownership so it is dangerous to apply as RAII
		PyObject* pyStr = PyUnicode_FromEncodedObject(bytes.get(), "UTF-8", "strict");
		if (pyStr == nullptr)
			JP_RAISE_PYTHON();

		PyUnicode_InternInPlace(&pyStr);

		PyObject* canonical = PyDict_SetDefault(st->strings_dict, pyStr, pyStr);
		Py_XINCREF(canonical);
		Py_DECREF(pyStr);
		return reinterpret_cast<jlong>(canonical);
	}
	catch (JPBaseError& ex)
	{
		ex.toJava(context);
	}
	catch (...)
	{
		if (context != nullptr)
			env->ThrowNew(context->m_RuntimeException, "unknown error");
	}
	return 0;
}

// PyJPModule_rethrow is defined in pyjp_module.cpp.

// PyJPModule_installGC is defined in pyjp_module.cpp.

#ifdef __cplusplus
}
#endif

#ifdef JP_INSTRUMENTATION

// Test-only fault injection trigger, set via _jpype.fault("Name") from
// Python. Deliberately a single process-wide global rather than
// per-interpreter state: PyJPModuleFault_check/throw are called from deep
// inside native/common/ call frames (JP_TRACE_IN/JP_FAULT_RETURN/JP_BLOCK)
// with no module/state pointer available, and this path never runs in
// production (JP_INSTRUMENTATION is coverage-build only).
uint32_t _PyJPModule_fault_code = 0;

int PyJPModuleFault_check(uint32_t code)
{
	return (code == _PyJPModule_fault_code);
}

void PyJPModuleFault_throw(uint32_t code)
{
	if (code == _PyJPModule_fault_code)
	{
		_PyJPModule_fault_code = (uint32_t) -1;
		JP_RAISE(PyExc_SystemError, "fault");
	}
}
#endif


