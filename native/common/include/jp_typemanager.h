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
#ifndef _JPTYPE_MANAGER_H_
#define _JPTYPE_MANAGER_H_

/**
 * These functions will manage the cache of found type, be it primitive types, class types or the "magic" types.
 */

class JPTypeManager
{
	friend class JPContext;
public:

	/**
	 * Initialize the type manager caches
	 */
	explicit JPTypeManager(JPJavaFrame& frame);
	~JPTypeManager() = default;

	/**
	 * Find a class using a native name.
	 *
	 * The pointer returned is NOT owned by the caller
	 */
	JPClass* findClass(jclass cls);
	JPClass* findClassByName(const string& str);
	JPClass* findClassForObject(jobject obj);
	void populateMethod(void* method, jobject obj);
	void populateMembers(JPClass* cls);

	/**
	 * Get the name and the binary name of each public inner class in turn.
	 *
	 * This runs no class loader.  The members of the class must be filled in.
	 *
	 * @return a list of Java strings, or null if there is no inner class.
	 */
	jobjectArray getInnerClasses(JPJavaFrame& frame, JPClass* cls);

	/**
	 * Load an inner class by its binary name.
	 */
	jclass findInnerClass(JPJavaFrame& frame, JPClass* outer, const string& name);
    int interfaceParameterCount(JPClass* cls);

private:
	/**
	 * Wrap a class without the GIL, which must be held on entry.
	 *
	 * This can run a class loader, which may wait for another thread.
	 */
	JPClass* findUnknownClass(JPJavaFrame& frame, jmethodID method, jvalue* arg);

	JPObjectRef m_JavaTypeManager;
	jmethodID m_FindKnownClass;
	jmethodID m_FindKnownClassForObject;
	jmethodID m_FindClass;
	jmethodID m_LookupByName;
	jmethodID m_FindClassForObject;
	jmethodID m_PopulateMethod;
	jmethodID m_PopulateMembers;
	jmethodID m_GetInnerClasses;
	jmethodID m_FindInnerClass;
    jmethodID m_InterfaceParameterCount;
} ;

#endif // _JPCLASS_H_
