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
#include <cstdint>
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
			vector<uint64_t>&& precedence,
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
	/** Check if one overload is before another in Java's order of their
	 * parameters, in a call on an object or on the class. */
	bool isOrdered(JPMethod* method, JPMethod* other, bool callInstance) const;

	/** Check if Java prefers the overload of one match to that of another by
	 * their parameters. */
	bool isMoreSpecific(JPJavaFrame& frame, JPMethodMatch& match, JPMethodMatch& otherMatch,
			bool callInstance) const;

	/** Search for a matching overload.
	 *
	 * @param searchInstance is true if the first argument is to be skipped
	 * when matching with a non-static.
	 * @param all is true to try the overloads that change a value too.
	 * @param inRange is true to leave out those with a boxed type that can not
	 * hold an int, if another one takes it.
	 * @param worse are overloads to leave out, as another one changes less.
	 */
	bool findOverload(JPJavaFrame& frame, JPMethodMatch &bestMatch, JPPyObjectVector& vargs, bool searchInstance, bool raise,
			bool all = false, bool inRange = false, const JPMethodList* worse = nullptr);

	/** Choose the overload as Java does, in three steps (JLS 15.12.2): without
	 * boxing, with it, and with a variable number of arguments.  The first step
	 * that has a method ends the search, and the most specific one is taken.
	 *
	 * @param rounded is set if Java takes a method that would round an int, and
	 * all others that are left need the packing.
	 * @return false if Java has no answer, as an argument has no Java type or no
	 * method takes them all.
	 */
	bool findInSteps(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match, JPPyObjectVector& arg,
			bool callInstance, bool& rounded);
	bool findInSteps(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match, JPPyObjectVector& arg,
			bool callInstance, bool& rounded, bool isStatic);

	/** Get the one method that Java calls for an int that it rounds, if this is
	 * the only static or the only instance method that takes the arguments. */
	JPMethod* findOtherKind(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg);

	/** Get the overloads that change more arguments than another one does.
	 *
	 * @return none if an overload takes all arguments as they are.
	 */
	JPMethodList findMoreChanging(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg, bool callInstance);

	/** Check if an int does not fit in a boxed type of a match, while another
	 * overload takes it as it is. */
	bool isRangeAvoidable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg, bool callInstance);

	/** Check if Java takes the arguments for a method without type variables.
	 *
	 * @param match is a working copy.
	 */
	bool isJavaCallable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg, bool callInstance);

	/** Check if this belongs to an interface that overloads a method of
	 * Object. */
	bool hasObjectMethod() const;

	/** Check if a method of Object takes the arguments. */
	bool isObjectCall(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
			bool callInstance);

	/** Check if one overload would make Infinity of a number that another one
	 * takes as it is.  One that makes a boolean of an int does not.
	 *
	 * @param match is a working copy.
	 */
	bool isInfinityAvoidable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
			bool callInstance);

	/** Find the method Java would call without packing any argument into a
	 * variable arity array.
	 *
	 * @param bestMatch is the best match so far, replaced if there is one.
	 * @param match is a working copy, which records every conversion tried.
	 * @return false if there is none, or Java could not choose.
	 */
	bool findFixedArity(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match,
			JPPyObjectVector& arg, bool callInstance);

	JPClass*      m_Class;
	string        m_Name;
	JPMethodList  m_Overloads;
	// Bits from MethodResolution.getPrecedence, empty if all are clear.  This
	// belongs to the dispatch, as the overloads are shared between the
	// dispatches of a class and its subclasses.
	vector<uint64_t> m_Precedence;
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
