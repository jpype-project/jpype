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
#include <Python.h>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include "jpype.h"
#include "jp_tracer.h"

// GCOVR_EXCL_START

#if defined(_MSC_VER) && _MSC_VER<1700

// Welcome to the year 2008!
namespace std
{

class mutex
{
} ;

template <class T> class lock_guard
{
public:

	lock_guard(const T& mutex_type)
	{
	}
} ;
}

#else
#include <mutex>
#include <atomic>
#include <chrono>
#endif

// The indent level and the chain of active tracers belong to the thread that
// created them.  Only the output stream is shared, and it is guarded by
// trace_lock.  thread_local needs Visual Studio 2015 (_MSC_VER 1900); older
// MSVC gets shared state (as before) and tracing multithreaded code is
// unsafe there.  That branch is untested.
#if defined(_MSC_VER) && _MSC_VER<1900
#define JPYPE_TRACE_TLS
#else
#define JPYPE_TRACE_TLS thread_local
#endif

static JPYPE_TRACE_TLS int jpype_traceLevel = 0;
static JPYPE_TRACE_TLS JPypeTracer* jpype_tracer_last = nullptr;

std::mutex trace_lock;

#define JPYPE_TRACING_OUTPUT std::cerr
static int INDENT_WIDTH = 2;
static const char *INDENT =
		"                                                                                ";

static void jpype_indent(std::string& out, int space)
{
	space *= INDENT_WIDTH;
	while (space > 80)
	{
		out += INDENT;
		space -= 80;
	}
	out += &INDENT[80 - space];
}

// Every event is one line with fixed leading fields separated by single
// spaces:
//
//   <thread> <seconds> <depth> <kind> <indent><name> [id=<ptr>] [key=value ...] [msg=<text>]
//
// thread   small per-thread number, assigned in order of first trace output
// seconds  monotonic time, with microseconds
// depth    this thread's current nesting level (the number of open calls)
// kind     E enter, X exit, R error exit, J JNI, P Python object, L lock, N note
// indent   two spaces per level, for reading the call tree
// name     function name (spaces replaced by '_'), never empty
// extras   key=value with no spaces in the value; "msg=" is always last and
//          takes the rest of the line (backslash is written as \\, newline as \n,
//          carriage return as \r)
//
// Writing a line is done with trace_lock held, so lines never interleave.
static const char* jpype_kind_chars = "EXRJPLN";

static std::string jpype_token(const char* s)
{
	std::string out = (s == nullptr || *s == 0) ? "unknown" : s;
	for (size_t i = 0; i < out.size(); ++i)
		if (out[i] == ' ' || out[i] == '\t' || out[i] == '\n' || out[i] == '\r')
			out[i] = '_';
	return out;
}

static std::string jpype_text(const char* s)
{
	std::string out;
	for (; s != nullptr && *s; ++s)
	{
		if (*s == '\\')
			out += "\\\\";
		else if (*s == '\n')
			out += "\\n";
		else if (*s == '\r')
			out += "\\r";
		else
			out += *s;
	}
	return out;
}

// Must be called with trace_lock held.  The whole line is built first and
// written with one insertion.
static void jpype_emit(char kind, int depth, const std::string& name,
		const void* ref, const std::string& extras, const std::string& msg)
{
	if (depth < 0)
		depth = 0;
#if defined(_MSC_VER) && _MSC_VER<1900
	int id = 0;
	double t = 0;
#else
	static std::atomic<int> next_id(1);
	static const std::chrono::steady_clock::time_point start =
			std::chrono::steady_clock::now();
	static thread_local int id = 0;
	if (id == 0)
		id = next_id++;
	double t = std::chrono::duration<double>(
			std::chrono::steady_clock::now() - start).count();
#endif
	std::ostringstream head;
	head << id << ' ' << std::fixed << std::setprecision(6) << t << ' '
			<< depth << ' ' << kind << ' ';
	std::string line = head.str();
	jpype_indent(line, depth);
	line += name;
	if (ref != nullptr)
	{
		std::ostringstream p;
		p << ref;
		line += " id=" + p.str();
	}
	line += extras;
	if (!msg.empty())
		line += " msg=" + msg;
	line += '\n';
	JPYPE_TRACING_OUTPUT << line;
	JPYPE_TRACING_OUTPUT.flush();
}

