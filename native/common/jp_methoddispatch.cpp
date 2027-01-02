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
#include <algorithm>
#include <utility>
#include "jpype.h"
#include "jp_method.h"
#include "jp_methoddispatch.h"

JPMethodDispatch::JPMethodDispatch(JPClass* clazz,
		const string& name,
		JPMethodList& overloads,
		vector<uint64_t>&& precedence,
		jint modifiers)
: m_Name(name), m_Precedence(std::move(precedence))
{
	m_Class = clazz;
	m_Overloads = overloads;
	m_Modifiers = modifiers;
	m_CachedHash.reset(new std::atomic<long>[m_Overloads.size()]);
	for (size_t i = 0; i < m_Overloads.size(); ++i)
		m_CachedHash[i].store(-1, std::memory_order_relaxed);
}

JPMethodDispatch::~JPMethodDispatch()
= default;

const string& JPMethodDispatch::getName() const
{
	return m_Name;
}

bool JPMethodDispatch::isOrdered(JPMethod* method, JPMethod* other, bool callInstance) const
{
	size_t n = m_Overloads.size();
	size_t i = std::find(m_Overloads.begin(), m_Overloads.end(), method) - m_Overloads.begin();
	size_t j = std::find(m_Overloads.begin(), m_Overloads.end(), other) - m_Overloads.begin();
	// On an object a static and an instance method get the same arguments.
	bool mixed = callInstance && method->isStatic() != other->isStatic();
	size_t bit = i * n + j + (mixed ? n * n : 0);
	// The bits after the last one that is set are left out.
	return bit / 64 < m_Precedence.size() && ((m_Precedence[bit / 64] >> (bit % 64)) & 1) != 0;
}

bool JPMethodDispatch::isMoreSpecific(JPJavaFrame& frame, JPMethodMatch& match, JPMethodMatch& otherMatch,
		bool callInstance) const
{
	JPMethod* method = match.m_Overload;
	JPMethod* other = otherMatch.m_Overload;
	if (!isOrdered(method, other, callInstance))
		return false;

	bool mixed = callInstance && method->isStatic() != other->isStatic();

	// The order is Java's only for arguments that Java takes.  Within a class
	// and its bases it counts for the others too, but it must not choose
	// between types that do not know each other.  An overload of an interface
	// does not hide the method of Object from an int that it would round.
	return (!mixed && method->getClass()->isAssignableFrom(frame, other->getClass())
			&& !(other->getClass() == JPContext_global->_java_lang_Object
			&& method->getClass()->isInterface() && method->isRounding(match, otherMatch)))
			|| method->isJavaCall(frame, match, otherMatch);
}

