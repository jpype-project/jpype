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
#ifndef _JPMETHODDISPATCH_H_
#define _JPMETHODDISPATCH_H_

#include <atomic>
#include <memory>
#include "jp_class.h"

class JPMethodDispatch : public JPResource
{
public:

	// codeql[cpp/commented-out-code] - false positive, this is a docstring
	/**
	 * Create a new method based on class and a name;
	 */
	JPMethodDispatch(JPClass *clazz,
			const string& name,
			JPMethodList& overloads,
			jint modifiers);

	~JPMethodDispatch() override;
    JPMethodDispatch(const JPMethodDispatch& method) = delete;
	JPMethodDispatch& operator=(const JPMethodDispatch& method) = delete;

public:

	JPClass* getClass()
	{
		return m_Class;
	}

	const string& getName() const;

	bool hasStatic() const
	{
		return JPModifier::isStatic(m_Modifiers);
	}

	bool isBeanMutator() const
	{
		return JPModifier::isBeanMutator(m_Modifiers);
	}

	bool isBeanAccessor() const
	{
		return JPModifier::isBeanAccessor(m_Modifiers);
	}

	JPPyObject invoke(JPJavaFrame& frame, JPPyObjectVector& vargs, bool instance);
	JPValue invokeConstructor(JPJavaFrame& frame, JPPyObjectVector& vargs);
	bool matches(JPJavaFrame& frame, JPPyObjectVector& args, bool instance);

	string matchReport(JPPyObjectVector& sequence);

	const JPMethodList& getMethodOverloads()
	{
		return m_Overloads;
	}

private:
	/** Search for a matching overload.
	 *
	 * @param searchInstance is true if the first argument is to be skipped
	 * when matching with a non-static.
	 * @param keepPrecision is true to skip an overload that would lose
	 * precision if there is one that does not.
	 */
	bool findOverload(JPJavaFrame& frame, JPMethodMatch &bestMatch, JPPyObjectVector& vargs, bool searchInstance, bool raise,
			bool keepPrecision = true);

	/** Check for an overload that keeps the precision this one would lose.
	 *
	 * Java never passes a double to a float, but a Python number converts to
	 * both.
	 *
	 * @param match is a successful match of the overload to check.
	 * @return true if the match passes a value of more precision to a float
	 * and another overload takes each such value as a double.
	 */
	bool hasDoubleVersion(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg, bool callInstance);

	JPClass*      m_Class;
	string        m_Name;
	JPMethodList  m_Overloads;
	jlong         m_Modifiers;

	// Cache of the last resolved overload.  m_CachedHash[i] holds an
	// argument hash for which this dispatch chose m_Overloads[i], and
	// m_LastIndex the overload chosen last.  The cache belongs to the
	// dispatch: overloads are shared between the dispatches of a class
	// and its subclasses, which have different candidate sets.  The two
	// are read separately, but any hash stored for an overload is a valid
	// result for that overload, so a mixed read is still correct.
	std::unique_ptr<std::atomic<long>[]> m_CachedHash;
	std::atomic<int> m_LastIndex{-1};
} ;

#endif // _JPMETHODDISPATCH_H_
