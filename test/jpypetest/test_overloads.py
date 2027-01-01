# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
import _jpype
import jpype
from jpype import JString, java, JArray, JClass, JByte, JShort, JInt, JLong, JFloat, JDouble, JChar, JBoolean, JObject, JProxy
import sys
import time
import types
import common

java = jpype.java


class MyClass:
    def fun1(self):
        pass

    def fun2(self, *a):
        pass

    def fun3(self, a=1):
        pass

    def fun4(self, a):
        pass


def fun1():
    pass


def fun2(*a):
    pass


def fun3(a=1):
    pass


def fun4(a):
    pass


if __name__ == '__main__':
    jpype.startJVM()
    from java.lang import Runnable
    mc = MyClass()
    cb = Runnable @ fun1
    cb = Runnable @ fun2
    cb = Runnable @ fun3
    #cb = Runnable @ fun4
    cb = Runnable @ mc.fun1
    cb = Runnable @ mc.fun2
    cb = Runnable @ mc.fun3
    cb = Runnable @ mc.fun4


class OverloadTestCase(common.JPypeTestCase):
    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.__jp = self.jpype.overloads
        self._aclass = JClass('jpype.overloads.Test1$A')
        self._bclass = JClass('jpype.overloads.Test1$B')
        self._cclass = JClass('jpype.overloads.Test1$C')
        self._a = self._aclass()
        self._b = self._bclass()
        self._c = self._cclass()
        self._i1impl = JClass('jpype.overloads.Test1$I1Impl')()
        self._i2impl = JClass('jpype.overloads.Test1$I2Impl')()
        self._i3impl = JClass('jpype.overloads.Test1$I3Impl')()
        self._i4impl = JClass('jpype.overloads.Test1$I4Impl')()
        self._i5impl = JClass('jpype.overloads.Test1$I5Impl')()
        self._i6impl = JClass('jpype.overloads.Test1$I6Impl')()
        self._i7impl = JClass('jpype.overloads.Test1$I7Impl')()
        self._i8impl = JClass('jpype.overloads.Test1$I8Impl')()

    def testMostSpecificInstanceMethod(self):
        test1 = self.__jp.Test1()
        self.assertEqual('A', test1.testMostSpecific(self._a))
        self.assertEqual('B', test1.testMostSpecific(self._b))
        self.assertEqual('B', test1.testMostSpecific(self._c))
        self.assertEqual('B', test1.testMostSpecific(None))

    def testForceOverloadResolution(self):
        test1 = self.__jp.Test1()
        self.assertEqual('A', test1.testMostSpecific(
            JObject(self._c, self._aclass)))
        self.assertEqual('B', test1.testMostSpecific(
            JObject(self._c, self._bclass)))
        # JObject wrapper forces exact matches
        #self.assertRaisesRegex(TypeError, 'No matching overloads found', test1.testMostSpecific, JObject(self._c, self._cclass))
        self.assertEqual('A', test1.testMostSpecific(
            JObject(self._c, 'jpype.overloads.Test1$A')))
        self.assertEqual('B', test1.testMostSpecific(
            JObject(self._c, 'jpype.overloads.Test1$B')))
        # JObject wrapper forces exact matches
        #self.assertRaisesRegex(TypeError, 'No matching overloads found', test1.testMostSpecific, JObject(self._c, 'jpype.overloads.Test1$C'))

    def testVarArgsCall(self):
        test1 = self.__jp.Test1()
        self.assertEqual('A,B...', test1.testVarArgs(self._a, []))
        self.assertEqual('A,B...', test1.testVarArgs(self._a, None))
        self.assertEqual('A,B...', test1.testVarArgs(self._a, [self._b]))
        self.assertEqual('A,A...', test1.testVarArgs(self._a, [self._a]))
        self.assertEqual('A,B...', test1.testVarArgs(
            self._a, [self._b, self._b]))
        self.assertEqual('B,B...', test1.testVarArgs(
            self._b, [self._b, self._b]))
        self.assertEqual('B,B...', test1.testVarArgs(
            self._c, [self._c, self._b]))
        self.assertEqual('B,B...', test1.testVarArgs(
            self._c, JArray(self._cclass, 1)([self._c, self._c])))
        self.assertEqual('B,B...', test1.testVarArgs(self._c, None))
        self.assertEqual('B,B...', test1.testVarArgs(None, None))

    def testPrimitive(self):
        test1 = self.__jp.Test1()
        intexpectation = 'long'
        # FIXME it is not possible to determine if this is bool/char/byte currently
        #self.assertEqual(intexpectation, test1.testPrimitive(5))
        #self.assertEqual('long', test1.testPrimitive(2**31))
        self.assertEqual('byte', test1.testPrimitive(JByte(5)))
        self.assertEqual('Byte', test1.testPrimitive(java.lang.Byte(5)))
        self.assertEqual('short', test1.testPrimitive(JShort(5)))
        self.assertEqual('Short', test1.testPrimitive(java.lang.Short(5)))
        self.assertEqual('int', test1.testPrimitive(JInt(5)))
        self.assertEqual('Integer', test1.testPrimitive(java.lang.Integer(5)))
        self.assertEqual('long', test1.testPrimitive(JLong(5)))
        self.assertEqual('Long', test1.testPrimitive(java.lang.Long(5)))
        self.assertEqual('float', test1.testPrimitive(JFloat(5)))
        self.assertEqual('Float', test1.testPrimitive(java.lang.Float(5.0)))
        self.assertEqual('double', test1.testPrimitive(JDouble(5)))
        self.assertEqual('Double', test1.testPrimitive(java.lang.Double(5.0)))
        self.assertEqual('boolean', test1.testPrimitive(JBoolean(5)))
        self.assertEqual('Boolean', test1.testPrimitive(java.lang.Boolean(5)))
        self.assertEqual('char', test1.testPrimitive(JChar('5')))
        self.assertEqual('Character', test1.testPrimitive(
            java.lang.Character('5')))

    def testInstanceVsClassMethod(self):
        # this behaviour is different than the one in java, so maybe we should change it?
        test1 = self.__jp.Test1()
        self.assertEqual(
            'static B', self.__jp.Test1.testInstanceVsClass(self._c))
        self.assertEqual('instance A', test1.testInstanceVsClass(self._c))
        # here what would the above resolve to in java
        self.assertEqual(
            'static B', self.__jp.Test1.testJavaInstanceVsClass())

    def testInterfaces1(self):
        test1 = self.__jp.Test1()
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test1.testInterfaces1, self._i4impl)
        self.assertEqual('I2', test1.testInterfaces1(
            JObject(self._i4impl, 'jpype.overloads.Test1$I2')))
        self.assertEqual('I3', test1.testInterfaces1(
            JObject(self._i4impl, 'jpype.overloads.Test1$I3')))

    def testInterfaces2(self):
        test1 = self.__jp.Test1()
        self.assertEqual('I4', test1.testInterfaces2(self._i4impl))
        self.assertEqual('I2', test1.testInterfaces2(
            JObject(self._i4impl, 'jpype.overloads.Test1$I2')))
        self.assertEqual('I3', test1.testInterfaces2(
            JObject(self._i4impl, 'jpype.overloads.Test1$I3')))

    def testInterfaces3(self):
        test1 = self.__jp.Test1()
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test1.testInterfaces3, self._i8impl)
        self.assertEqual('I4', test1.testInterfaces3(self._i6impl))
        self.assertRaisesRegex(
            TypeError, 'No matching overloads found', test1.testInterfaces3, self._i3impl)

    def testInterfaces4(self):
        test1 = self.__jp.Test1()
        self.assertEqual('I8', test1.testInterfaces4(None))
        self.assertEqual('I1', test1.testInterfaces4(self._i1impl))
        self.assertEqual('I2', test1.testInterfaces4(self._i2impl))
        self.assertEqual('I3', test1.testInterfaces4(self._i3impl))
        self.assertEqual('I4', test1.testInterfaces4(self._i4impl))
        self.assertEqual('I5', test1.testInterfaces4(self._i5impl))
        self.assertEqual('I6', test1.testInterfaces4(self._i6impl))
        self.assertEqual('I7', test1.testInterfaces4(self._i7impl))
        self.assertEqual('I8', test1.testInterfaces4(self._i8impl))

    def testClassVsObject(self):
        test1 = self.__jp.Test1()
        self.assertEqual('Object', test1.testClassVsObject(self._i4impl))
        self.assertEqual('Object', test1.testClassVsObject(1))
        self.assertEqual('Class', test1.testClassVsObject(None))
        self.assertEqual('Class', test1.testClassVsObject(
            JClass('jpype.overloads.Test1$I4Impl')))
        self.assertEqual('Class', test1.testClassVsObject(
            JClass('jpype.overloads.Test1$I3')))

    def testStringArray(self):
        test1 = self.__jp.Test1()
        self.assertEqual('Object', test1.testStringArray(self._i4impl))
        self.assertEqual('Object', test1.testStringArray(1))
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test1.testStringArray, None)
        self.assertEqual('String', test1.testStringArray('somestring'))
        self.assertEqual('String[]', test1.testStringArray([]))
        self.assertEqual('String[]', test1.testStringArray(['a', 'b']))
        self.assertEqual('String[]', test1.testStringArray(
            JArray(java.lang.String, 1)(['a', 'b'])))
        self.assertEqual('Object', test1.testStringArray(
            JArray(JInt, 1)([1, 2])))

    def testListVSArray(self):
        test1 = self.__jp.Test1()
        self.assertEqual('String[]', test1.testListVSArray(['a', 'b']))
        self.assertEqual('List<String>', test1.testListVSArray(
            jpype.java.util.Arrays.asList(['a', 'b'])))

    def testDefaultMethods(self):
        try:
            testdefault = JClass('jpype.overloads.Test1$DefaultC')()
        except:
            pass
        else:
            self.assertEqual('B', testdefault.defaultMethod())

    def testFunctionalInterfacesWithDifferentSignatures(self):
        test2 = self.__jp.Test2()
        self.assertEqual('NoArgs', test2.testFunctionalInterfaces(lambda: 'NoArgs'))
        self.assertEqual('SingleArg', test2.testFunctionalInterfaces(lambda a: 'SingleArg'))
        self.assertEqual('TwoArg', test2.testFunctionalInterfaces(lambda a, b: 'TwoArg'))

    def testFunctionalInterfacesWithDefaults(self):
        def my_fun(x, y=None):
            return 'my_fun'

        def my_fun_vargs(x, *vargs):
            return 'my_fun_vargs'

        def my_fun_kwargs(x, **kwargs):
            return 'my_fun_kwargs'

        def my_fun_kw(*, keyword_arg=None):
            return 'my_fun_kw'

        class my_fun_class:
            def __call__(self):
                return 'my_fun_class'

        test2 = self.__jp.Test2()
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test2.testFunctionalInterfaces, my_fun)
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test2.testFunctionalInterfaces, my_fun_vargs)
        self.assertRaisesRegex(
            TypeError, 'Ambiguous overloads found', test2.testFunctionalInterfaces, my_fun_class)
        self.assertEqual('SingleArg', test2.testFunctionalInterfaces(my_fun_kwargs))
        self.assertEqual('NoArgs', test2.testFunctionalInterfaces(my_fun_kw))

    def testRunnable(self):
        Runnable = jpype.JClass("java.lang.Runnable")
        mc = MyClass()
        # These should work
        cb = Runnable @ fun1
        cb = Runnable @ fun2
        cb = Runnable @ fun3
        cb = Runnable @ mc.fun1
        cb = Runnable @ mc.fun2
        cb = Runnable @ mc.fun3
        # These should fail
        with self.assertRaises(TypeError):
            cb = Runnable @ fun4
        with self.assertRaises(TypeError):
            cb = Runnable @ mc.fun4

    def testDerivedStatic(self):
        Boolean = jpype.JClass("java.lang.Boolean")
        Object = jpype.JClass("java.lang.Object")
        DerivedTest = JClass("jpype.overloads.DerivedTest")
        Base = DerivedTest.Base()
        Derived = DerivedTest.Derived()
        self.assertEqual(DerivedTest.testStatic(True, Base), 1)
        self.assertEqual(DerivedTest.testStatic("that", Base), 2)
        self.assertEqual(DerivedTest.testStatic(True, Derived), 1)
        self.assertEqual(DerivedTest.testStatic("that", Derived), 2)
        self.assertEqual(DerivedTest.testStatic(jpype.JBoolean(True), Base), 1)
        self.assertEqual(DerivedTest.testStatic(jpype.JBoolean(True), Derived), 1)
        self.assertEqual(DerivedTest.testStatic(jpype.JObject(True, Boolean), Derived), 2)
        self.assertEqual(DerivedTest.testStatic(jpype.JObject(True, Object), Derived), 2)

    def testDerivedMember(self):
        Boolean = jpype.JClass("java.lang.Boolean")
        Object = jpype.JClass("java.lang.Object")
        DerivedTest = JClass("jpype.overloads.DerivedTest")
        Base = DerivedTest.Base()
        Derived = DerivedTest.Derived()
        obj = DerivedTest()
        self.assertEqual(obj.testMember(True, Base), 3)
        self.assertEqual(obj.testMember("that", Base), 4)
        self.assertEqual(obj.testMember(True, Derived), 3)
        self.assertEqual(obj.testMember("that", Derived), 4)
        self.assertEqual(obj.testMember(jpype.JBoolean(True), Base), 3)
        self.assertEqual(obj.testMember(jpype.JBoolean(True), Derived), 3)
        self.assertEqual(obj.testMember(jpype.JObject(True, Boolean), Derived), 4)
        self.assertEqual(obj.testMember(jpype.JObject(True, Object), Derived), 4)

    def testDerivedSub(self):
        Boolean = jpype.JClass("java.lang.Boolean")
        Object = jpype.JClass("java.lang.Object")
        DerivedTest = JClass("jpype.overloads.DerivedTest")
        Base = DerivedTest.Base()
        Derived = DerivedTest.Derived()
        obj = DerivedTest.Sub()
        self.assertEqual(obj.testMember(True, Base), 3)
        self.assertEqual(obj.testMember("that", Base), 4)
        self.assertEqual(obj.testMember(True, Derived), 3)
        self.assertEqual(obj.testMember("that", Derived), 4)
        self.assertEqual(obj.testMember(jpype.JBoolean(True), Base), 3)
        self.assertEqual(obj.testMember(jpype.JBoolean(True), Derived), 3)
        self.assertEqual(obj.testMember(jpype.JObject(True, Boolean), Derived), 4)
        self.assertEqual(obj.testMember(jpype.JObject(True, Object), Derived), 4)
    def testInterfaceOverload(self):
        """Test issue #844: Overloaded methods across ancestor interfaces"""
        InterfaceOverload = JClass("jpype.overloads.InterfaceOverload")

        # Test that both overloads exist
        obj = InterfaceOverload.BothOverloads()
        obj.doStuff()  # Should not raise TypeError
        obj.doStuff("test")  # Should not raise TypeError

        # Test that correct overload is called
        tracker = InterfaceOverload.CallTracker()
        tracker.doStuff()
        self.assertEqual(tracker.lastCall, "noargs")

        tracker.doStuff("hello")
        self.assertEqual(tracker.lastCall, "string:hello")

    def testFixedVsVarArgs(self):
        """Test that fixed-arity methods are preferred over varargs"""
        test1 = self.__jp.Test1()
        
        # With 2 string arguments, should match fixed method
        # foo(String, String) should be more specific than foo(String, String...)
        self.assertEqual('String,String', test1.testFixedVsVarArgs('a', 'b'))
        
        # With 1 argument, should match varargs (no fixed alternative)
        self.assertEqual('String,String...', test1.testFixedVsVarArgs('a'))
        
        # With 3+ arguments, should match varargs
        self.assertEqual('String,String...', test1.testFixedVsVarArgs('a', 'b', 'c'))

    def testExpandedVsVarArgs(self):
        """Test that fixed methods with more parameters beat varargs"""
        test1 = self.__jp.Test1()
        
        # With 3 arguments, fixed method should win
        self.assertEqual('String,String,String', test1.testExpandedVsVarArgs('a', 'b', 'c'))
        
        # With 1 argument, only varargs matches
        self.assertEqual('String,String...', test1.testExpandedVsVarArgs('a'))
        
        # With 2 arguments, only varargs matches
        self.assertEqual('String,String...', test1.testExpandedVsVarArgs('a', 'b'))
        
        # With 4+ arguments, only varargs matches
        self.assertEqual('String,String...', test1.testExpandedVsVarArgs('a', 'b', 'c', 'd'))

    def testMinimalVsVarArgs(self):
        """Test that fixed method with minimum parameters beats varargs"""
        test1 = self.__jp.Test1()
        
        # With 1 argument, fixed method should win
        self.assertEqual('String', test1.testMinimalVsVarArgs('a'))
        
        # With 2+ arguments, varargs matches
        self.assertEqual('String,String...', test1.testMinimalVsVarArgs('a', 'b'))
        self.assertEqual('String,String...', test1.testMinimalVsVarArgs('a', 'b', 'c'))

    def testVarArgsVsVarArgsSpecificity(self):
        """Test that more specific varargs wins over less specific"""
        test1 = self.__jp.Test1()
        
        # With String arguments, String... should be preferred over Object...
        self.assertEqual('String,String...', test1.testVarArgsVsVarArgs('a', 'b', 'c'))
        self.assertEqual('String,String...', test1.testVarArgsVsVarArgs('a', 'b'))
        self.assertEqual('String,String...', test1.testVarArgsVsVarArgs('a'))

    @common.unittest.skip("diagnostic test (prints)")
    def testDiagnosticVarArgs(self):
        """Diagnostic test to examine method resolution order"""
        test1 = self.__jp.Test1()
        
        print("\n=== Diagnostic: Fixed vs VarArgs ===")
        
        # Test with 2 arguments - the critical case
        try:
            result = test1.testFixedVsVarArgs('a', 'b')
            print(f"testFixedVsVarArgs('a', 'b') -> {result}")
            if result == 'String,String':
                print("✓ PASS: Fixed method correctly chosen")
            else:
                print(f"✗ FAIL: Expected 'String,String' but got '{result}'")
        except Exception as e:
            print(f"✗ ERROR: {e}")
        
        # Test method resolution using reflection if available
        try:
            from org.jpype.manager import MethodResolution # type: ignore
            Test1Class = JClass('jpype.overloads.Test1')
            methods = Test1Class.class_.getDeclaredMethods()
            
            # Find our test methods
            fixed = None
            varargs = None
            for method in methods:
                if method.getName() == 'testFixedVsVarArgs':
                    params = method.getParameterTypes()
                    if len(params) == 2:
                        if method.isVarArgs():
                            varargs = method
                            print(f"\nVarArgs method: {method}")
                            print(f"  Parameters: {[str(p) for p in params]}")
                        else:
                            fixed = method
                            print(f"Fixed method: {method}")
                            print(f"  Parameters: {[str(p) for p in params]}")
            
            if fixed and varargs:
                fixed_more_specific = MethodResolution.isMoreSpecificThan(fixed, varargs)
                varargs_more_specific = MethodResolution.isMoreSpecificThan(varargs, fixed)
                
                print(f"\nSpecificity comparison:")
                print(f"  Fixed more specific than VarArgs? {fixed_more_specific}")
                print(f"  VarArgs more specific than Fixed? {varargs_more_specific}")
                
                if fixed_more_specific and not varargs_more_specific:
                    print("  ✓ Correct: Fixed should be more specific")
                elif varargs_more_specific and not fixed_more_specific:
                    print("  ✗ Wrong: VarArgs should NOT be more specific")
                elif fixed_more_specific and varargs_more_specific:
                    print("  ✗ Wrong: Both are more specific (ambiguous)")
                else:
                    print("  ✗ Wrong: Neither is more specific (incomparable)")
                
                # Test sorting
                methodList = jpype.java.util.ArrayList()
                methodList.add(varargs)
                methodList.add(fixed)
                sorted_list = MethodResolution.sortMethods(methodList)
                
                print(f"\nSorted order (most to least specific):")
                for i, mr in enumerate(sorted_list):
                    method_name = "VarArgs" if mr.executable == varargs else "Fixed"
                    print(f"  {i}: {method_name} - {mr.executable}")
                    print(f"     Children: {len(mr.children)}")
                    
                if sorted_list.get(0).executable == fixed:
                    print("  ✓ Correct: Fixed is first (most specific)")
                else:
                    print("  ✗ Wrong: VarArgs is first (should be Fixed)")
                    
        except Exception as e:
            print(f"\nCould not run reflection test: {e}")
            import traceback
            traceback.print_exc()

        print("=== End Diagnostic ===\n")