bool JPMethodDispatch::findOverload(JPJavaFrame& frame, JPMethodMatch &bestMatch, JPPyObjectVector& arg,
		bool callInstance, bool raise, bool all, bool inRange, const JPMethodList* worse)
{
	JP_TRACE_IN("JPMethodDispatch::findOverload");
	JP_TRACE("Checking overload", m_Name);
	JP_TRACE("Got overloads to check", m_Overloads.size());
	JPMethodList ambiguous;

	// Check cache to see if we already resolved this overload.
	//   First we need to see if the hash matches for the last set of arguments.
	//   Then make sure we don't hit the rare case that the hash was -1 by chance.
	//   Then make sure it isn't variadic list match, as the hash of an opaque list
	//   element can't be resolved without going through the resolution process.
	// The index is published with release after its hash is stored, so the
	// hash read here is at least as new as the index.
	int last = m_LastIndex.load(std::memory_order_acquire);
	JPMethod* cachedMethod = last >= 0 && bestMatch.m_Hash != -1 ? m_Overloads[last] : nullptr;
	if (cachedMethod != nullptr && !cachedMethod->isVarArgs())
	{
		if (m_CachedHash[last].load(std::memory_order_relaxed) == bestMatch.m_Hash)
		{
			bestMatch.m_Overload = cachedMethod;
			bestMatch.m_Overload->matches(frame, bestMatch, callInstance, arg);

			if (bestMatch.m_Type > JPMatch::_explicit)
				return true;

			// The cache-hit attempt failed. JPMethod::matches() unconditionally
			// sets m_Overload = this regardless of success, so bestMatch is left
			// looking like "we already found cachedMethod" even though we
			// didn't -- undo that, or the fallback below mistakes this stale
			// leftover for a real match (skipping the "first match" branch, and
			// then the final "no matching overload found" check too, since
			// m_Overload is non-null) and returns a bogus success with a
			// bestMatch that never actually resolved to a valid conversion.
			bestMatch.m_Overload = nullptr;
			bestMatch.m_Type = JPMatch::_none;
		}
	}

#ifdef JP_INSTRUMENTATION
	// Lets a test tell whether a call was answered by the cache.
	PyJPModuleFault_throw(compile_hash("JPMethodDispatch::findOverload::resolve"));
#endif

	for (auto & a : bestMatch.m_Arguments)
	{
		if (a.index == nullptr && PyIndex_Check(a.object) && !PyLong_Check(a.object))
			a.index = std::make_shared<JPPyObject>();
		if (a.values == nullptr && PyObject_CheckBuffer(a.object))
			a.values = std::make_shared<JPArrayValues>();
	}

	// We need two copies of the match.  One to hold the best match we have
	// found, and one to hold the test of the next overload.
	JPMethodMatch match = bestMatch;

	bool rounded = false;
	bool inSteps = !all && findInSteps(frame, bestMatch, match, arg, callInstance, rounded);

	// Java would round an int, but would not pack it.  Do neither silently, so
	// try all overloads, unless the one found that way changes the int.
	if (rounded)
	{
		JPMethodMatch trial = bestMatch;
		trial.m_Hash = -1;
		if (!findOverload(frame, trial, arg, callInstance, false, true)
				|| !trial.m_Overload->isChangingValue(trial))
		{
			bestMatch.addContentDependent(match);
			return findOverload(frame, bestMatch, arg, callInstance, raise, true);
		}
	}

	// Set if a variable arity method needs its last arguments packed into an
	// array, and if another overload matched, or was not tried, without that.
	bool expanded = false;
	bool fixed = false;

	// The overloads that an interface adds to the methods of Object.
	bool withObject = hasObjectMethod();
	bool avoidInfinity = withObject && isInfinityAvoidable(frame, match, arg, callInstance);

	// The overloads that were left out because they would change a value, or
	// because Java takes another one and not these.
	JPMethodList changing;
	bool java = !all && !inSteps && isJavaCallable(frame, match, arg, callInstance);

	// Check each overload in order (the TypeManager orders them by priority
	// according to Java overload rules).
	bool exactInstance = false;
	for (auto & current : m_Overloads)
	{
		if (inSteps)
			break;
		if (exactInstance && !current->isStatic())
			continue;
		if (worse != nullptr && std::find(worse->begin(), worse->end(), current) != worse->end())
			continue;
		JP_TRACE("Trying to match", current->toString());
		current->matches(frame, match, callInstance, arg);

		JP_TRACE("  match ended", match.m_Type);
		// Java takes an int as it is, so try the others first.
		if (!all && match.m_Type == JPMatch::_implicit
				&& ((java && current->getJavaPhase(frame, match) == 0) || current->isOutOfRange(match)
				|| current->isChangingValue(match) || current->isInfinite(match)))
		{
			changing.push_back(current);
			continue;
		}
		// What is called instead must not change the int either.
		if (inRange && match.m_Type == JPMatch::_implicit
				&& (isRangeAvoidable(frame, match, arg, callInstance) || current->isChangingInt(match)))
			continue;
		if (avoidInfinity && match.m_Type >= JPMatch::_implicit && current->isInfinite(match))
			continue;
		// An array may not be one of the type that a type variable stands for.
		if (withObject && match.m_Type >= JPMatch::_implicit && !match.m_IsVarIndirect
				&& current->isVarArgs() && current->isErased()
				&& isObjectCall(frame, match, arg, callInstance))
			continue;
		if (match.m_Type == JPMatch::_exact)
		{
			// We can bypass the process here as there is no better match than exact.
			bestMatch.take(match);
			expanded = expanded || match.m_IsVarIndirect;
			fixed = fixed || current != m_Overloads.back();
			ambiguous.clear();
			if (callInstance || !hasStatic() || !current->isInstance())
				break;
			// A call on the class is a static one in Java, so look for a
			// static method that takes the object as exactly.
			exactInstance = true;
			continue;
		}
		if (exactInstance || match.m_Type < JPMatch::_implicit)
			continue;
		(match.m_IsVarIndirect ? expanded : fixed) = true;

		// If this is the first match then make it the best.
		if (bestMatch.m_Overload == nullptr)
		{
			bestMatch.take(match);
			continue;
		}

		// An inherited method is never an exact match, as the object is of a
		// subclass, but nothing fits exact arguments better.  This is an array
		// passed to a variable arity method, or a Python float where the other
		// method takes a Java float.  An array of a type variable is not known
		// to be exact.
		bool hidden = isMoreSpecific(frame, bestMatch, match, callInstance);
		if (match.m_IsExactArguments && !match.m_IsVarIndirect
				&& !(current->isVarArgs() && current->isErased())
				&& current->isStatic() == bestMatch.m_Overload->isStatic()
				&& (hidden || current->isVarArgs()
				|| !bestMatch.m_Overload->isJavaCall(frame, bestMatch, match)))
		{
			bestMatch.take(match);
			ambiguous.clear();
			continue;
		}

		// If the best does not hide the other, than we have ambiguity.
		if (!hidden)
		{
			// In a call on an object Java compares a static and an instance
			// method by their arguments too, so take the one that Java calls.
			if (callInstance && current->isStatic() != bestMatch.m_Overload->isStatic())
			{
				bool bestFits = bestMatch.m_Overload->isJavaCall(frame, bestMatch, match);
				if (bestFits != current->isJavaCall(frame, match, bestMatch))
				{
					if (!bestFits)
					{
						bestMatch.take(match);
						// Those that Java would not call either are out.
						ambiguous.erase(std::remove_if(ambiguous.begin(), ambiguous.end(), [&](JPMethod* method)
								{
									method->matches(frame, match, callInstance, arg);
									return !method->isJavaCall(frame, match, bestMatch);
								}), ambiguous.end());
					}
					continue;
				}
			}

			// See if we can match based on instance
			if (callInstance == !current->isStatic())
			{
				// if current matches instance and best does not switch
				if (callInstance == bestMatch.m_Overload->isStatic())
				{
					bestMatch.take(match);
					// Java does not look at instance methods in a call on a
					// class, so they are not ambiguous there.
					if (!callInstance)
						ambiguous.clear();
					continue;
				}
			} else
			{
				// if best matches instance and current does not, no ambiguity
				if (callInstance == !bestMatch.m_Overload->isStatic())
				{
					continue;
				}
			}

			// If the best match is worse than current, switch
			if (bestMatch.m_Type < match.m_Type)
			{
				bestMatch.take(match);
				// Remove any prior ambiguity
				ambiguous.clear();
				continue;
			}

			// If the best match is still better than current, keep it
			if (bestMatch.m_Type > match.m_Type)
			{
				continue;
			}

			JP_TRACE("Adding to ambiguous list");

			// Keep trace of ambiguous overloads for the error report.
			ambiguous.push_back(current);
		}
	}

	// Java packs arguments into an array only if no method takes them as they
	// are, however well the elements match.
	if (expanded && fixed
			&& findFixedArity(frame, bestMatch, match, arg, callInstance))
		ambiguous.clear();

	// Nothing else takes the arguments.  The bridge of an overload that was left
	// out takes any object, but fails in Java.  In a call on the class an int is
	// not the object of an instance method if a static method takes it.  And an
	// array of ints does not become one of doubles because the rest is left out.
	if (!changing.empty() && (bestMatch.m_Overload == nullptr
			|| bestMatch.m_Overload->isArrayToFloating(bestMatch)
			|| (!callInstance && bestMatch.m_Overload->isInstance() && bestMatch[0].getJPClass() == nullptr
			&& std::any_of(changing.begin(), changing.end(), [&](JPMethod* method)
			{
				return method->isStatic() && method->matches(frame, match, callInstance, arg) >= JPMatch::_implicit
						&& !method->isOutOfRange(match);
			}))
			|| (bestMatch.m_Overload->isBridge() && bestMatch.m_Overload->isErased()
			&& std::any_of(changing.begin(), changing.end(), [&](JPMethod* method)
			{
				return method->getClass() == bestMatch.m_Overload->getClass()
						&& method->isMoreSpecificInvocation(frame, bestMatch.m_Overload);
			}))))
	{
		bestMatch.addContentDependent(match);
		bestMatch.m_Overload = nullptr;
		bestMatch.m_Type = JPMatch::_none;
		return findOverload(frame, bestMatch, arg, callInstance, raise, true);
	}

	// If every overload changes an argument, the others still count.  This only
	// replaces an answer that changes more, and never makes one.  A boolean is
	// further from an int than a number with other digits.
	if (all && worse == nullptr && bestMatch.m_Overload != nullptr && ambiguous.empty()
			&& arg.size() > (callInstance ? 2 : 1) && !bestMatch.m_Overload->isOutOfRange(bestMatch))
	{
		JPMethodList others = findMoreChanging(frame, match, arg, callInstance);
		if (std::find(others.begin(), others.end(), bestMatch.m_Overload) != others.end())
		{
			JPMethodMatch trial = bestMatch;
			trial.m_Hash = -1;
			trial.m_Overload = nullptr;
			trial.m_Type = JPMatch::_none;
			bestMatch.addContentDependent(match);
			bool found = findOverload(frame, trial, arg, callInstance, false, true, inRange, &others);
			// If those are ambiguous then an error is better than to lose digits
			// that they keep.  Between a static and an instance method the order
			// of the two has decided before, so leave that as it is.
			bool isStatic = bestMatch.m_Overload->isStatic();
			if (!found && bestMatch.m_Overload->isLosingDigits(bestMatch)
					&& std::all_of(m_Overloads.begin(), m_Overloads.end(), [&](JPMethod* method)
					{
						return method->isStatic() == isStatic;
					}))
			{
				bestMatch.m_Overload = nullptr;
				bestMatch.m_Type = JPMatch::_none;
				return findOverload(frame, bestMatch, arg, callInstance, raise, true, inRange, &others);
			}
			if (found && !trial.m_Overload->isOutOfRange(trial)
					&& (!trial.m_Overload->isIntToBoolean(trial) || bestMatch.m_Overload->isIntToBoolean(bestMatch)))
			{
				bestMatch.take(trial);
				return true;
			}
		}
	}

	// If this fails because a boxed type can not hold an int, then look again
	// without such overloads.
	if (all && !inRange && bestMatch.m_Overload != nullptr
			&& (!ambiguous.empty() || bestMatch.m_Overload->isOutOfRange(bestMatch, true))
			&& std::any_of(m_Overloads.begin(), m_Overloads.end(), [&](JPMethod* method)
			{
				return method->matches(frame, match, callInstance, arg) == JPMatch::_implicit
						&& isRangeAvoidable(frame, match, arg, callInstance);
			}))
	{
		bestMatch.addContentDependent(match);
		bestMatch.m_Overload = nullptr;
		bestMatch.m_Type = JPMatch::_none;
		return findOverload(frame, bestMatch, arg, callInstance, raise, true, true, worse);
	}

	// Those that were left out may decide, unless digits are lost.
	if (!all && !changing.empty() && !ambiguous.empty())
	{
		JPMethodMatch trial = bestMatch;
		trial.m_Hash = -1;
		trial.m_Overload = nullptr;
		trial.m_Type = JPMatch::_none;
		if (findOverload(frame, trial, arg, callInstance, false, true)
				&& !trial.m_Overload->isLosingDigits(trial))
		{
			bestMatch.addContentDependent(trial);
			bestMatch.take(trial);
			return true;
		}
	}

	// Only Java's order decides between a static and an instance method, so
	// take the one it calls if those that keep the int are ambiguous.
	if (callInstance && !all && !changing.empty() && !ambiguous.empty())
	{
		JPMethod* other = findOtherKind(frame, match, arg);
		if (other != nullptr)
		{
			bestMatch.addContentDependent(match);
			other->matches(frame, bestMatch, callInstance, arg);
			return true;
		}
	}

	// If we have an ambiguous overload report an error.
	if (!ambiguous.empty())
	{
		if (!raise)
			return false;
		ambiguous.push_back(bestMatch.m_Overload);

		// We have two possible overloads so we declare an error
		std::stringstream ss;
		if (JPModifier::isConstructor(m_Modifiers))
			ss << "Ambiguous overloads found for constructor " << m_Class->getCanonicalName() << "(";
		else
			ss << "Ambiguous overloads found for " << m_Class->getCanonicalName() << "." << getName() << "(";
		size_t start = callInstance ? 1 : 0;
		for (size_t i = start; i < arg.size(); ++i)
		{
			if (i != start)
				ss << ",";
			ss << Py_TYPE(arg[i])->tp_name;
		}
		ss << ")" << " between:" << std::endl;
		for (auto & ambiguous_mthd : ambiguous)
		{
			ss << "\t" << ambiguous_mthd->toString() << std::endl;
		}
		JP_RAISE(PyExc_TypeError, ss.str());
		JP_TRACE(ss.str());
	}

	// If we can't find a matching overload throw an error.
	if (!bestMatch.m_Overload)
	{
		if (!raise)
			return false;
		std::stringstream ss;
		if (JPModifier::isConstructor(m_Modifiers))
			ss << "No matching overloads found for constructor " << m_Class->getCanonicalName() << "(";
		else
		{
			ss << "No matching overloads found for ";
			if (!callInstance)
				ss << "*static* ";
			ss << m_Class->getCanonicalName() << "." << getName() << "(";
		}
		size_t start = callInstance ? 1 : 0;
		for (size_t i = start; i < arg.size(); ++i)
		{
			if (i != start)
				ss << ",";
			ss << Py_TYPE(arg[i])->tp_name;
		}
		ss << ")" << ", options are:" << std::endl;
		for (auto current : m_Overloads)
		{
				ss << "\t" << current->toString();
			ss << std::endl;
		}
		JP_RAISE(PyExc_TypeError, ss.str());
	}

	// Cache only a result decided by the argument types: every conversion
	// tried was recorded in match, the working copy used for each overload,
	// or in the copy of it that is the best match.
	if (bestMatch.m_Type >= JPMatch::_implicit && match.isCacheable() && bestMatch.isCacheable()
			&& bestMatch.m_Hash != -1)
	{
		for (size_t i = 0; i < m_Overloads.size(); ++i)
		{
			if (m_Overloads[i] != bestMatch.m_Overload)
				continue;
			m_CachedHash[i].store(bestMatch.m_Hash, std::memory_order_relaxed);
			m_LastIndex.store((int) i, std::memory_order_release);
			break;
		}
	}

	JP_TRACE("Best match", bestMatch.m_Overload->toString());
	return true;
	JP_TRACE_OUT;
}