static std::string jpype_current_name()
{
	if (jpype_tracer_last != nullptr)
		return jpype_token(jpype_tracer_last->name());
	return "unknown";
}

JPypeTracer::JPypeTracer(const char* name, void* reference) : m_Name(name)
{
	m_Error = false;
	m_Last = jpype_tracer_last;
	jpype_tracer_last = this;
	traceIn(name, reference);
}

JPypeTracer::~JPypeTracer()
{
	traceOut(m_Name.c_str(), m_Error ? &m_Message : nullptr);
	jpype_tracer_last = m_Last;
}

void JPypeTracer::traceIn(const char* msg, void* ref)
{
	if (_PyJPModule_trace == 0)
		return;

	if (jpype_traceLevel < 0)
		jpype_traceLevel = 0;

	std::lock_guard<std::mutex> guard(trace_lock);
	jpype_emit('E', jpype_traceLevel, jpype_token(msg), ref, "", "");
	jpype_traceLevel++;
}

void JPypeTracer::traceOut(const char* msg, const string* error)
{
	if (_PyJPModule_trace == 0)
		return;

	std::lock_guard<std::mutex> guard(trace_lock);
	jpype_traceLevel--;
	if (jpype_traceLevel < 0)
		jpype_traceLevel = 0;
	if (error != nullptr)
		jpype_emit('R', jpype_traceLevel, jpype_token(msg), nullptr, "", jpype_text(error->c_str()));
	else
		jpype_emit('X', jpype_traceLevel, jpype_token(msg), nullptr, "", "");
}

void JPypeTracer::traceJavaObject(const char* msg, const void* ref)
{
	if ((_PyJPModule_trace & 4) == 0)
		return;
	std::lock_guard<std::mutex> guard(trace_lock);
	if (ref == (void*) - 1)
	{
		jpype_emit('J', jpype_traceLevel, jpype_token(msg), nullptr, " phase=open", "");
		jpype_traceLevel++;
		return;
	}
	if (ref == (void*) - 2)
	{
		if (jpype_traceLevel > 0)
			jpype_traceLevel--;
		jpype_emit('J', jpype_traceLevel, jpype_token(msg), nullptr, " phase=close", "");
		return;
	}
	jpype_emit('J', jpype_traceLevel, jpype_token(msg), ref, "", "");
}

void JPypeTracer::tracePythonObject(const char* msg, PyObject* ref)
{
	if ((_PyJPModule_trace & 2) == 0)
		return;
	std::string extras;
	if (ref != nullptr)
	{
		std::stringstream str;
		str << " refs=" <<
    #ifndef Py_GIL_DISABLED
        Py_REFCNT(ref)
    #else
        -1
    #endif
        << " type=" << jpype_token(Py_TYPE(ref)->tp_name);
		extras = str.str();
	}
	std::lock_guard<std::mutex> guard(trace_lock);
	jpype_emit('P', jpype_traceLevel, jpype_token(msg), ref, extras, "");
}

void JPypeTracer::trace1(const char* source, const char* msg)
{
	if (_PyJPModule_trace == 0)
		return;

	std::lock_guard<std::mutex> guard(trace_lock);
	std::string text = jpype_text(msg);
	if (source != nullptr)
		text = std::string(source) + ": " + text;
	jpype_emit('N', jpype_traceLevel, jpype_current_name(), nullptr, "", text);
}

void JPypeTracer::trace2(const char* msg1, const char* msg2)
{
	if (_PyJPModule_trace == 0)
		return;

	std::lock_guard<std::mutex> guard(trace_lock);
	jpype_emit('N', jpype_traceLevel, jpype_current_name(), nullptr, "",
			jpype_text(msg1) + " " + jpype_text(msg2));
}

void JPypeTracer::traceLocks(const string& msg, void* ref)
{
	std::lock_guard<std::mutex> guard(trace_lock);
	jpype_emit('L', jpype_traceLevel, jpype_token(msg.c_str()), ref, "", "");
}

// GCOVR_EXCL_STOP