class OverloadDispatchCacheTestCase(common.JPypeTestCase):
    """Regression tests for JPMethodDispatch::findOverload's single-slot
    overload cache.

    That cache is keyed only on argument *types* (e.g. "the argument is a
    list"), not content, so a method can be called twice with the same
    argument type where the second call's actual content doesn't convert.
    A first successful call primes the cache; a second (content-invalid)
    call must still raise TypeError, not incorrectly return success with a
    corrupted match -- the cache-hit attempt left bestMatch.m_Overload
    non-null even on failure, fooling the downstream "first match" and "no
    matching overload" checks into thinking a real match had already been
    found.
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Test3 = JClass('jpype.overloads.Test3')

    def testFailureAfterCachedSuccess(self):
        # Prime the single-slot cache with a real, successful match.
        self.assertEqual(self.Test3.sumIntArray(list(range(10))), 45)

        # Same argument type (list), content that can't convert to int[] --
        # must raise cleanly, not corrupt/crash.
        with self.assertRaises(TypeError):
            self.Test3.sumIntArray([1, 2, "notanumber", 4])

        # Dispatch must still work correctly afterward: another failure,
        # and a real success.
        with self.assertRaises(TypeError):
            self.Test3.sumIntArray([1, 2, "notanumber", 4])
        self.assertEqual(self.Test3.sumIntArray(list(range(20))), 190)


class DispatchCacheHierarchyTestCase(common.JPypeTestCase):
    """The overload cache belongs to each class's dispatch.  A method is
    shared by the dispatches of its class and its subclasses, which have
    different candidates, so a match cached by one must not be used by
    another (#1641)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.DC = 'jpype.overloads.DispatchCache$'

    def testStatic(self):
        Base = JClass(self.DC + 'StaticBase')
        Sub = JClass(self.DC + 'StaticSub')
        self.assertEqual(Sub.g("s"), "StaticSub.g(String)")
        self.assertEqual(Sub.g(1), "StaticBase.g(Object)")
        self.assertEqual(Base.g("s"), "StaticBase.g(Object)")
        self.assertEqual(Sub.g("s"), "StaticSub.g(String)")
        self.assertEqual(Base.g("s"), "StaticBase.g(Object)")

    def testMember(self):
        Base = JClass(self.DC + 'MemberBase')
        Sub = JClass(self.DC + 'MemberSub')
        base, sub = Base(), Sub()
        # Bound calls: the receiver's type is part of the argument hash.
        self.assertEqual(sub.f(1), "MemberBase.f(Object)")
        self.assertEqual(base.f("s"), "MemberBase.f(Object)")
        self.assertEqual(sub.f("s"), "MemberSub.f(String)")
        # Called through each class with the same receiver, the arguments
        # hash the same.
        self.assertEqual(Sub.f(sub, 1), "MemberBase.f(Object)")
        self.assertEqual(Base.f(sub, "s"), "MemberBase.f(Object)")
        self.assertEqual(Sub.f(sub, "s"), "MemberSub.f(String)")

    def testThreeLevels(self):
        L1 = JClass(self.DC + 'Level1')
        L2 = JClass(self.DC + 'Level2')
        L3 = JClass(self.DC + 'Level3')
        for cls in (L3, L2, L1):
            cls.h(1)
        self.assertEqual(L1.h("s"), "Level1.h(Object)")
        self.assertEqual(L2.h("s"), "Level2.h(CharSequence)")
        self.assertEqual(L3.h("s"), "Level3.h(String)")
        self.assertEqual(L1.h("s"), "Level1.h(Object)")
        self.assertEqual(L3.h("s"), "Level3.h(String)")
        self.assertEqual(L2.h("s"), "Level2.h(CharSequence)")

    def testInheritedDispatch(self):
        Base = JClass(self.DC + 'StaticBase')
        Inherited = JClass(self.DC + 'Inherited')
        self.assertEqual(Inherited.g(1), "StaticBase.g(Object)")
        self.assertEqual(Base.g("s"), "StaticBase.g(Object)")
        self.assertEqual(Inherited.g("s"), "StaticSub.g(String)")


class DispatchCacheContentsTestCase(common.JPypeTestCase):
    """When the overload chosen depends on an argument's contents (a
    sequence's elements, a string's length, a proxy's interfaces, a
    function's defaults, an instance attribute), it must not come from the
    cache of an earlier call with the same argument types (#1642)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Contents = JClass('jpype.overloads.DispatchCache$Contents')

    def kinds(self):
        import array
        yield "list", [1.5], [1, 2]
        yield "tuple", (1.5,), (1, 2)
        yield "array", array.array('d', [1.5]), array.array('q', [1, 2])
        yield "memoryview", memoryview(array.array('d', [1.5])), memoryview(array.array('q', [1, 2]))
        try:
            import numpy as np
        except ImportError:
            return
        yield "ndarray", np.array([1.5]), np.array([1, 2], dtype=np.int64)

    def testContentsDecide(self):
        for name, floats, ints in self.kinds():
            with self.subTest(kind=name):
                with self.assertRaisesRegex(TypeError, "Ambiguous"):
                    self.Contents.h(ints)
                self.assertEqual(self.Contents.h(floats), "h(double[])")
                with self.assertRaisesRegex(TypeError, "Ambiguous"):
                    self.Contents.h(ints)
                self.assertEqual(self.Contents.h(floats), "h(double[])")

    def checkHistory(self, method, ambiguous, other):
        # A call that is ambiguous on its own stays ambiguous after a call
        # with an argument of the same type that resolves.
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            method(ambiguous)
        method(other)
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            method(ambiguous)

    def callCached(self, method, arg):
        # Call twice. When the build is instrumented, the second call must
        # come from the cache: the fault fires if it resolves its overload.
        # The fault is armed only around that call, so a failure here
        # cannot reach the next one.  Without _jpype.fault it only calls
        # twice and does not check the cache.
        method(arg)
        if not hasattr(_jpype, "fault"):
            return method(arg)
        _jpype.fault("JPMethodDispatch::findOverload::resolve")
        try:
            return method(arg)
        finally:
            _jpype.fault(None)

    def testStringLength(self):
        # A one character string also converts to char.
        self.checkHistory(self.Contents.c, "a", "abc")
        self.assertEqual(self.Contents.c("abc"), "c(Object)")

    def testBytesLength(self):
        # A bytes of length one also converts to char.
        self.checkHistory(self.Contents.c, b"a", b"abc")
        self.assertEqual(self.Contents.c(b"abc"), "c(Object)")

    def testProxyInterfaces(self):
        run = JProxy("java.lang.Runnable", dict={"run": lambda: None})
        both = JProxy(["java.lang.Runnable", "java.util.concurrent.Callable"],
                      dict={"run": lambda: None, "call": lambda: 1})
        self.checkHistory(self.Contents.r, both, run)
        self.assertEqual(self.Contents.r(run), "r(Runnable)")

    def testFunctionDefaults(self):
        import types

        def g(x=None):
            return x
        h = types.FunctionType(g.__code__, globals(), "h", None)
        self.checkHistory(self.Contents.f, g, h)
        self.assertEqual(self.Contents.f(h), "f(Function)")

    def testFunctionArguments(self):
        # Functions are told apart by each thing that decides which interfaces
        # they fit.  Here the two differ only in taking any number of
        # arguments, in how many they take, and in the defaults.
        f = self.Contents.f
        for ambiguous, other in ((lambda *a: a, lambda: 1),
                                 (lambda x=1: x, lambda x, y=1: x),
                                 (lambda x=1: x, lambda x: x),
                                 (lambda x=1, y=1: x, lambda x, y=1: x)):
            self.checkHistory(f, ambiguous, other)

    def testNumberOfDefaultsReplaced(self):
        # One default and two are not the same, for a function and for the
        # function of a bound method.
        f = self.Contents.f

        def g(x, y=1):
            return x

        class Holder:
            def g(self, x, y=1):
                return x
        for function, arg in ((g, g), (Holder.g, Holder().g)):
            self.assertEqual(f(arg), "f(Function)")
            function.__defaults__ = (1, 1)
            with self.assertRaisesRegex(TypeError, "Ambiguous"):
                f(arg)

    def testBoundMethodDefaults(self):
        # The defaults of a bound method's function can change between two
        # calls.
        class Holder:
            def g(self, x=None):
                return x
        bound = Holder().g
        Holder.g.__defaults__ = None
        try:
            self.assertEqual(self.Contents.f(bound), "f(Function)")
            Holder.g.__defaults__ = (None,)
            with self.assertRaisesRegex(TypeError, "Ambiguous"):
                self.Contents.f(bound)
        finally:
            Holder.g.__defaults__ = None

    def testProtocolInstance(self):
        # SupportsPath is a runtime checkable protocol, which checks the
        # instance for __fspath__.
        class Num(float):
            pass
        plain, pathlike = Num(1.0), Num(1.0)
        pathlike.__fspath__ = lambda: "/tmp"
        self.checkHistory(self.Contents.p, pathlike, plain)
        self.assertEqual(self.Contents.p(plain), "p(Number)")

    def testAttributeConversion(self):
        Box = JClass('jpype.overloads.DispatchCache$Box')

        @jpype.JConversion(Box, attribute="as_box")
        def _toBox(jcls, obj):
            return Box()

        class Num(float):
            pass
        plain, boxlike = Num(1.0), Num(1.0)
        boxlike.as_box = True
        self.checkHistory(self.Contents.b, boxlike, plain)
        self.assertEqual(self.Contents.b(plain), "b(Number)")

    def testMetaclassInstanceCheck(self):
        Meta = JClass('jpype.overloads.DispatchCache$Meta')

        class Checks(type):
            def __instancecheck__(cls, obj):
                return getattr(obj, "marked", False)

        class Marked(metaclass=Checks):
            pass

        @jpype.JConversion(Meta, instanceof=Marked)
        def _toMeta(jcls, obj):
            return jcls()

        class Num(float):
            pass
        plain, marked = Num(1.0), Num(1.0)
        marked.marked = True
        self.checkHistory(self.Contents.m, marked, plain)
        self.assertEqual(self.Contents.m(plain), "m(Number)")

    def testWeakProxyForwardsAttributes(self):
        # A weak proxy has no instance dictionary but reads its referent's
        # attributes, so what it matches is not decided by its type.
        # Ordinary str, int and list calls staying cached is pinned by
        # testTypeDecidedStillCached.
        import weakref
        Meta = JClass('jpype.overloads.DispatchCache$Meta')

        class Checks(type):
            def __instancecheck__(cls, obj):
                return getattr(obj, "marked", False)

        class Marked(metaclass=Checks):
            pass

        @jpype.JConversion(Meta, instanceof=Marked)
        def _toMeta(jcls, obj):
            return jcls()

        class Marker:
            def __index__(self):
                return 1

        class Plain:
            def __index__(self):
                return 1
        marked, plain = Marker(), Plain()
        marked.marked = True
        # Both overloads apply to the marked proxy only.
        self.checkHistory(self.Contents.m, weakref.proxy(marked),
                          weakref.proxy(plain))
        self.assertEqual(self.Contents.m(weakref.proxy(plain)), "m(Number)")

    def protocol(self):
        from typing import Protocol, runtime_checkable

        @runtime_checkable
        class HasZ(Protocol):
            z: int
        return HasZ

    def testExactProtocol(self):
        Exact = JClass('jpype.overloads.DispatchCache$Exact')

        @jpype.JConversion(Exact, exact=self.protocol())
        def _toExact(jcls, obj):
            return jcls()

        class Num(float):
            pass
        plain, withz = Num(1.0), Num(1.0)
        withz.z = 1
        self.checkHistory(self.Contents.x, withz, plain)
        self.assertEqual(self.Contents.x(plain), "x(Number)")

    def testExcludedProtocol(self):
        Excluded = JClass('jpype.overloads.DispatchCache$Excluded')

        class Num(float):
            pass

        @jpype.JConversion(Excluded, instanceof=Num, excludes=self.protocol())
        def _toExcluded(jcls, obj):
            return jcls()

        plain, withz = Num(1.0), Num(1.0)
        withz.z = 1
        # Without z both overloads apply; with z only Number does.
        self.checkHistory(self.Contents.e, plain, withz)
        self.assertEqual(self.Contents.e(withz), "e(Number)")

    def testUnusualArguments(self):
        # Arguments whose __class__ raises or is not their real type are
        # hashed by their real type.
        import gc
        import weakref

        class Target:
            pass
        target = Target()
        dead = weakref.proxy(target)
        del target
        gc.collect()
        with self.assertRaises(TypeError):
            JClass("java.lang.String").valueOf(dead)

        class Bad(float):
            @property  # type: ignore[misc]
            def __class__(self):
                raise RuntimeError("no class")
        self.assertEqual(self.callCached(JClass("java.lang.Math").abs,
                                         Bad(-1.5)), 1.5)

    @common.requireInstrumentation
    def testTypeDecidedStillCached(self):
        # The fault fires if the call resolves its overload instead of
        # using the cache.
        String = JClass("java.lang.String")
        run = JProxy("java.lang.Runnable", dict={"run": lambda: None})

        @jpype.JImplements("java.lang.Runnable")
        class Task:
            @jpype.JOverride
            def run(self):
                pass
        builder = JClass("java.lang.StringBuilder")()
        cached = [(String.valueOf, a) for a in ("abc", run, Task())]
        cached += [(builder.append, a) for a in ("a", "abc")]
        cached += [(JClass("java.lang.Math").abs, a) for a in (1, 1.5)]
        # File(File, String) tries the SupportsPath protocol, which a str
        # cannot vary per object.
        cached.append((lambda a: JClass("java.io.File")(a, "b"), "a"))
        for method, arg in cached:
            with self.subTest(arg=arg):
                method(arg)
                _jpype.fault("JPMethodDispatch::findOverload::resolve")
                try:
                    method(arg)
                finally:
                    _jpype.fault(None)
        self.Contents.h([1.5])
        _jpype.fault("JPMethodDispatch::findOverload::resolve")
        try:
            with self.assertRaises(SystemError):
                self.Contents.h([1.5])
        finally:
            _jpype.fault(None)

    def testJavaArrayStillCached(self):
        # Java arrays convert by type, and keep resolving correctly.
        JL = JArray(JLong)
        JD = JArray(JDouble)
        for _ in range(3):
            self.assertEqual(self.callCached(self.Contents.h, JD([1.5])),
                             "h(double[])")
            self.assertEqual(self.callCached(self.Contents.h, JL([1, 2])),
                             "h(long[])")


class DispatchCacheStaleTestCase(common.JPypeTestCase):
    """A cached overload is not reused after something that changes the
    resolution: a conversion added later, a change to the argument's class
    or function, or a new one at the address of one that was freed."""

    def testConversionAddedAfterUse(self):
        # A conversion added later can make another overload the better
        # match.
        from jpype import JConversion

        class Foo:
            pass

        @JConversion('java.lang.Object', instanceof=Foo)
        def _o(jcls, obj):
            return JString('O')
        sb = JClass('java.lang.StringBuilder')()
        sb.append(Foo())

        @JConversion('java.lang.String', instanceof=Foo)
        def _s(jcls, obj):
            return JString('S')
        sb.append(Foo())
        self.assertEqual(sb.toString(), 'OS')

    def testAbcRegisterAfterUse(self):
        # abc.register changes what an argument is an instance of without
        # changing its type, so a conversion for the abstract class applies
        # to the next call.
        import abc
        from jpype import JConversion

        class Abc(abc.ABC):
            pass

        class Foo:
            pass

        @JConversion('java.lang.Object', instanceof=Foo)
        def _o(jcls, obj):
            return JString('O')

        @JConversion('java.lang.String', instanceof=Abc)
        def _s(jcls, obj):
            return JString('S')
        sb = JClass('java.lang.StringBuilder')()
        sb.append(Foo())
        sb.append(Foo())
        Abc.register(Foo)
        sb.append(Foo())
        self.assertEqual(sb.toString(), 'OOS')

    @common.requireInstrumentation
    def testExclusionAddedAfterUse(self):
        # An exclusion added later is seen by the next call, even when it
        # does not concern the overload that was cached.  The fault fires
        # if that call is served from the cache instead of being resolved.
        from jpype import JConversion

        class Foo:
            pass

        class Other:
            pass

        @JConversion('java.lang.Object', instanceof=Foo)
        def _o(jcls, obj):
            return JString('O')

        # StringBuffer, as an exclusion stays registered on its class.  It is
        # made here so the conversion does not resolve a constructor itself.
        buffer = JClass('java.lang.StringBuffer')('S')

        @JConversion('java.lang.StringBuffer', instanceof=Foo)
        def _s(jcls, obj):
            return buffer
        sb = JClass('java.lang.StringBuilder')()
        sb.append(Foo())
        JConversion('java.lang.StringBuffer', excludes=Other)
        _jpype.fault("JPMethodDispatch::findOverload::resolve")
        try:
            with self.assertRaises(SystemError):
                sb.append(Foo())
        finally:
            _jpype.fault(None)
        # An exclusion of the argument's own type changes the result.
        JConversion('java.lang.StringBuffer', excludes=Foo)
        sb.append(Foo())
        self.assertEqual(sb.toString(), 'SO')

    def testTypeGainsIndex(self):
        # A class changed after a call resolves as a fresh class would.
        # The two calls with A are back to back: the cache holds only the
        # last overload chosen.
        Math = JClass('java.lang.Math')

        class B:
            def __float__(self):
                return -5.0

            def __index__(self):
                return -5
        self.assertEqual(repr(Math.abs(B())), '5')

        class A:
            def __float__(self):
                return -5.0
        self.assertEqual(repr(Math.abs(A())), '5.0')
        A.__index__ = lambda self: -5
        self.assertEqual(repr(Math.abs(A())), '5')

    def testTypeWithoutVersionTag(self):
        # From Python 3.13 a class whose metaclass has an mro() gets no
        # version tag, so a change to it does not show and a call with it
        # must not be cached.
        Math = JClass('java.lang.Math')

        class Meta(type):
            def mro(cls):
                return super().mro()

        class A(metaclass=Meta):
            def __float__(self):
                return -5.0
        self.assertEqual(repr(Math.abs(A())), '5.0')
        A.__index__ = lambda self: -5
        self.assertEqual(repr(Math.abs(A())), '5')

    def testInstanceOrStatic(self):
        # A call on an object and one through the class with the object as the
        # first argument have the same arguments, but choose differently.
        Mixed = JClass('jpype.overloads.DispatchCache$Mixed')
        obj = Mixed()
        for _ in range(2):
            self.assertEqual(obj.s("a"), "instance")
            self.assertEqual(Mixed.s(obj, "a"), "static")

    def atFreedAddress(self, use, first, second):
        """Pass an argument to use, free it, and return another one that has
        the address the cache could take for the first.

        first and second return the object whose address counts and the
        argument made of it.  The address given to a new object is up to the
        allocator, so the test is skipped if none of them gets it."""
        import gc
        import weakref
        for _ in range(50):
            # Live neighbours keep the allocator from merging the freed block
            # with a free one next to it, which would move the next object.
            neighbours = [first() for _ in range(10)]
            part, arg = first()
            neighbours += [first() for _ in range(10)]
            use(arg)
            address = id(part)
            ref = weakref.ref(part)
            del part, arg
            gc.collect()
            self.assertIsNone(ref(), "the first object is still alive")
            others = []
            for _ in range(200):
                part, arg = second()
                if id(part) == address:
                    return arg
                others.append((part, arg))
            del part, arg, others, neighbours
        self.skipTest("no new object got the address of a freed one")

    def checkFreedCallable(self, first, second):
        # _matches resolves and caches as a call does, but makes no proxy,
        # which would keep the callable alive until Java collects it.
        f = JClass('jpype.overloads.DispatchCache$Contents').f
        arg = self.atFreedAddress(lambda a: self.assertTrue(f._matches(a)),
                                  first, second)
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            f(arg)

    def testFreedFunction(self):
        # A function is not taken for one whose code had the same address.
        # Any number of arguments fits both overloads, one argument only
        # Function.
        def maker(code):
            def make():
                part = code.replace()
                return part, types.FunctionType(part, {})
            return make
        self.checkFreedCallable(maker((lambda x: x).__code__),
                                maker((lambda *a: a).__code__))

    def testFreedBoundFunction(self):
        # A bound method is not taken for one whose function had the same
        # address.
        def maker(code):
            def make():
                part = types.FunctionType(code, {})
                return part, types.MethodType(part, self)
            return make
        self.checkFreedCallable(maker((lambda self, x: x).__code__),
                                maker((lambda *a: a).__code__))

    def testBoundMethodCodeReplaced(self):
        # The function of a bound method can be given other code.
        f = JClass('jpype.overloads.DispatchCache$Contents').f

        class Holder:
            def g(self, x):
                return x
        bound = Holder().g
        self.assertEqual(f(bound), "f(Function)")
        Holder.g.__code__ = (lambda *a: a).__code__
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            f(bound)
        Holder.g.__code__ = (lambda self: 1).__code__
        self.assertEqual(f(bound), "f(Supplier)")

    def testFreedClass(self):
        # A class is not taken for a freed one that had its address.
        Math = JClass('java.lang.Math')

        def number():
            class A:
                def __float__(self):
                    return -5.0
            return A, A()

        def index():
            class A:
                def __index__(self):
                    return -5

                def __int__(self):
                    return -5
            return A, A()
        arg = self.atFreedAddress(
            lambda a: self.assertEqual(repr(Math.abs(a)), '5.0'), number, index)
        self.assertEqual(repr(Math.abs(arg)), '5')

    def testJavaClassMadeCallable(self):
        # A Java class given __call__ after a call matches a functional
        # interface, as a fresh call would find.
        DC = JClass('jpype.overloads.DispatchCache')
        Plain = JClass('jpype.overloads.DispatchCache$Plain')
        self.assertEqual(DC.take(Plain()), "take(Object)")
        Plain.__call__ = lambda self: 1
        try:
            self.assertEqual(DC.take(Plain()), "take(Supplier)")
        finally:
            del Plain.__call__
        self.assertEqual(DC.take(Plain()), "take(Object)")

    def testAttributeConversionAddedAfterUse(self):
        # Tagged is used by this test only.  A call that tries a conversion
        # by attribute is never cached, so one on a common class such as
        # String would leave the other tests nothing to check.
        from jpype import JConversion
        DC = JClass('jpype.overloads.DispatchCache')

        class Foo:
            tag = 1

        @JConversion('java.lang.Object', instanceof=Foo)
        def _o(jcls, obj):
            return JString('O')
        self.assertEqual(DC.tag(Foo()), "tag(Object)")

        @JConversion(JClass('jpype.overloads.DispatchCache$Tagged'), attribute='tag')
        def _t(jcls, obj):
            return jcls()
        self.assertEqual(DC.tag(Foo()), "tag(Tagged)")

    def testJavaClassCustomizedCallable(self):
        # _customize of a special method drops the cached overloads as
        # setting the attribute does.
        DC = JClass('jpype.overloads.DispatchCache')
        Plain = JClass('jpype.overloads.DispatchCache$Plain')
        self.assertEqual(DC.take(Plain()), "take(Object)")
        Plain._customize('__call__', lambda self: 1)
        try:
            self.assertEqual(DC.take(Plain()), "take(Supplier)")
        finally:
            del Plain.__call__
        self.assertEqual(DC.take(Plain()), "take(Object)")

    def testDeleteMissingSpecialName(self):
        # A failed change raises its own error, even when the name cannot
        # be encoded as UTF-8.
        String = JClass('java.lang.String')
        # The first case passes without the fix (a baseline); the lone
        # surrogate below is the regression check.
        with self.assertRaises(AttributeError):
            del String.__missing__
        with self.assertRaises(AttributeError):
            delattr(String, "__a\ud800bc")

    @common.requireInstrumentation
    def testUnchangedClassesStillCached(self):
        # A user class, an instance call on a Java object, and a function or
        # bound method that takes the same arguments as the one before keep
        # using the cache.
        class A:
            def __float__(self):
                return -5.0
        Math = JClass('java.lang.Math')
        sb = JClass('java.lang.StringBuilder')()
        calls = [(Math.abs, A), (sb.append, lambda: "a"),
                 (sb.append, lambda: JInt(1))]
        f = JClass('jpype.overloads.DispatchCache$Contents').f
        functions = iter([lambda x: 1, lambda y: 2])
        calls.append((f, lambda: next(functions)))
        methods = iter([MyClass().fun4, types.MethodType(lambda s, x: 1, 1)])
        calls.append((f, lambda: next(methods)))
        for method, make in calls:
            method(make())
            _jpype.fault("JPMethodDispatch::findOverload::resolve")
            try:
                method(make())
            finally:
                _jpype.fault(None)


class VarArgsHierarchyTestCase(common.JPypeTestCase):
    """Fixed-arity vs varargs overload specificity across primitives,
    Object, a Parent/Child hierarchy, and an unrelated type.

    testFixedVsVarArgs/testExpandedVsVarArgs/testMinimalVsVarArgs/
    testVarArgsVsVarArgs above only exercise String vs Object; these
    tests add a real class hierarchy (Parent/Child/Unrelated) and
    primitive widening, matching the combinations MethodResolution's
    Case 1-4 varargs logic is meant to handle
    (jpype.overloads.TestVarArgsHierarchy is the Java harness).
    """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self._cls = JClass('jpype.overloads.TestVarArgsHierarchy')
        self._parent = JClass('jpype.overloads.TestVarArgsHierarchy$Parent')
        self._child = JClass('jpype.overloads.TestVarArgsHierarchy$Child')
        self._unrelated = JClass('jpype.overloads.TestVarArgsHierarchy$Unrelated')
        self._object = JClass('java.lang.Object')
        self._obj = self._cls()

    def testCase3FixedBeatsVarArgsSameCount(self):
        # (O,P) vs (O,P...): fixed wins on an exact-count call
        self.assertEqual('fixed(O,P)', self._obj.testFixedParentVsVarArgsParent(
            self._object(), self._parent()))
        self.assertEqual('varargs(O,P...)', self._obj.testFixedParentVsVarArgsParent(
            self._object(), self._parent(), self._parent()))

    def testCase3FixedSubtypeBeatsVarArgs(self):
        # (O,C) vs (O,P...): fixed still wins even though its last param
        # is a strict subtype of the varargs component type
        self.assertEqual('fixed(O,C)', self._obj.testFixedChildVsVarArgsParent(
            self._object(), self._child()))
        self.assertEqual('varargs(O,P...)', self._obj.testFixedChildVsVarArgsParent(
            self._object(), self._parent()))

    def testCase2FixedFewerBeatsVarArgs(self):
        # (O) vs (O,P...): fixed with one fewer param wins on a 1-arg call
        self.assertEqual('fixed(O)', self._obj.testFixedShortVsVarArgsParent(
            self._object()))
        self.assertEqual('varargs(O,P...)', self._obj.testFixedShortVsVarArgsParent(
            self._object(), self._parent()))

    def testCase4FixedOPPBeatsVarArgsOP(self):
        # (O,P,P) vs (O,P...)
        self.assertEqual('fixed(O,P,P)', self._obj.testFixedPPVsVarArgsParent(
            self._object(), self._parent(), self._parent()))
        self.assertEqual('varargs(O,P...)', self._obj.testFixedPPVsVarArgsParent(
            self._object(), self._parent()))

    def testCase4FixedOPCBeatsVarArgsOP(self):
        # (O,P,C) vs (O,P...)
        self.assertEqual('fixed(O,P,C)', self._obj.testFixedPCVsVarArgsParent(
            self._object(), self._parent(), self._child()))

    def testCase4FixedOCCBeatsVarArgsOP(self):
        # (O,C,C) vs (O,P...)
        self.assertEqual('fixed(O,C,C)', self._obj.testFixedCCVsVarArgsParent(
            self._object(), self._child(), self._child()))

    def testCase4LargerGap(self):
        # (O,P,P,P) vs (O,P...): a bigger fixed/varargs slot-count gap
        self.assertEqual('fixed(O,P,P,P)', self._obj.testFixedPPPVsVarArgsParent(
            self._object(), self._parent(), self._parent(), self._parent()))
        self.assertEqual('varargs(O,P...)', self._obj.testFixedPPPVsVarArgsParent(
            self._object(), self._parent()))

    def testBothVarArgsNarrowerComponentWins(self):
        # (O,C...) vs (O,P...): both varargs, narrower component type wins
        self.assertEqual('varargs(O,C...)', self._obj.testVarArgsChildVsVarArgsParent(
            self._object(), self._child()))
        self.assertEqual('varargs(O,P...)', self._obj.testVarArgsChildVsVarArgsParent(
            self._object(), self._parent()))

    def testUnrelatedFallsThroughToObjectVarArgs(self):
        # An unrelated type can't bind the Parent-typed fixed overload,
        # so it must fall through to the generic Object varargs form.
        self.assertEqual('fixed(O,P)', self._obj.testUnrelatedFallsThroughToObject(
            self._object(), self._parent()))
        self.assertEqual('varargs(O,Object...)', self._obj.testUnrelatedFallsThroughToObject(
            self._object(), self._unrelated()))

    def testPrimitiveWideningCase3(self):
        # (O,int) vs (O,long...): int widens to long, fixed still wins
        self.assertEqual('fixed(O,int)', self._obj.testFixedIntVsVarArgsLong(
            self._object(), JInt(5)))

    def testPrimitiveWideningBothVarArgs(self):
        # (O,int...) vs (O,long...): both varargs, narrower primitive wins
        self.assertEqual('varargs(O,int...)', self._obj.testVarArgsIntVsVarArgsLong(
            self._object(), JInt(5)))

    def testPrimitiveWideningCase4(self):
        # (O,int,int) vs (O,long...)
        self.assertEqual('fixed(O,int,int)', self._obj.testFixedIntIntVsVarArgsLong(
            self._object(), JInt(1), JInt(2)))