// Java knows nothing of a conversion that was added from Python.
static bool isCustom(JPMethodMatch& match)
{
	return std::any_of(match.m_Arguments.begin() + match.m_Skip, match.m_Arguments.end(), [](JPMatch& a)
			{
				return a.conversion != nullptr && a.conversion->isCustom();
			});
}

bool JPMethodDispatch::findInSteps(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match,
		JPPyObjectVector& arg, bool callInstance, bool& rounded)
{
	if (m_Overloads.size() < 2 || !JPMethod::hasJavaTypes(frame, match, callInstance ? 1 : 0))
		return false;
	if (findInSteps(frame, bestMatch, match, arg, callInstance, rounded, true))
		return true;
	if (rounded)
		return false;
	// In a call on the class Java takes only static methods.  The object may be
	// the first argument of an instance method in Python, if no static one takes
	// the arguments in any way.
	return !callInstance && arg.size() > 0 && match[0].getJPClass() != nullptr
			&& !match[0].getJPClass()->isPrimitive()
			&& std::none_of(m_Overloads.begin(), m_Overloads.end(), [&](JPMethod* method)
			{
				return method->isStatic() && method->matches(frame, match, callInstance, arg) >= JPMatch::_implicit;
			})
			&& findInSteps(frame, bestMatch, match, arg, callInstance, rounded, false);
}

