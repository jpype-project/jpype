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
        test1 = self.__jp.Test1()
        self.assertEqual(
            'static B', self.__jp.Test1.testInstanceVsClass(self._c))
        self.assertEqual('static B', test1.testInstanceVsClass(self._c))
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


class ObjectOverloadsTestCase(common.JPypeTestCase):
    """An interface that overloads a method of java.lang.Object has the
    overload and Object's own method, as its implementations do."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.cls = JClass('jpype.overloads.ObjectOverloads')
        self.Base = JClass('jpype.overloads.ObjectOverloads$Base')
        self.Derived = JClass('jpype.overloads.ObjectOverloads$Derived')
        self.Same = JClass('jpype.overloads.ObjectOverloads$Same')
        self.impl = JClass('jpype.overloads.ObjectOverloads$Impl')()

    def check(self, obj):
        self.assertEqual(obj.toString(1), "Base.toString(int)")
        self.assertEqual(obj.toString(), "impl")
        self.assertEqual(str(obj), "impl")
        self.assertEqual(obj.hashCode(1), 2)
        self.assertEqual(obj.hashCode(), 7)
        self.assertIs(obj.equals("s"), True)
        self.assertIs(obj.equals(java.lang.Object()), False)
        self.assertIs(obj.equals(obj), True)
        self.assertEqual(obj.notify(java.lang.Object()), "Base.notify(Object)")
        self.assertEqual(obj.wait("s"), "Base.wait(String)")
        with self.assertRaises(java.lang.IllegalMonitorStateException):
            obj.notify()

    def testAnonymous(self):
        obj = self.cls.base()
        self.assertIs(type(obj), self.Base)
        self.check(obj)
        self.assertIs(obj.equals(None), True)

    def testCast(self):
        obj = JObject(self.impl, self.Base)
        self.assertIs(type(obj), self.Base)
        self.check(obj)

    def testDerivedInterface(self):
        obj = JObject(self.impl, self.Derived)
        self.assertIs(type(obj), self.Derived)
        self.check(obj)
        self.assertIs(obj.equals(None), True)  # the String one, as in Java
        self.assertEqual(obj.toString("s"), "Derived.toString(String)")

    def testPublicClass(self):
        self.check(self.impl)
        self.assertEqual(self.impl.toString("s"), "Derived.toString(String)")

    def testUnbound(self):
        self.assertEqual(self.Base.toString(self.impl, 1), "Base.toString(int)")
        self.assertIs(self.Base.equals(self.impl, "s"), True)
        # Any object can still be passed to the methods of Object.
        o = java.lang.Object()
        for interface in (self.Base, self.Derived, self.Same):
            self.assertIs(interface.equals(o, o), True)
            self.assertEqual(interface.hashCode(o), o.hashCode())

    def testVariableArity(self):
        """The method of Object goes before one of variable arity."""
        impl = JClass('jpype.overloads.ObjectOverloads$VariableImpl')()
        interface = JClass('jpype.overloads.ObjectOverloads$Variable')
        for obj in (impl, JObject(impl, interface)):
            with self.subTest(cls=type(obj)):
                self.assertEqual(obj.toString(), "impl")
                self.assertEqual(obj.hashCode(), 7)
                with self.assertRaises(java.lang.IllegalMonitorStateException):
                    obj.wait()
                self.assertEqual(obj.toString("s"), "Variable.toString(Object...)")
                self.assertEqual(obj.hashCode(1, 2), -1)
                self.assertEqual(obj.wait("s"), "Variable.wait(String...)")

    def testTypeVariable(self):
        """A method that takes more than in Java because its type variable is
        erased does not hide Object's."""
        i = JClass('java.lang.Integer')(1)
        d = JClass('java.lang.Double')(1.5)
        s = JString("a")
        generic, integer = self.cls.generic(), self.cls.genericInteger()
        calls = [(generic, 'equals', d), (generic, 'equals', i, i), (generic, 'equals', i, i, i),
                 (generic, 'hashCode', i),
                 (integer, 'equals', d), (integer, 'equals', i), (integer, 'equals', s),
                 (integer, 'equals', i, i)]
        expected = list(self.cls.javaGeneric())
        self.assertEqual([getattr(obj, name)(*args) for obj, name, *args in calls], expected)
        self.assertEqual([getattr(type(obj), name)(obj, *args) for obj, name, *args in calls],
                         expected)

    def testNotANumber(self):
        """A Boolean or Character is no Number, so Object's method takes it."""
        impl = JClass('jpype.overloads.ObjectOverloads$OfNumberImpl')()
        interface = JClass('jpype.overloads.ObjectOverloads$OfNumber')
        Number = JClass('java.lang.Number')
        for obj in (impl, JObject(impl, interface)):
            for value in (java.lang.Boolean(True), java.lang.Character('a'), JBoolean(True),
                          JObject(None, java.lang.Boolean)):
                with self.subTest(cls=type(obj), value=type(value)):
                    self.assertIs(obj.equals(value), False)
                    self.assertEqual(Number._canConvertToJava(value), 'none')
            for value in (java.lang.Integer(1), JInt(1), java.lang.Double(1.5)):
                with self.subTest(cls=type(obj), value=type(value)):
                    self.assertEqual(obj.equals(value), "OfNumber.equals(Number)")
        # A list cannot convert them either.
        for value in (java.lang.Boolean(True), java.lang.Character('a')):
            with self.assertRaises(TypeError):
                JArray(Number)([value])

    def testLargeInt(self):
        """An int is not rounded to a double where Object's method is there."""
        impl = JClass('jpype.overloads.ObjectOverloads$OfDoubleImpl')()
        interface = JClass('jpype.overloads.ObjectOverloads$OfDouble')
        for obj in (impl, JObject(impl, interface)):
            for _ in range(2):
                self.assertEqual(obj.equals(1.0), "OfDouble.equals(Double) 1")
                # Java boxes these to an Integer or a Long.
                for value in (1, 2**53, 2**53 + 1):
                    with self.subTest(cls=type(obj), value=value):
                        self.assertIs(obj.equals(value), False)
                with self.assertRaisesRegex(TypeError, "Ambiguous"):
                    obj.equals(2**64 + 1)
        impl = JClass('jpype.overloads.ObjectOverloads$OfDoublesImpl')()
        interface = JClass('jpype.overloads.ObjectOverloads$OfDoubles')
        for obj in (impl, JObject(impl, interface)):
            with self.subTest(cls=type(obj)):
                self.assertIs(obj.equals(2**53 + 1), False)
                with self.assertRaises((TypeError, OverflowError)):
                    obj.equals(2**64 + 1)

    def testLargeIntFloat(self):
        """A float has fewer digits than a double."""
        impl = JClass('jpype.overloads.ObjectOverloads$OfFloatImpl')()
        interface = JClass('jpype.overloads.ObjectOverloads$OfFloat')
        for obj in (impl, JObject(impl, interface)):
            with self.subTest(cls=type(obj)):
                self.assertEqual(obj.equals(JFloat(2**24)), "OfFloat.equals(Float) %d" % 2**24)
                self.assertIs(obj.equals(2**24 + 1), False)

    @common.requireNumpy
    def testLargeIntNumpy(self):
        import numpy as np
        name = 'jpype.overloads.ObjectOverloads$OfDouble'
        obj = JObject(JClass(name + 'Impl')(), JClass(name))
        for _ in range(2):
            self.assertEqual(obj.equals(np.float64(5)), "OfDouble.equals(Double) 5")
            self.assertIs(obj.equals(np.int64(2**53 + 1)), False)
            self.assertIs(obj.equals(np.uint64(2**53 + 1)), False)

    def testLargeIntOwnMethod(self):
        """The same for a class that declares the overload itself."""
        obj = JClass('jpype.overloads.ObjectOverloads$OwnDouble')()
        self.assertIs(obj.equals(2**53 + 1), False)

    def testTypeVariableArray(self):
        """An array goes to Object's method, as it may not be a T[]."""
        name = 'jpype.overloads.ObjectOverloads$'
        obj = JObject(JClass(name + 'OfSpread')(), JClass(name + 'Spread'))
        array = JArray(JObject)(["a", java.lang.Integer(1)])
        a = JString("a")
        for _ in range(2):
            self.assertEqual([obj.equals(array), obj.equals(JObject(a, java.lang.Object)), obj.equals(a, a)],
                             list(self.cls.javaSpread()))
        # A list is no object in Java.
        self.assertEqual(obj.equals(["a", "b"]), "Spread.equals(T...) 2")

    def testNoInfinity(self):
        """A large number goes to the overload that keeps it."""
        hashes = [JObject(JClass(name + 'Impl')(), JClass(name))
                  for name in ('jpype.overloads.ObjectOverloads$Hashes',
                               'jpype.overloads.ObjectOverloads$HashesObject')]
        for _ in range(2):
            self.assertEqual([obj.hashCode(1e300) for obj in hashes], list(self.cls.javaHashes()))
            self.assertEqual(hashes[0].hashCode(1.5), "Hashes.hashCode(Double) 1.5")

    def testNoInfinityBoolean(self):
        """A boolean does not keep a large int."""
        for obj in self.cls.floats():
            for value in (2**200, 10**39):
                with self.subTest(cls=type(obj), value=value):
                    with self.assertRaisesRegex(TypeError, "Ambiguous"):
                        obj.toString(value)
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            self.cls.floatOrDoubleBoolean().toString(1e300, 5)

    def testIndexError(self):
        """An error of __index__ is raised, whenever it happens."""
        class Index:
            def __init__(self, error=None, fail=0):
                self.error = error
                self.fail = fail
                self.calls = 0

            def __index__(self):
                self.calls += 1
                if self.calls == self.fail:
                    raise self.error("index")
                return 5
        name = 'jpype.overloads.ObjectOverloads$OfDouble'
        obj = JObject(JClass(name + 'Impl')(), JClass(name))
        value = Index()
        self.assertIs(obj.equals(value), False)
        self.assertEqual(value.calls, 1)
        for error in (KeyboardInterrupt, ValueError, TypeError):
            with self.subTest(error=error), self.assertRaisesRegex(error, "index"):
                obj.equals(Index(error, 1))

    def testBoxedArray(self):
        """An array goes to the overload if its type is known."""
        name = 'jpype.overloads.ObjectOverloads$OfIntegers'
        obj = JObject(JClass(name + 'Impl')(), JClass(name))
        array = JArray(java.lang.Integer)([1, 2])
        self.assertEqual(obj.equals(array), self.cls.javaIntegers())

    def testDeclaredAgain(self):
        """An interface that overloads nothing keeps Object's methods."""
        obj = JObject(self.impl, self.Same)
        self.assertEqual(obj.toString(), "impl")
        self.assertIs(obj.equals("s"), False)
        self.assertIs(obj.equals(obj), True)
        for interface in (self.Same, java.util.List, java.util.Comparator):
            self.assertEqual(str(interface.equals), "java.lang.Object.equals")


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


