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
 * Interfaces that overload methods of java.lang.Object. Every interface has
 * Object's methods too, though reflection does not list them.
 */
public class ObjectOverloads
{
  public interface Base
  {
    default String toString(int x)
    {
      return "Base.toString(int)";
    }

    default int hashCode(int seed)
    {
      return seed + 1;
    }

    default boolean equals(String s)
    {
      return true;
    }

    default String notify(Object event)
    {
      return "Base.notify(Object)";
    }

    default String wait(String s)
    {
      return "Base.wait(String)";
    }
  }

  // Overloads one more, and declares a method of Object again.
  public interface Derived extends Base
  {
    default String toString(String s)
    {
      return "Derived.toString(String)";
    }

    @Override
    boolean equals(Object o);
  }

  // Only declares methods of Object again.
  public interface Same
  {
    @Override
    boolean equals(Object o);

    @Override
    String toString();
  }

  // Java calls these only if no method takes the arguments as they are.
  public interface Variable
  {
    default String toString(Object... x)
    {
      return "Variable.toString(Object...)";
    }

    default int hashCode(int... x)
    {
      return -1;
    }

    default String wait(String... x)
    {
      return "Variable.wait(String...)";
    }
  }

  public static class VariableImpl implements Variable
  {
    @Override
    public int hashCode()
    {
      return 7;
    }

    @Override
    public String toString()
    {
      return "impl";
    }
  }

  public static class Impl implements Derived, Same
  {
    @Override
    public boolean equals(Object o)
    {
      return o == this;
    }

    @Override
    public int hashCode()
    {
      return 7;
    }

    @Override
    public String toString()
    {
      return "impl";
    }
  }

  public interface OfNumber
  {
    default String equals(Number a)
    {
      return "OfNumber.equals(Number)";
    }
  }

  public interface OfDouble
  {
    default String equals(Double a)
    {
      return "OfDouble.equals(Double) " + a.longValue();
    }
  }

  public static class OfDoubleImpl implements OfDouble
  {
  }

  public interface OfDoubles
  {
    default String equals(double... a)
    {
      return "OfDoubles.equals(double...)";
    }
  }

  public static class OfDoublesImpl implements OfDoubles
  {
  }

  public interface OfFloat
  {
    default String equals(Float a)
    {
      return "OfFloat.equals(Float) " + a.longValue();
    }
  }

  public static class OfFloatImpl implements OfFloat
  {
  }

  // A class that overloads equals itself.
  public static class OwnDouble
  {
    public String equals(Double a)
    {
      return "OwnDouble.equals(Double) " + a.longValue();
    }
  }

  // Java takes only a String[] for T... in OfSpread.
  public interface Spread<T>
  {
    @SuppressWarnings("unchecked")
    default String equals(T... a)
    {
      return "Spread.equals(T...) " + a.length;
    }
  }

  public static class OfSpread implements Spread<String>
  {
  }

  public static Object[] javaSpread()
  {
    Spread<String> s = new OfSpread();
    return new Object[]
    {
      s.equals(new Object[]{"a", 1}), s.equals((Object) "a"), s.equals("a", "b")
    };
  }

  public interface Hashes
  {
    default String hashCode(float a)
    {
      return "Hashes.hashCode(float) " + a;
    }

    default String hashCode(Double a)
    {
      return "Hashes.hashCode(Double) " + a;
    }
  }

  public interface HashesObject
  {
    default String hashCode(float a)
    {
      return "HashesObject.hashCode(float) " + a;
    }

    default String hashCode(Object a)
    {
      return "HashesObject.hashCode(Object) " + a;
    }
  }

  public static class HashesImpl implements Hashes
  {
  }

  public static class HashesObjectImpl implements HashesObject
  {
  }

  public static String[] javaHashes()
  {
    return new String[]
    {
      ((Hashes) new HashesImpl()).hashCode(1e300), ((HashesObject) new HashesObjectImpl()).hashCode(1e300)
    };
  }

  public interface FloatOrBoolean
  {
    default String toString(float a)
    {
      return "float " + a;
    }

    default String toString(boolean a)
    {
      return "boolean " + a;
    }
  }

  public interface FloatOrBoxed
  {
    default String toString(float a)
    {
      return "float " + a;
    }

    default String toString(Boolean a)
    {
      return "Boolean " + a;
    }
  }

  public interface FloatOrBooleans
  {
    default String toString(float a)
    {
      return "float " + a;
    }

    default String toString(boolean... a)
    {
      return "boolean... " + a[0];
    }
  }

  public interface FloatOrDoubleBoolean
  {
    default String toString(float a, long b)
    {
      return "float, long";
    }

    default String toString(Double a, boolean b)
    {
      return "Double, boolean " + b;
    }
  }

  public static Object[] floats()
  {
    return new Object[]
    {
      new FloatOrBoolean() {}, new FloatOrBoxed() {}, new FloatOrBooleans() {}
    };
  }

  public static Object floatOrDoubleBoolean()
  {
    return new FloatOrDoubleBoolean() {};
  }

  public interface OfIntegers
  {
    default String equals(Integer... a)
    {
      return "OfIntegers.equals(Integer...) " + a.length;
    }
  }

  public static class OfIntegersImpl implements OfIntegers
  {
  }

  public static Object javaIntegers()
  {
    return ((OfIntegers) new OfIntegersImpl()).equals(new Integer[]{1, 2});
  }

  public static class OfNumberImpl implements OfNumber
  {
  }

  // In the class file the parameters are Numbers.
  public interface Generic<T extends Number>
  {
    default String equals(T a)
    {
      return "Generic.equals(T)";
    }

    default String equals(T a, T b)
    {
      return "Generic.equals(T,T)";
    }

    @SuppressWarnings("unchecked")
    default String equals(T... a)
    {
      return "Generic.equals(T...)";
    }

    default String hashCode(T a)
    {
      return "Generic.hashCode(T)";
    }
  }

  // The compiler adds equals(Number), which casts to an Integer.
  public interface GenericInteger extends Generic<Integer>
  {
    @Override
    default String equals(Integer a)
    {
      return "GenericInteger.equals(Integer)";
    }

    default String equals(String a)
    {
      return "GenericInteger.equals(String)";
    }
  }

  public static Generic<Integer> generic()
  {
    return new Generic<Integer>()
    {
    };
  }

  public static GenericInteger genericInteger()
  {
    return new GenericInteger()
    {
    };
  }

  public static Object[] javaGeneric()
  {
    Double d = 1.5;
    return new Object[]
    {
      generic().equals(d), generic().equals(1, 1), generic().equals(1, 1, 1),
      generic().hashCode(1),
      genericInteger().equals(d), genericInteger().equals(1),
      genericInteger().equals("a"), genericInteger().equals(1, 1)
    };
  }

  public static Base base()
  {
    return new Base()
    {
      @Override
      public int hashCode()
      {
        return 7;
      }

      @Override
      public String toString()
      {
        return "impl";
      }
    };
  }
}