bool JPMethodDispatch::findInSteps(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match,
		JPPyObjectVector& arg, bool callInstance, bool& rounded, bool isStatic)
{
	JPMethodList candidates;
	int step = 4;
	int bridgeStep = 4;
	bool rounding = false;
	for (auto & current : m_Overloads)
	{
		if (!callInstance && current->isInstance() == isStatic)
			continue;
		if (current->matches(frame, match, callInstance, arg) < JPMatch::_implicit)
			continue;
		if (isCustom(match))
			return false;
		int phase = current->getJavaPhase(frame, match);
		if (phase == 0 && !match.m_IsVarIndirect && current->getJavaPhase(frame, match, true) != 0)
			rounding = true;
		if (phase == 0 || phase > step)
			continue;
		// Java calls the method with the narrower parameters instead.
		if (current->isErased() && current->isBridge())
		{
			bridgeStep = std::min(bridgeStep, phase);
			continue;
		}
		if (phase < step)
			candidates.clear();
		step = phase;
		candidates.push_back(current);
	}

	rounded = rounding && step == 3;
	if (rounded)
		return false;

	// The method behind a bridge may take a value that JPype does not convert.
	if (bridgeStep < step)
		return false;

	// Java may not take the arguments for the type that a type variable stands
	// for, so the choice is not known.
	if (std::any_of(candidates.begin(), candidates.end(), [](JPMethod* method)
			{
				return method->isErased();
			}))
		return false;

	size_t count = arg.size() - (callInstance || !isStatic ? 1 : 0);
	bool none = arg.size() > 0 && arg[arg.size() - 1] == Py_None;
	for (auto & current : candidates)
	{
		if (!std::all_of(candidates.begin(), candidates.end(), [&](JPMethod* other)
				{
					return current == other || (step == 3 ? current->isMoreSpecificPacked(frame, other, count)
							: current->isMoreSpecificInvocation(frame, other, none));
				}))
			continue;
		current->matches(frame, match, callInstance, arg);
		bestMatch.take(match);
		return true;
	}
	return false;
}

