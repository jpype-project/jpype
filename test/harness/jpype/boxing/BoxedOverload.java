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
package jpype.boxing;

/**
 * Overloads where Java boxes the argument to another class than one of them
 * takes, and calls the other.
 */
public class BoxedOverload
{
  public static class LongNumber
  {
    public static String f(Long a)
    {
      return "Long";
    }

    public static String f(Number a)
    {
      return "Number";
    }
  }

  public static class IntegerObject
  {
    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class FloatObject
  {
    public static String f(Float a)
    {
      return "Float";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class BooleanObject
  {
    public static String f(Boolean a)
    {
      return "Boolean";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class CharacterObject
  {
    public static String f(Character a)
    {
      return "Character";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class Packed
  {
    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(Object... a)
    {
      return "Object...";
    }
  }

  // The second method rounds a large int.
  public static class Two
  {
    public static String f(Long a, int b)
    {
      return "Long, int " + b;
    }

    public static String f(Object a, float b)
    {
      return "Object, float " + b;
    }
  }

  // The last method rounds a large int too.
  public static class Three
  {
    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(Object a)
    {
      return "Object";
    }

    public static String f(double... a)
    {
      return "double... " + a[0];
    }
  }

  public static class AnyTruth<T>
  {
    public String f(Boolean a, T b)
    {
      return "Boolean, T";
    }
  }

  public static class ObjectTruth extends AnyTruth<Comparable>
  {
    public String f(Object a, Boolean b)
    {
      return "Object, Boolean";
    }

    public String f(Object... a)
    {
      return "Object...";
    }

    public String f(Comparable a, Object... b)
    {
      return "Comparable, Object...";
    }
  }

  // The last method makes a boolean of an int.
  public static class Truth extends ObjectTruth
  {
    public String f(Comparable a, Comparable b)
    {
      return "Comparable, Comparable";
    }

    public String f(Boolean a, Comparable b)
    {
      return "Boolean, Comparable";
    }
  }

  public static class Second
  {
    public static String f(Long a, Long b)
    {
      return "Long, Long";
    }

    public static String f(Long a, Object b)
    {
      return "Long, Object";
    }
  }

  // Without the overload with another boxed type, the first method of each of
  // these would take the int as a float, a boolean or a char.
  public static class ToFloat
  {
    public static String f(Float a, int... b)
    {
      return "Float, int...";
    }

    public static String f(Integer a, Long b)
    {
      return "Integer, Long";
    }

    public static String f(Number a, Object b)
    {
      return "Number, Object";
    }
  }

  public static class ToBoolean
  {
    public String f(Boolean a, Object b)
    {
      return "Boolean, Object";
    }

    public String f(Byte a, Long... b)
    {
      return "Byte, Long...";
    }

    public static String f(Object a, Long b)
    {
      return "Object, Long";
    }
  }

  public static class ToChar
  {
    public String f(Character a, Long b)
    {
      return "Character, Long";
    }

    public String f(Long a, Float b)
    {
      return "Long, Float";
    }

    public static String f(Number a, Number b)
    {
      return "Number, Number";
    }
  }

  // Java takes an int for neither of these.
  public static class Neither
  {
    public static String f(Long a, Long b)
    {
      return "Long, Long";
    }

    public static String f(Number a, Long b)
    {
      return "Number, Long";
    }
  }

  public static class Order
  {
    public static String f(Object a, CharSequence b)
    {
      return "Object, CharSequence";
    }

    public static String f(Long a, Object b)
    {
      return "Long, Object";
    }

    public static String f(Object a, Object b)
    {
      return "Object, Object";
    }
  }

  public static class Of<T>
  {
    public String f(T a)
    {
      return "T";
    }
  }

  // Java takes only a String for T here.
  public static class OfString extends Of<String>
  {
    public String f(Long a)
    {
      return "Long";
    }
  }

  public static String javaInt()
  {
    return String.join(" ", LongNumber.f(1), IntegerObject.f(1), FloatObject.f(1),
            BooleanObject.f(1), CharacterObject.f(1), Packed.f(1));
  }

  public static String javaLong()
  {
    return String.join(" ", LongNumber.f(1L << 40), IntegerObject.f(1L << 40), FloatObject.f(1L << 40),
            BooleanObject.f(1L << 40), CharacterObject.f(1L << 40), Packed.f(1L << 40));
  }

  public static String javaShort()
  {
    short a = 1;
    return String.join(" ", LongNumber.f(a), IntegerObject.f(a), FloatObject.f(a),
            BooleanObject.f(a), CharacterObject.f(a), Packed.f(a));
  }

  public static String javaOther()
  {
    return String.join(" ", LongNumber.f(1.5), FloatObject.f(1.5), FloatObject.f(1.5f),
            IntegerObject.f(true), BooleanObject.f(true), CharacterObject.f("a"), CharacterObject.f('a'));
  }
}
