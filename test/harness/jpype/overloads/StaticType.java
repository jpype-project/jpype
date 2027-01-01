/* ****************************************************************************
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
**************************************************************************** */
package jpype.overloads;

/**
 * Static methods beside instance methods, and variable arity beside fixed. The
 * methods that start with "java" make the same calls in Java.
 */
public class StaticType
{
  public interface Inherited
  {
    default String inherited(Object v)
    {
      return "Inherited.inherited(Object)";
    }
  }

  public static class Erased<T>
  {
    public String erased(T v)
    {
      return "Erased.erased(T)";
    }
  }

  // Java takes erased(T), as T is a String.
  public static class Mixed extends Erased<String> implements Inherited
  {
    public static String inherited(CharSequence v)
    {
      return "static Mixed.inherited(CharSequence)";
    }

    public static String erased(Comparable<?> v)
    {
      return "static Mixed.erased(Comparable)";
    }

    public String text(Object v)
    {
      return "Mixed.text(Object)";
    }

    public static String text(CharSequence v)
    {
      return "static Mixed.text(CharSequence)";
    }

    public static String general(Object v)
    {
      return "static Mixed.general(Object)";
    }

    public String general(CharSequence v)
    {
      return "Mixed.general(CharSequence)";
    }

    public String number(Double v)
    {
      return "Mixed.number(Double)";
    }

    public static String number(int v)
    {
      return "static Mixed.number(int)";
    }

    public static String spread(double v)
    {
      return "static Mixed.spread(double)";
    }

    public String spread(Integer... v)
    {
      return "Mixed.spread(Integer...)";
    }

    public String own()
    {
      return "Mixed.own()";
    }

    public static String own(Object... v)
    {
      return "static Mixed.own(Object...)";
    }
  }

  public static class MixedSub extends Mixed
  {
  }

  public static String[] javaMixed()
  {
    Mixed o = new Mixed();
    return new String[]
    {
      o.text("a"), o.text(Integer.valueOf(1)), o.general("a"), o.general(Integer.valueOf(1)),
      o.number((short) 1), o.own(), new MixedSub().own(),
      o.inherited("a"), o.erased("a"), o.spread(1)
    };
  }

  // The same methods, as the order of the declarations must not count.
  public static class InstanceFirst
  {
    public String self()
    {
      return "InstanceFirst.self()";
    }

    public static String self(InstanceFirst v)
    {
      return "static InstanceFirst.self(InstanceFirst)";
    }
  }

  public static class StaticFirst
  {
    public static String self(StaticFirst v)
    {
      return "static StaticFirst.self(StaticFirst)";
    }

    public String self()
    {
      return "StaticFirst.self()";
    }

    public static String other(Object v)
    {
      return "static StaticFirst.other(Object)";
    }

    public String other()
    {
      return "StaticFirst.other()";
    }
  }

  public static String[] javaSelf()
  {
    return new String[]
    {
      InstanceFirst.self(new InstanceFirst()), StaticFirst.self(new StaticFirst())
    };
  }

  public interface Integers
  {
    default String any(Integer... v)
    {
      return "Integers.any(Integer...)";
    }
  }

  public static class Numbers implements Integers
  {
    public String none(Number... v)
    {
      return "Numbers.none(Number...)";
    }

    public String none(Integer... v)
    {
      return "Numbers.none(Integer...)";
    }

    public static String none(int v, int w)
    {
      return "static Numbers.none(int,int)";
    }

    public String exact(Long v)
    {
      return "Numbers.exact(Long)";
    }

    public static String exact(Object v, long w)
    {
      return "static Numbers.exact(Object,long)";
    }

    public String any(Number... v)
    {
      return "Numbers.any(Number...)";
    }

    public static String any(Object... v)
    {
      return "static Numbers.any(Object...)";
    }
  }

  public static class Fixed
  {
    public String text(String v)
    {
      return "Fixed.text(String)";
    }

    public String integer(int v)
    {
      return "Fixed.integer(int)";
    }

    public String object(Object v)
    {
      return "Fixed.object(Object)";
    }

    public String large(float v)
    {
      return "Fixed.large(float)";
    }
  }

  public static class Packed extends Fixed
  {
    public String text(String... v)
    {
      return "Packed.text(String...)";
    }

    public String integer(int... v)
    {
      return "Packed.integer(int...)";
    }

    public String object(Object... v)
    {
      return "Packed.object(Object...)";
    }

    public String large(double... v)
    {
      return "Packed.large(double...)";
    }
  }

  public static class PackedSub extends Packed
  {
  }

  public static String[] javaPacked()
  {
    Packed o = new Packed();
    return new String[]
    {
      o.text("a"), o.integer(1), o.object(new Object()), o.text("a", "a"), o.integer(1, 1)
    };
  }

  // The order for a call on an object and that for a call on the class form a
  // circle here.
  public static class CircleBase
  {
    public String order()
    {
      return "CircleBase.order()";
    }

    public String order(Object v, CircleBase... w)
    {
      return "CircleBase.order(Object,CircleBase...)";
    }
  }

  public static class Circle extends CircleBase
  {
    public String order(String v)
    {
      return "Circle.order(String)";
    }

    public static String order(CircleSub... v)
    {
      return "static Circle.order(CircleSub...)";
    }
  }

  public static class CircleSub extends Circle
  {
  }

  // Each is called with a Python value that has a Java type of its own.
  public static class Value
  {
    public String flag(Object v)
    {
      return "Value.flag(Object)";
    }

    public static String flag(Number v)
    {
      return "static Value.flag(Number)";
    }

    public String single(float v)
    {
      return "Value.single(float)";
    }

    public static String single(Object v)
    {
      return "static Value.single(Object)";
    }

    public String boxed(long v)
    {
      return "Value.boxed(long)";
    }

    public static String boxed(Integer v)
    {
      return "static Value.boxed(Integer)";
    }

    public String none(Object... v)
    {
      return "Value.none(Object...)";
    }

    public static String none(Object v)
    {
      return "static Value.none(Object)";
    }

    public String list(int[] v)
    {
      return "Value.list(int[])";
    }

    public static String list(java.util.Collection<Object> v)
    {
      return "static Value.list(Collection)";
    }

    public String sequence(Object... v)
    {
      return "Value.sequence(Object...)";
    }

    public static String sequence(java.util.Collection<Object> v)
    {
      return "static Value.sequence(Collection)";
    }

    public String chars(Object... v)
    {
      return "Value.chars(Object...)";
    }

    public static String chars(char[] v)
    {
      return "static Value.chars(char[])";
    }

    public String flags(boolean v, int... w)
    {
      return "Value.flags(boolean,int...)";
    }

    public static String flags(double v, int w)
    {
      return "static Value.flags(double,int)";
    }

    public static String both(long v, Long w)
    {
      return "static Value.both(long,Long)";
    }

    public static String both(double v, short w)
    {
      return "static Value.both(double,short)";
    }

    public String both(double... v)
    {
      return "Value.both(double...)";
    }
  }

  public static String[] javaValue()
  {
    Value o = new Value();
    return new String[]
    {
      o.flag(true), o.single(1.5f), o.boxed(1L << 40), o.boxed(1L), o.none(null), o.both('a', 'a'), o.chars("a")
    };
  }
}