bool JPMethodDispatch::isJavaCallable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
		bool callInstance)
{
	if (m_Overloads.size() < 2 || !JPMethod::hasJavaTypes(frame, match, callInstance ? 1 : 0))
		return false;
	bool found = false;
	for (auto & current : m_Overloads)
	{
		if (current->matches(frame, match, callInstance, arg) < JPMatch::_implicit)
			continue;
		if (isCustom(match))
			return false;
		found = found || (!current->isErased() && (callInstance || current->isStatic())
				&& current->getJavaPhase(frame, match) != 0);
	}
	return found;
}

JPMethod* JPMethodDispatch::findOtherKind(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg)
{
	JPMethod* found = nullptr;
	int count[2] = {0, 0};
	for (auto & current : m_Overloads)
	{
		if (current->matches(frame, match, true, arg) < JPMatch::_implicit)
			continue;
		count[current->isStatic() ? 1 : 0]++;
		if (match.m_IsVarIndirect || current->getJavaPhase(frame, match, true) == 0)
			continue;
		if (found != nullptr)
			return nullptr;
		found = current;
	}
	return found != nullptr && count[found->isStatic() ? 1 : 0] == 1 ? found : nullptr;
}

JPMethodList JPMethodDispatch::findMoreChanging(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
		bool callInstance)
{
	std::vector<std::pair<JPMethod*, std::vector<bool>>> changes;
	for (auto & current : m_Overloads)
	{
		if (current->matches(frame, match, callInstance, arg) < JPMatch::_implicit)
			continue;
		changes.emplace_back(current, current->getChanges(match));
		auto& last = changes.back().second;
		if (std::find(last.begin(), last.end(), true) == last.end())
			return JPMethodList();
	}
	JPMethodList result;
	for (auto & current : changes)
	{
		if (std::any_of(changes.begin(), changes.end(), [&](const std::pair<JPMethod*, std::vector<bool>>& other)
				{
					// One that can not hold the value does not run.
					other.first->matches(frame, match, callInstance, arg);
					if (other.first->isOutOfRange(match))
						return false;
					// The other one changes only some of the same arguments.
					return other.second != current.second && std::equal(other.second.begin(), other.second.end(),
							current.second.begin(), [](bool a, bool b)
							{
								return !a || b;
							});
				}))
			result.push_back(current.first);
	}
	return result;
}