class DeclaringTypeTestCase(common.JPypeTestCase):
    """The type that declares an instance method must not take part in the
    choice between overloads; Java compares only their parameters (#1872)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.DT = JClass('jpype.overloads.DeclaringType')
        self.integer = JClass('java.lang.Integer')(1)
        self.long = JClass('java.lang.Long')(1)
        self.double = JClass('java.lang.Double')(1.5)
        self.string = JString("a")
        self.builder = JClass('java.lang.StringBuilder')("a")

    def subCalls(self):
        i, s = self.integer, self.string
        return [('number', i), ('number', s), ('two', self.double, s), ('two', s, s),
                ('text', s), ('text', self.builder), ('text', i),
                ('replaced', s), ('replaced', i), ('fixed', self.long),
                ('box', JShort(1)), ('real', 1.5), ('exact', 1.5), ('packed', 1.5)]

    def testInherited(self):
        obj = self.DT.Sub()
        self.assertEqual([getattr(obj, name)(*args) for name, *args in self.subCalls()],
                         list(self.DT.javaSub()))

    def testOnClass(self):
        # A call on the class makes the same choice.
        Sub = self.DT.Sub
        obj = Sub()
        self.assertEqual([getattr(Sub, name)(obj, *args) for name, *args in self.subCalls()],
                         list(self.DT.javaSub()))

    def testBaseUnchanged(self):
        # The overloads that a subclass adds stay with the subclass.
        sub, base = self.DT.Sub(), self.DT.Base()
        self.assertEqual(sub.number(self.string), "Sub.number(Object)")
        with self.assertRaises(TypeError):
            base.number(self.string)
        with self.assertRaises(TypeError):
            self.DT.Base.number(sub, self.string)
        self.assertEqual(base.replaced(self.string), "Base.replaced(String)")
        self.assertEqual(base.replaced(self.integer), "Base.replaced(Object)")

    def testVariableArity(self):
        obj = self.DT.VariableImpl()
        self.assertEqual(obj.equals(None), False)
        self.assertEqual(obj.equals(obj), True)
        self.assertEqual(obj.equals(JObject()), False)
        self.assertEqual(obj.equals(obj, obj), "Variable.equals(Object...)")

    def testVariableArityArray(self):
        # The array is an exact match, also if the method is inherited.
        obj = self.DT.VariableImpl()
        null = JObject(None, JObject[:])
        self.assertEqual(obj.equals(null), self.DT.javaArray())
        self.assertEqual(self.DT.VariableImpl.equals(obj, null), self.DT.javaArray())
        self.assertEqual(obj.equals(JObject[:]([obj])), "Variable.equals(Object...)")

    def testTypeVariable(self):
        # What a type variable is erased to must not hide another overload.
        obj = self.DT.General()
        self.assertEqual([obj.value(self.long), obj.bridge(self.long),
                          obj.bridge(self.integer)], list(self.DT.javaGeneral()))
        # Java runs General.array(Object).  An error is better than running
        # Generic.array(T[]) with an array it does not take.
        with self.assertRaises(TypeError):
            obj.array(JClass('java.lang.Long')[0])

    def testTypeVariableIsNotObject(self):
        self.assertEqual(self.DT.OpenNumeric().value(self.integer), self.DT.javaOpen())

    def testTypeVariableWithinClass(self):
        obj = self.DT.Within()
        self.assertEqual(obj.value(self.integer), self.DT.javaWithin())
        self.assertEqual(obj.value(self.string), "Within.value(Object)")

    def testConverted(self):
        # A method that takes the argument by a conversion that only JPype has,
        # or in a later phase than Java, does not go before one that Java runs.
        obj = self.DT.Both()
        self.assertEqual([obj.array(JObject[0]), obj.mixed(self.double, JString[0])],
                         list(self.DT.javaBoth()))
        self.assertEqual(obj.number(JInt(1)), "Exact.number(Number)")
        # Java runs these two as well.
        self.assertEqual(obj.character(JChar('a')), "Exact.character(int)")
        self.assertEqual(obj.array(JString[0]), "Exact.array(Object...)")
        self.assertEqual(obj.number(self.long), "Converted.number(Long)")
        self.assertEqual(obj.character(JShort(1)), "Converted.character(short)")
        self.assertEqual(obj.array(self.integer), "Converted.array(Object)")

    def testPythonValue(self):
        # A Python value has the type of the same literal in Java.
        obj = self.DT.ValueSub()
        java = list(self.DT.javaValue())
        self.assertEqual([obj.whole(2**40), obj.boxed(1), obj.letter(JChar('a')), obj.point(1.5),
                          obj.array(JInt[:]([1])), self.DT.ValueObject().truth(True)], java[2:])
        self.assertEqual(obj.flag(True), "ValueObject.flag(Object)")
        self.assertEqual(obj.single(1.5), "ValueObject.single(Object)")
        # The choice for an int depends on its size, so it is not remembered.
        for _ in range(2):
            self.assertEqual(obj.boxed(1), "Value.boxed(Integer)")
            self.assertEqual(obj.boxed(2**40), "ValueObject.boxed(Object)")
            self.assertEqual(obj.whole(1), "ValueObject.whole(Object)")
            # Java has no type for this one, nor for a list.
            with self.assertRaisesRegex(TypeError, "Ambiguous"):
                obj.boxed(2**64)
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            obj.names(['a'])

    @common.requireNumpy
    def testNumpyValue(self):
        # A numpy scalar has the type of its size.
        import numpy as np
        obj = self.DT.ValueSub()
        self.assertEqual([obj.single(np.float32(1.5)), obj.whole(np.int64(1)), obj.whole(np.int64(2**40)),
                          obj.boxed(np.int32(1))], list(self.DT.javaValue())[:4])
        self.assertEqual(obj.flag(np.bool_(True)), "ValueObject.flag(Object)")
        with self.assertRaisesRegex(TypeError, "Ambiguous"):
            obj.boxed(np.array([1]))
        self.assertEqual([obj.single(np.float64(1.5)), obj.whole(np.int32(1)), obj.boxed(np.int64(1)),
                          obj.boxed(np.int64(2**40))],
                         ["ValueObject.%s(Object)" % name for name in ("single", "whole", "boxed", "boxed")])

    def testGeneralMethod(self):
        # Java runs general(Number).  If JPype can not tell it from
        # general(int...) then an error is better than the more general method
        # of the subclass.
        obj = self.DT.PackedObject()
        try:
            self.assertEqual(obj.general(self.integer), "PackedNumber.general(Number)")
        except TypeError:
            pass
        self.assertEqual(obj.general(self.string), "PackedObject.general(Object)")

    def testSubclassConversion(self):
        # Java does not take a char for the short of the subclass.
        self.assertEqual(self.DT.Sub().narrow(JChar('a')), "Base.narrow(int)")

    def testManyOverloads(self):
        obj = self.DT.ManySub()
        jutil = jpype.java.util
        args = [self.builder, self.string, jpype.java.lang.Thread(), jutil.ArrayList(),
                jutil.HashMap(), jutil.Random(), jutil.Date(), jutil.BitSet(),
                jutil.Locale.ROOT, jutil.UUID(1, 1)]
        self.assertEqual([obj.many(arg) for arg in args],
                         ["Many.many(%s)" % JObject(arg).getClass().getSimpleName() for arg in args])
        self.assertEqual(obj.many(self.integer), "ManySub.many(Object)")

    def testStatic(self):
        # In a call on the class the object is an argument of the static method.
        self.assertEqual(self.DT.Static.self(self.DT.StaticSub()), self.DT.javaStatic())
        StaticArray = self.DT.StaticArray
        self.assertEqual(StaticArray.self(StaticArray()), self.DT.javaStaticArray())

    @common.skipOnAndroid("defines a class from class file bytes")
    def testMissingClassInSignature(self):
        name = 'jpype.overloads.MissingType$'
        loader = self.DT.PartialLoader()
        with self.assertRaises(JClass('java.lang.ClassNotFoundException')):
            loader.loadClass(name + 'Absent')
        obj = JClass(name + 'PartialSub', loader=loader)()
        self.assertEqual(obj.list(self.string), "PartialSub.list(Object)")


class StaticTypeTestCase(common.JPypeTestCase):
    """The first overload that fits exactly is not always the one that Java
    runs (#1888)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.ST = JClass('jpype.overloads.StaticType')
        self.integer = JClass('java.lang.Integer')(1)
        self.string = JString("a")

    def testOnObject(self):
        # Java compares a static and an instance method by their parameters.
        obj = self.ST.Mixed()
        self.assertEqual([obj.text(self.string), obj.text(self.integer),
                          obj.general(self.string), obj.general(self.integer),
                          obj.number(JShort(1)), obj.own(), self.ST.MixedSub().own(),
                          obj.inherited(self.string), obj.erased(self.string),
                          obj.spread(JInt(1))],
                         list(self.ST.javaMixed()))
        self.assertEqual(obj.text("a"), "static Mixed.text(CharSequence)")
        self.assertEqual(obj.own(obj), "static Mixed.own(Object...)")

    def testOnClass(self):
        # Java runs the static method in a call on the class.
        First, Second = self.ST.InstanceFirst, self.ST.StaticFirst
        self.assertEqual([First.self(First()), Second.self(Second())],
                         list(self.ST.javaSelf()))
        self.assertEqual([First().self(), Second().self()],
                         ["InstanceFirst.self()", "StaticFirst.self()"])
        self.assertEqual(Second.other(Second()), "static StaticFirst.other(Object)")
        self.assertEqual(Second.other(self.string), "static StaticFirst.other(Object)")
        Numbers = self.ST.Numbers
        self.assertEqual(Numbers.exact(Numbers(), JClass('java.lang.Long')(1)), "static Numbers.exact(Object,long)")
        self.assertEqual(Numbers.none(Numbers()), "Numbers.none(Integer...)")

    def testOnClassAmbiguousInstance(self):
        obj = self.ST.Numbers()
        self.assertEqual(self.ST.Numbers.any(obj, 1, JChar('a')), "static Numbers.any(Object...)")

    def testPythonValue(self):
        obj = self.ST.Value()
        java = list(self.ST.javaValue())
        # Java passes a null array here.  None counts as one object.
        self.assertEqual(java[4], "Value.none(Object...)")
        java[4] = "static Value.none(Object)"
        self.assertEqual([obj.flag(True), java[1], obj.boxed(2**40), java[3], obj.none(None),
                          obj.both(JChar('a'), JChar('a')), obj.chars('a')], java)
        for _ in range(2):
            self.assertEqual(obj.boxed(1), java[3])
            self.assertEqual(obj.boxed(2**40), java[3])
        # Java has no such type, so the instance method goes first.
        self.assertEqual(obj.list([1, 2]), "Value.list(int[])")
        self.assertEqual(obj.sequence([1, 2]), "Value.sequence(Object...)")

    @common.requireNumpy
    def testNumpyValue(self):
        import numpy as np
        obj = self.ST.Value()
        self.assertEqual([obj.flag(np.bool_(True)), obj.single(np.float32(1.5)), obj.boxed(np.int64(2**40)),
                          obj.boxed(np.int64(1))], list(self.ST.javaValue())[:4])
        # An array has the methods of a number, but is none.
        self.assertEqual(obj.flags(np.array([1.5]), 1), "Value.flags(boolean,int...)")
        self.assertEqual(obj.list(np.array([1, 2], dtype=np.int32)), "Value.list(int[])")

    def testVariableArity(self):
        # Java packs arguments only if no method takes them as they are.  The
        # class that declares the method must not matter.
        for cls in (self.ST.Packed, self.ST.PackedSub):
            obj = cls()
            self.assertEqual([obj.text(self.string), obj.integer(JInt(1)), obj.object(JObject()),
                              obj.text(self.string, self.string), obj.integer(JInt(1), JInt(1))],
                             list(self.ST.javaPacked()))
            self.assertEqual(obj.text("a"), "Fixed.text(String)")

    def testVariableArityPythonValue(self):
        # A Python float is exactly a double, and can be too large for a float.
        obj = self.ST.Packed()
        self.assertEqual(obj.large(1.5), "Packed.large(double...)")
        self.assertEqual(obj.large(1e300), "Packed.large(double...)")

    def testCircle(self):
        obj = self.ST.Circle()
        self.assertEqual(obj.order(self.string), "Circle.order(String)")
        self.assertEqual(obj.order(self.string, None), "CircleBase.order(Object,CircleBase...)")


class IntegerRangeTestCase(common.JPypeTestCase):
    """An int does not go to a boxed type that can not hold it."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.cls = JClass('jpype.overloads.IntegerRange')

    def testRange(self):
        # Twice, as the choice for one int is not right for another.
        for _ in range(2):
            values = [self.cls.packed(v) for v in (2, 2**31 - 1, 2**31, -2**31 - 1, 2**40)]
            self.assertEqual(values + [self.cls.object(2**40)], list(self.cls.java()))

    @common.requireNumpy
    def testNumpyRange(self):
        import numpy as np
        for value in (np.int64(2**40), np.uint64(2**40), np.array(2**40)):
            with self.subTest(type=type(value)):
                self.assertEqual(self.cls.packed(value), "long... %d" % 2**40)

    def testOther(self):
        # Without Integer or Byte, Double, Boolean or Character must not be next.
        self.assertEqual(self.cls.whole(2**53 + 1), "Number %d" % (2**53 + 1))
        self.assertEqual(self.cls.other(2**40), "Object %d" % 2**40)
        self.assertEqual(self.cls.small(300), "Object 300")

    def testAfterSmall(self):
        for value, name in ((1, "Integer"), (2**40, "Object"), (1, "Integer")):
            self.assertEqual(self.cls.object(value), "%s %d" % (name, value))

    def testAmbiguous(self):
        # No other method takes the int as it is, so the error names them all.
        for method, value in ((self.cls.rounded, 2**53 + 1), (self.cls.truth, 2**40), (self.cls.letter, 300)):
            with self.subTest(value=value), self.assertRaisesRegex(TypeError, "Ambiguous"):
                method(value)

    def testNotKept(self):
        # An error is better than another value.
        for method, value in ((self.cls.rounded, 2**53 + 1), (self.cls.rounded, 2**64 + 1),
                              (self.cls.truth, 2**40), (self.cls.narrow, 2**40), (self.cls.packed, 2**70)):
            with self.subTest(value=value), self.assertRaises((TypeError, OverflowError)):
                method(value)
        with self.assertRaises(OverflowError):
            self.cls.alone(2**40)

    def testTypeVariable(self):
        # Java calls compareTo(Short) only, and the bridge beside it takes any object.
        with self.assertRaises(OverflowError):
            java.lang.Short(1).compareTo(2**40)


class PhaseTypeTestCase(common.JPypeTestCase):
    """What a variable arity method or a type variable takes must not win over
    the method that Java runs (#1872, #1888)."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.PT = JClass('jpype.overloads.PhaseType')

    def testFloatIsNotRounded(self):
        # Java does not take a double for a float, so it packs the value.
        Real = self.PT.Real
        obj = Real(JFloat(1.5))
        for value in (1e300, 1.5):
            self.assertEqual([obj.value(value), Real.fixed(value), obj.named("a", value),
                              Real(value).made, obj.value(JFloat(1.5))],
                             list(self.PT.javaReal(value)))

    def testJavaCalls(self):
        PT = self.PT
        short, integer = JClass('java.lang.Short')(1), JClass('java.lang.Integer')(1)
        double = JClass('java.lang.Double')(2)
        array = JArray(JObject)([integer])
        self.assertEqual([PT.DoublesImpl().equals(double), PT.Packed().value(integer),
                          PT.Packed().boxed(JInt(1)),
                          PT.SpreadLong().spread(array), PT.SpreadBaseLong().spread(array),
                          PT.SpreadLong().spread(JObject(None, JObject[:])),
                          PT.OpenObject().value(short), PT.LimitedInteger().equals(short),
                          PT.Visible().value(double), PT.Visible().value(integer),
                          PT.Visible().general(JString("a")),
                          PT.Empty.value(), PT.Empty().value()],
                         list(PT.javaCalls()))

    @common.requireNumpy
    def testLargeNumpyInt(self):
        import numpy as np
        obj = self.PT.Digits()
        for value in (np.int64(2**53 + 1), np.uint64(2**53 + 1), np.array(2**53 + 1)):
            with self.subTest(type=type(value)):
                self.assertEqual(obj.value(value), "value(Long) 9007199254740993")
        self.assertEqual(obj.value(np.int64(2**53)), "static value(double)")

    def testIndexError(self):
        """An error of __index__ is raised, whenever it happens."""
        class Index:
            def __init__(self, error=None, fail=0):
                self.error = error
                self.fail = fail
                self.calls = 0

            def __index__(self):
                self.calls += 1
                if self.calls == self.fail:
                    raise self.error("index")
                return 5
        obj = self.PT.Digits()
        value = Index()
        self.assertEqual(obj.value(value), "static value(double)")
        self.assertEqual(value.calls, 1)
        for error in (KeyboardInterrupt, ValueError, TypeError):
            with self.subTest(error=error), self.assertRaisesRegex(error, "index"):
                obj.value(Index(error, 1))

    def testMoreGeneralMethod(self):
        # Java takes the Number.  An error is better than the Object.
        obj = self.PT.GeneralSub()
        short = JClass('java.lang.Short')(1)
        for method in (obj.value, obj.other):
            try:
                self.assertRegex(str(method(short)), "Number")
            except TypeError:
                pass

    def testLargeInt(self):
        # The choice for one int is not used for another.
        obj = self.PT.Large()
        for _ in range(2):
            self.assertEqual(obj.value(2**53 + 1), self.PT.javaLarge(2**53 + 1))
            self.assertEqual(obj.value(2**63), "value(double)")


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


class StepsTestCase(common.JPypeTestCase):
    """Java looks for a method without boxing, then with it, and then with a
    variable number of arguments."""

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.Steps = JClass('jpype.overloads.Steps')

    def testSteps(self):
        S = self.Steps
        Math = java.lang.Math
        # The second time the choice is remembered.
        for _ in range(2):
            self.assertEqual(
                [S.Arrays.f(JString[:](["a"])), S.Arrays.f("a"), S.Arrays.f("a", "b"),
                 S.Char.f(65), S.Char.f(JChar('a')), S.Char.f("a"),
                 S.NumberObject.f(JBoolean(True)), S.NumberObject.f(1),
                 S.Boxes.f(1), S.Boxes.f(2**40),
                 S.LongObject.f(1), S.LongObject.f(JShort(1)), S.LongObject.f(1.5),
                 str(S.IntEquals().equals(1)).lower(),
                 S.Packed.f(), S.Packed.f(1), S.Packed.f(1.5), S.Packed.f(1, 1.5),
                 S.BoxWide.f(1), S.BoxWide.f(2**40), S.BoxDouble.f(1), S.BoxDouble.f(2**40),
                 str(Math.abs(2**40)), str(Math.max(1, 2**40))],
                list(S.javaSteps()))
            self.assertEqual(S.NumberObject.f(True), "Object true")
            self.assertEqual(S.PackedNone.f(), "long...")
            self.assertEqual([S.LongObject.f(JInt(1)), S.Packed.f(JInt(1)), S.Packed.f(JLong(1))],
                             ["long", "long...", "long..."])

    def testRemembered(self):
        """A remembered choice is used only for an int of the same size."""
        sizes = self.Steps.Sizes
        edges = [1, 2**24, 2**24 + 1, 2**31 - 1, 2**31, 2**53, 2**53 + 1, 2**63 - 1, 2**63, 2**64 + 1,
                 -2**31, -2**31 - 1, True]

        def whole(v):
            if v is True:
                return None
            if -2**31 <= v < 2**31:
                return "int %d" % v
            return "long %d" % v if v < 2**63 else None

        def real(v):
            if v is True:
                return "Object true"
            if v == 2**63:
                return None
            if int(numpy32(v)) == v:
                return "float"
            return "double" if int(float(v)) == v else "Object %d" % v if v < 2**63 else None

        def box(v):
            if v is True:
                return "Object true"
            if -2**31 <= v < 2**31:
                return "Integer %d" % v
            return "Long %d" % v if v < 2**63 else None

        def numpy32(v):
            import struct
            return struct.unpack("f", struct.pack("f", v))[0]
        for method, wanted in ((sizes.whole, whole), (sizes.real, real), (sizes.box, box)):
            for a in edges:
                for b in edges:
                    for value in (a, b, a, b, b):
                        answer = wanted(value)
                        if answer is None:
                            # Java has no such int.
                            try:
                                method(value)
                            except (TypeError, OverflowError):
                                pass
                        else:
                            self.assertEqual(method(value), answer, (a, b, value))

    @common.requireInstrumentation
    def testIntIsRemembered(self):
        # The fault fires if the call does not use the remembered choice.
        for method, value in ((java.lang.Math.abs, -1), (self.Steps.Sizes.whole, 2**40),
                              (self.Steps.Boxes.f, 1)):
            with self.subTest(value=value):
                method(value)
                method(value)
                _jpype.fault("JPMethodDispatch::findOverload::resolve")
                try:
                    method(value)
                finally:
                    _jpype.fault(None)

    def testIndexOnce(self):
        """__index__ of an object runs once for a call."""
        class Index:
            calls = 0

            def __init__(self, value):
                self.value = value

            def __index__(self):
                Index.calls += 1
                return self.value
        I = self.Steps.Index
        for method, args, answer in ((I.one, (Index(7),), "long 7"),
                                     (I.many, (Index(7), Index(8)), "long... 7 8"),
                                     (I.real, (Index(7),), "double 7.0")):
            with self.subTest(answer=answer):
                Index.calls = 0
                self.assertEqual(method(*args), answer)
                self.assertEqual(Index.calls, len(args))

    def testBridge(self):
        # The bridge compareTo(Object) must not take what compareTo(T) can not.
        for cls, value in ((java.lang.Byte, 200), (java.lang.Integer, 2**40)):
            with self.subTest(cls=cls), self.assertRaises(OverflowError):
                cls(1).compareTo(value)
        self.assertEqual(java.lang.Float(1).compareTo(2**24 + 1), -1)
        self.assertEqual(java.lang.Boolean(True).compareTo(1), 0)
        # Nor is a later step taken because only the bridge was found.
        self.assertEqual(self.Steps.BridgePacked().f(JInt(1)), "Comparable 1")

    def testConversion(self):
        """A conversion that was added is used although Java has a type."""
        Target = JClass('jpype.overloads.Steps$Target')

        class Text(str):
            pass

        @jpype.JConversion(Target, instanceof=Text)
        def _toTarget(jcls, obj):
            return Target()
        self.assertEqual(self.Steps.Custom.f(Text("a")), "Target")
        self.assertEqual(self.Steps.Custom.f("a"), "Object")

    def testNotChanged(self):
        """An overload that changes the value is the last one."""
        V = self.Steps.Values
        self.assertEqual(V.number(True, 1), "Object true")
        # Java has no type for the list.
        self.assertEqual(self.Steps.Listed.f(True, [1]), "Object true")
        self.assertEqual(self.Steps.Listed.f(1, [1]), "Number 1")
        # float and Double would round this, which Java does.
        self.assertEqual(self.Steps.Rounded().f(2**53 + 1), "Object... %d" % (2**53 + 1))
        # On the class this is no call of Object.notify on an int.
        self.assertEqual(V.notify(1), "static notify(boolean)")

    @common.requireNumpy
    def testNumpyNotChanged(self):
        import numpy as np
        V = self.Steps.Values
        self.assertEqual(V.any(np.bool_(True)), "java.lang.Boolean")
        self.assertEqual(V.number(np.bool_(True), 1), "Object true")
        self.assertEqual(V.chars(np.array([1, 2])), "long...")

    def testBoxOfOtherClass(self):
        # Java boxes none of these to Double.
        f = self.Steps.NumbersDouble().f
        self.assertEqual(f(1), "Number... [1]")
        self.assertEqual(f(JByte(1)), "Number... [1]")
        self.assertEqual(f(JFloat(1.5)), "Number... [1.5]")
        self.assertEqual(f(1.5), "Double 1.5")

    def testExactBeforeRounded(self):
        S = self.Steps
        self.assertEqual(S.Exact.f(2**53 + 1), "long... [%d]" % (2**53 + 1))
        self.assertEqual(S.Exact.g(2**53 + 1), "Number... [%d]" % (2**53 + 1))
        self.assertEqual(S.OtherKind().f(-1, 2**24 + 1), "int, float 1.6777216E7")

    def testWithoutJava(self):
        """Calls that Java would not take, or finds ambiguous."""
        import fractions
        N = self.Steps.NotJava
        # A Short can not hold it.
        self.assertEqual(N.range(70000), "Float 70000.0")
        self.assertEqual(N.range(1), "Short")
        # The last two are equal, so the one that takes the int remains.
        self.assertEqual(N.fixed(1), "short")
        self.assertRaisesRegex(TypeError, "Ambiguous", N.packed, 1)
        # An object with __float__ may have other digits than a double.
        self.assertRaisesRegex(TypeError, "Ambiguous", N.fraction, fractions.Fraction(1, 3))

    def testBesideList(self):
        L = self.Steps.WithList
        self.assertEqual(L.box(1, [1]), "Number 1")
        self.assertEqual(L.real(0.1, [1]), "Number 0.1")

    def testOtherArgumentChanged(self):
        """An argument that is changed anyway does not give up the others."""
        B = self.Steps.Both
        self.assertEqual(B.number(2**53 + 1, 0.1), "Number, float %d 0.1" % (2**53 + 1))
        self.assertEqual(B.object(2**24 + 1, 0.1), "Object, float %d 0.1" % (2**24 + 1))
        self.assertEqual(B.second(True, 2**53 + 1), "int, Object 1 %d" % (2**53 + 1))
        for n in (1, 126, 127, 255, 256, 5000):
            with self.subTest(n=n):
                self.assertEqual(B.many(2**53 + 1, *[.5] * n, .1), "Number, float... %d %d" % (2**53 + 1, n + 1))
        # But an int does not become a boolean for it.
        self.assertRegex(str(B().truth(2**53 + 1, 2**24 + 1)), "^float, float ")

    @common.requireNumpy
    def testOtherArrayChanged(self):
        import numpy as np
        self.assertEqual(self.Steps.Both.array(2**24 + 1, np.array([300])),
                         "Object, byte[] %d [44]" % (2**24 + 1))

    def testAmbiguousNotRounded(self):
        for value in (2**24 + 1, 2**53 + 1):
            for other in (1, True):
                with self.subTest(value=value, other=other), self.assertRaisesRegex(TypeError, "Ambiguous"):
                    self.Steps.Both.three(value, other)

    def testMoreThan64Bits(self):
        """Such an int becomes no float only because that holds its digits."""
        S = self.Steps
        for value in (2**63, 2**64, 10**20, 10**20 + 1, -2**70):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "Ambiguous"):
                    java.lang.StringBuilder().append(value)
                with self.assertRaisesRegex(TypeError, "Ambiguous"):
                    S.Large().f(value)
                # This is the only one that takes it.
                self.assertEqual(S.Large().g(value), "Double " + str(java.lang.Double.toString(float(value))))

    @common.requireNumpy
    def testNumpyBoxOfOtherClass(self):
        import numpy as np
        self.assertEqual(self.Steps.NumbersDouble().f(np.int64(5)), "Number... [5]")

    @common.requireNumpy
    def testArrayValues(self):
        """An overload takes an array if its type holds all values."""
        import array
        import numpy as np
        E = self.Steps.Elements
        big = 2**40
        for value, method, answer in (
                (np.array([3, 65]), E.bytes, "byte[] [3, 65]"),
                (np.array([300, 65]), E.bytes, None),
                (np.array([65, 300], dtype=">i4"), E.bytes, None),
                (np.array([200], dtype="uint8"), E.bytes, None),
                (np.array([3, 300, 4, 300])[::2], E.bytes, "byte[] [3, 4]"),
                (np.array([3, 300, 4, 300])[1::2], E.bytes, None),
                (np.array([3, -4]), E.ints, "int... [3, -4]"),
                (np.array([big, 5]), E.ints, None),
                (np.array([-big, 5]), E.ints, None),
                (np.array([2**63 + 1], dtype="uint64"), E.ints, None),
                (np.array([1.5]), E.ints, None),
                (np.array([big, 5]), E.wide, "long... [%d, 5]" % big),
                (array.array("q", [big]), E.wide, "long... [%d]" % big),
                (np.array([1.5, 2, np.nan]), E.floats, "float[] [1.5, 2.0, NaN]"),
                (np.array([0.1]), E.floats, None),
                (np.array([1, 2]), E.floats, None),
                (np.array([1, 2]), E.boxed, None),
                (np.array([0.1]), E.reals, "double[] [0.1]")):
            with self.subTest(method=method, value=value):
                # The choice for one array is not used for another.
                self.assertEqual(E.bytes(np.array([1])), "byte[] [1]")
                self.assertEqual(E.ints(np.array([1])), "int... [1]")
                if answer is None:
                    self.assertRaises(TypeError, method, value)
                else:
                    self.assertEqual(method(value), answer)
        # One overload alone takes what it did before.
        self.assertEqual(E.alone(np.array([300, 65])), "byte[] [44, 65]")
        self.assertEqual(E.ints(array.array("q", [big])), "int... [0]")

    @common.requireNumpy
    def testArrayOfJavaClasses(self):
        import numpy as np
        IntStream = JClass('java.util.stream.IntStream')
        self.assertEqual(list(IntStream.of(np.array([3, 1])).toArray()), [3, 1])
        self.assertRaises(TypeError, IntStream.of, np.array([2**40, 5]))
        out = java.io.ByteArrayOutputStream()
        out.write(np.array([3, 65]))
        self.assertEqual(bytes(out.toByteArray()), b"\x03A")
        self.assertRaises(TypeError, out.write, np.array([300, 65]))
        self.assertRaises(TypeError, java.lang.String, np.array([300, 65]))

    def noneCalls(self, value):
        none = JClass('jpype.overloads.Steps$None')()
        return [str(f) for f in (
            none.same(value), none.ints(value), none.array(value), none.string(value), none.strings(value),
            none.alone(value), none.second(1, value), self.Steps.EqualsPacked().equals(value),
            self.Steps.EqualsArray().equals(value), none.packed(value))]

    def testNone(self):
        java_ = [str(s) for s in self.Steps.javaNone()]
        # Java passes a null array to these two.  For None f(Object) goes before
        # f(Object...), so that x.equals(None) is the method of Object.
        self.assertEqual([java_[0], java_[7]], ["Object... null array", "equals(Object...) null array"])
        java_[0], java_[7] = "Object", "False"
        self.assertEqual(self.noneCalls(None), java_)
        # Java can not choose here.
        self.assertEqual(self.Steps.NoneFirst.text(None), "String")

    def testNoneCast(self):
        S = self.Steps
        for value, answer in ((JObject @ None, S.javaNone(None)), (JObject(None), S.javaNone(None)),
                              (JObject[:] @ None, S.javaNoneArray(None)),
                              (JObject(None, JObject[:]), S.javaNoneArray(None)),
                              (JString @ None, S.javaNoneString(None)),
                              (JInt[:] @ None, S.javaNoneInts(None))):
            with self.subTest(type=type(value)):
                self.assertEqual(self.noneCalls(value), [str(s).replace("false", "False") for s in answer])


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

    def testIntValue(self):
        # The instance method is the best first, and the static one replaces it.
        obj = JClass('jpype.overloads.DispatchCache$Rounding')()
        self.assertEqual(obj.f(JLong(1), 1), "Long, float")
        try:
            obj.f(JLong(1), 2**24 + 1)
        except (TypeError, OverflowError):
            pass
        self.assertEqual(obj.f(JLong(1), 1), "Long, float")
        self.assertEqual(obj.f(JLong(1), 2**40), "Long, float")

    def testStringLength(self):
        # A one character string also converts to char, but it is a String for
        # Java.
        for value in ("a", "abc", "a"):
            self.assertEqual(self.Contents.c(value), "c(Object)")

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

    def testBoundMethodDefaults(self):
        # A bound method is hashed by its function and that function's
        # defaults, which can change between two calls.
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
