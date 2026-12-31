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
#include "jp_classloader.h"

JPTypeManager::JPTypeManager(JPJavaFrame& frame)
{
	JP_TRACE_IN("JPTypeManager::init");
	jclass cls = frame.getContext()->getClassLoader()->findClass(frame, "org.jpype.manager.TypeManager");
	m_FindKnownClass = frame.GetMethodID(cls, "findKnownClass", "(Ljava/lang/Class;)J");
	m_FindKnownClassForObject = frame.GetMethodID(cls, "findKnownClassForObject", "(Ljava/lang/Object;)J");
	m_FindClass = frame.GetMethodID(cls, "findClass", "(Ljava/lang/Class;)J");
	m_LookupByName = frame.GetMethodID(cls, "lookupByName", "(Ljava/lang/String;)Ljava/lang/Class;");
	m_FindClassForObject = frame.GetMethodID(cls, "findClassForObject", "(Ljava/lang/Object;)J");
	m_PopulateMethod = frame.GetMethodID(cls, "populateMethod", "(JLjava/lang/reflect/Executable;)V");
	m_PopulateMembers = frame.GetMethodID(cls, "populateMembers", "(Ljava/lang/Class;)V");
	m_GetInnerClasses = frame.GetMethodID(cls, "getInnerClasses", "(Ljava/lang/Class;)[Ljava/lang/String;");
	m_FindInnerClass = frame.GetMethodID(cls, "findInnerClass", "(Ljava/lang/Class;Ljava/lang/String;)Ljava/lang/Class;");
    m_InterfaceParameterCount = frame.GetMethodID(cls, "interfaceParameterCount", "(Ljava/lang/Class;)I");

	// The object instance will be loaded later
	JP_TRACE_OUT;
}

JPClass* JPTypeManager::findUnknownClass(JPJavaFrame& frame, jmethodID method, jvalue* arg)
{
	JPClass* out;
	{
		JPPyCallRelease call;
		out = (JPClass*) (frame.CallLongMethodA(m_JavaTypeManager.get(), method, arg));
	}
	// The JVM can be shut down before the GIL is taken back.  Java gives no
	// wrapper then, or the one it gave is deleted.
	assertJVMRunning(JPContext_global, JP_STACKINFO());
	if (out == nullptr)
		JP_RAISE(PyExc_RuntimeError, "Java gave no wrapper for the class"); // GCOVR_EXCL_LINE
	return out;
}

JPClass* JPTypeManager::findClass(jclass obj)
{
	JP_TRACE_IN("JPTypeManager::findClass");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val;
	val.l = obj;
	// A class that is known is found without waiting, so the GIL is kept.
	auto* out = (JPClass*) (frame.CallLongMethodA(m_JavaTypeManager.get(), m_FindKnownClass, &val));
	if (out == nullptr && obj != nullptr)
		out = findUnknownClass(frame, m_FindClass, &val);
	return out;
	JP_TRACE_OUT;
}

JPClass* JPTypeManager::findClassByName(const string& name)
{
	JP_TRACE_IN("JPTypeManager::findClassByName");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val;
	val.l = (jobject) frame.fromStringUTF8(name);
	{
		// The lookup runs the static initializer, which can wait for another
		// thread that needs the GIL.
		JPPyCallRelease call;
		val.l = frame.CallObjectMethodA(m_JavaTypeManager.get(), m_LookupByName, &val);
	}
	auto* out = findClass((jclass) val.l);
	if (out == nullptr)
	{
		std::stringstream err;
		err << "Class " << name << " is not found";
		JP_RAISE(PyExc_TypeError, err.str());
	}
	return out;
	JP_TRACE_OUT;
}

JPClass* JPTypeManager::findClassForObject(jobject obj)
{
	JP_TRACE_IN("JPTypeManager::findClassForObject");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val;
	val.l = obj;
	auto *cls = (JPClass*) (frame.CallLongMethodA(m_JavaTypeManager.get(), m_FindKnownClassForObject, &val));
	if (cls == nullptr && obj != nullptr)
		cls = findUnknownClass(frame, m_FindClassForObject, &val);
	JP_TRACE("ClassName", cls == NULL ? "null" : cls->getCanonicalName());
	return cls;
	JP_TRACE_OUT;
}

void JPTypeManager::populateMethod(void* method, jobject obj)
{
	JP_TRACE_IN("JPTypeManager::populateMethod");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val[2];
	val[0].j = (jlong) method;
	val[1].l = obj;
	JP_TRACE("Method", method);
	{
		// The types of the parameters may be new, see findUnknownClass().
		JPPyCallRelease call;
		frame.CallVoidMethodA(m_JavaTypeManager.get(), m_PopulateMethod, val);
	}
	// Nothing is filled in once the JVM is shut down.
	assertJVMRunning(JPContext_global, JP_STACKINFO());
	JP_TRACE_OUT;
}

void JPTypeManager::populateMembers(JPClass* cls)
{
	JP_TRACE_IN("JPTypeManager::populateMembers");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val[1];
	val[0].l = (jobject) cls->getJavaClass();
	{
		// Reading the members runs the class loader for the types they name.
		JPPyCallRelease call;
		frame.CallVoidMethodA(m_JavaTypeManager.get(), m_PopulateMembers, val);
	}
	// Nothing is filled in once the JVM is shut down.
	assertJVMRunning(JPContext_global, JP_STACKINFO());
	JP_TRACE_OUT;
}

jobjectArray JPTypeManager::getInnerClasses(JPJavaFrame& frame, JPClass* cls)
{
	JP_TRACE_IN("JPTypeManager::getInnerClasses");
	jvalue val[1];
	val[0].l = (jobject) cls->getJavaClass();
	return (jobjectArray) frame.CallObjectMethodA(m_JavaTypeManager.get(), m_GetInnerClasses, val);
	JP_TRACE_OUT;
}

jclass JPTypeManager::findInnerClass(JPJavaFrame& frame, JPClass* outer, const string& name)
{
	JP_TRACE_IN("JPTypeManager::findInnerClass");
	jvalue val[2];
	val[0].l = (jobject) outer->getJavaClass();
	val[1].l = (jobject) frame.fromStringUTF8(name);
	jclass out;
	{
		// This can run a class loader, see findUnknownClass().
		JPPyCallRelease call;
		out = (jclass) frame.CallObjectMethodA(m_JavaTypeManager.get(), m_FindInnerClass, val);
	}
	return out;
	JP_TRACE_OUT;
}

int JPTypeManager::interfaceParameterCount(JPClass *cls)
{
	JP_TRACE_IN("JPTypeManager::interfaceParameterCount");
	JPJavaFrame frame = JPJavaFrame::outer();
	jvalue val[1];
	val[0].l = (jobject) cls->getJavaClass();
	return frame.CallIntMethodA(m_JavaTypeManager.get(), m_InterfaceParameterCount, val);
	JP_TRACE_OUT;
}