bool JPMethodDispatch::isRangeAvoidable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
		bool callInstance)
{
	if (!match.m_Overload->isOutOfRange(match, true))
		return false;
	JPMethodMatch other = match;
	bool found = std::any_of(m_Overloads.begin(), m_Overloads.end(), [&](JPMethod* method)
			{
				return method != match.m_Overload && !method->isErased()
						&& method->matches(frame, other, callInstance, arg) >= JPMatch::_implicit
						&& !method->isOutOfRange(other)
						&& !method->isChangingInt(other);
			});
	match.addContentDependent(other);
	return found;
}

bool JPMethodDispatch::hasObjectMethod() const
{
	return m_Class->isInterface() && std::any_of(m_Overloads.begin(), m_Overloads.end(),
			[](JPMethod* method)
			{
				return method->getClass() == JPContext_global->_java_lang_Object;
			});
}

bool JPMethodDispatch::isObjectCall(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
		bool callInstance)
{
	JPMethodMatch other = match;
	bool found = std::any_of(m_Overloads.begin(), m_Overloads.end(), [&](JPMethod* method)
			{
				return method->getClass() == JPContext_global->_java_lang_Object
						&& method->matches(frame, other, callInstance, arg) >= JPMatch::_implicit;
			});
	match.addContentDependent(other);
	return found;
}

bool JPMethodDispatch::isInfinityAvoidable(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg,
		bool callInstance)
{
	bool infinite = false;
	bool finite = false;
	for (auto & current : m_Overloads)
	{
		if (current->matches(frame, match, callInstance, arg) < JPMatch::_implicit)
			continue;
		if (current->isInfinite(match))
			infinite = true;
		else if (!current->isIntToBoolean(match))
			finite = true;
	}
	return infinite && finite;
}

bool JPMethodDispatch::findFixedArity(JPJavaFrame& frame, JPMethodMatch& bestMatch, JPMethodMatch& match,
		JPPyObjectVector& arg, bool callInstance)
{
	JP_TRACE_IN("JPMethodDispatch::findFixedArity");
	// Collect the methods of the first phase of JLS 15.12.2 that has any.
	JPMethodList candidates;
	int best = 0;
	for (auto & current : m_Overloads)
	{
		// This one is known to need the packing.
		if (current == bestMatch.m_Overload && bestMatch.m_IsVarIndirect)
			continue;
		// In a call on the class the first argument may be the instance, but
		// a static method comes first.
		bool direct = callInstance || current->isStatic();
		if (!direct && bestMatch.m_Overload->isStatic())
			continue;
		// Java calls the method with the narrower parameters instead.
		if (current->isErased() && current->isBridge())
			continue;
		current->matches(frame, match, callInstance, arg);
		if (match.m_Type < JPMatch::_implicit || match.m_IsVarIndirect)
			continue;
		JPMethod::Invocation phase = current->getInvocation(frame, match);
		if (phase == JPMethod::_variable)
			continue;
		int rank = (direct ? 2 : 0) + phase;
		if (rank > best)
			candidates.clear();
		if (rank < best)
			continue;
		best = rank;
		candidates.push_back(current);
	}

	// Java may not take the arguments for the type that a type variable stands
	// for, so the choice is not known.
	for (auto & current : candidates)
	{
		if (current->isErased())
			return false;
	}

	// Of these take the most specific one (JLS 15.12.2.5).
	bool none = arg.size() > 0 && arg[arg.size() - 1] == Py_None;
	for (auto & current : candidates)
	{
		bool specific = true;
		for (auto & other : candidates)
			specific = specific && (current == other || current->isMoreSpecificInvocation(frame, other, none));
		if (!specific)
			continue;
		current->matches(frame, match, callInstance, arg);
		bestMatch.take(match);
		return true;
	}
	return false;
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

JPPyObject JPMethodDispatch::invoke(JPJavaFrame& frame, JPPyObjectVector& args, bool instance)
{
	JP_TRACE_IN("JPMethodDispatch::invoke");
	JPMethodMatch match(frame, args, instance);
	findOverload(frame, match, args, instance, true);
	return match.m_Overload->invoke(frame, match, args, instance);
	JP_TRACE_OUT;
}

JPValue JPMethodDispatch::invokeConstructor(JPJavaFrame& frame, JPPyObjectVector& args)
{
	JP_TRACE_IN("JPMethodDispatch::invokeConstructor");
	JPMethodMatch match(frame, args, false);
	findOverload(frame, match, args, false, true);
	return match.m_Overload->invokeConstructor(frame, match, args);
	JP_TRACE_OUT;
}

bool JPMethodDispatch::matches(JPJavaFrame& frame, JPPyObjectVector& args, bool instance)
{
	JP_TRACE_IN("JPMethodDispatch::invoke");
	JPMethodMatch match(frame, args, instance);
	return findOverload(frame, match, args, instance, false);
	JP_TRACE_OUT;  // GCOVR_EXCL_LINE
}

string JPMethodDispatch::matchReport(JPPyObjectVector& args)
{
	std::stringstream res;
	res << "Match report for method " << m_Name << ", has " << m_Overloads.size() << " overloads." << std::endl;

	for (auto current : m_Overloads)
	{
			res << "  " << current->matchReport(args);
	}
	return res.str();
}

