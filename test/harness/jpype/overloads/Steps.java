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
 * Overloads that Java chooses between in three steps (JLS 15.12.2). The
 * methods named java... hold the calls that javac compiled.
 */
public class Steps
{
  public static class Arrays
  {
    public static String f(Object a)
    {
      return "Object";
    }

    public static String f(Object... a)
    {
      return "Object...";
    }
  }

  public static class Char
  {
    public static String f(char a)
    {
      return "char";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class NumberObject
  {
    public static String f(Number a)
    {
      return "Number";
    }

    public static String f(Object a)
    {
      return "Object " + a;
    }
  }

  public static class Boxes
  {
    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(Long a)
    {
      return "Long";
    }
  }

  public static class LongObject
  {
    public static String f(long a)
    {
      return "long";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  public static class IntEquals
  {
    public boolean equals(int a)
    {
      return true;
    }
  }

  public static class Packed
  {
    public static String f(long... a)
    {
      return "long...";
    }

    public static String f(double... a)
    {
      return "double...";
    }
  }

  // Java can not choose between these without an argument.
  public static class PackedNone
  {
    public static String f(Object... a)
    {
      return "Object...";
    }

    public static String f(long... a)
    {
      return "long...";
    }
  }

  public static class BoxWide
  {
    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(long a)
    {
      return "long";
    }
  }

  public static class BoxDouble
  {
    public static String f(Long a)
    {
      return "Long";
    }

    public static String f(double a)
    {
      return "double";
    }
  }

  public static String[] javaSteps()
  {
    int i = 1;
    return new String[]
    {
      Arrays.f(new String[]{"a"}), Arrays.f("a"), Arrays.f("a", "b"),
      Char.f(65), Char.f('a'), Char.f("a"),
      NumberObject.f(true), NumberObject.f(1),
      Boxes.f(1), Boxes.f(1L << 40),
      LongObject.f(i), LongObject.f((short) 1), LongObject.f(1.5),
      String.valueOf(new IntEquals().equals(i)),
      Packed.f(), Packed.f(1), Packed.f(1.5), Packed.f(1, 1.5),
      BoxWide.f(1), BoxWide.f(1L << 40), BoxDouble.f(1), BoxDouble.f(1L << 40),
      String.valueOf(Math.abs(1L << 40)), String.valueOf(Math.max(1, 1L << 40))
    };
  }

  // An array of Python may have other values than one of these types holds.
  public static class Elements
  {
    public static String bytes(byte[] a)
    {
      return "byte[] " + java.util.Arrays.toString(a);
    }

    public static String bytes(int a)
    {
      return "int";
    }

    public static String ints(int... a)
    {
      return "int... " + java.util.Arrays.toString(a);
    }

    public static String ints(int a)
    {
      return "int";
    }

    public static String wide(int... a)
    {
      return "int... " + java.util.Arrays.toString(a);
    }

    public static String wide(long... a)
    {
      return "long... " + java.util.Arrays.toString(a);
    }

    public static String floats(float[] a)
    {
      return "float[] " + java.util.Arrays.toString(a);
    }

    public static String floats(int a)
    {
      return "int";
    }

    public static String reals(float[] a)
    {
      return "float[] " + java.util.Arrays.toString(a);
    }

    public static String reals(double[] a)
    {
      return "double[] " + java.util.Arrays.toString(a);
    }

    public static String boxed(double... a)
    {
      return "double...";
    }

    public static String boxed(Integer a)
    {
      return "Integer";
    }

    public static String alone(byte[] a)
    {
      return "byte[] " + java.util.Arrays.toString(a);
    }
  }

  public abstract static class BridgeBase<T>
  {
    public abstract String f(T a);
  }

  // Java calls f(Comparable) for an Integer, also through its bridge f(Object).
  public static class BridgePacked extends BridgeBase<Comparable>
  {
    public String f(Comparable a)
    {
      return "Comparable " + a;
    }

    public String f(Object... a)
    {
      return "Object...";
    }
  }

  // Java boxes an int to Integer, so it does not call f(Double).
  public abstract static class NumbersBase<T>
  {
    public String f(T a)
    {
      return "T";
    }
  }

  public static class NumbersPacked extends NumbersBase<String>
  {
    public String f(Number... a)
    {
      return "Number... " + java.util.Arrays.toString(a);
    }
  }

  public static class NumbersDouble extends NumbersPacked
  {
    public String f(Double a)
    {
      return "Double " + a;
    }
  }

  // Only the last one of these holds an int of more than 24 or 53 bits.
  public static class Exact
  {
    public static String f(float a)
    {
      return "float " + a;
    }

    public static String f(Integer a)
    {
      return "Integer";
    }

    public static String f(long... a)
    {
      return "long... " + java.util.Arrays.toString(a);
    }

    public static String g(double a)
    {
      return "double " + a;
    }

    public static String g(Integer a)
    {
      return "Integer";
    }

    public static String g(Number... a)
    {
      return "Number... " + java.util.Arrays.toString(a);
    }
  }

  // One that is static and one that is not, which Java chooses by their order.
  public static class OtherKind
  {
    public static String f(Byte a, Object b)
    {
      return "Byte, Object";
    }

    public static String f(int a, Long... b)
    {
      return "int, Long...";
    }

    public String f(int a, float b)
    {
      return "int, float " + b;
    }
  }

  // Java finds none of these for an int, or can not choose.
  public static class NotJava
  {
    public static String range(Short a)
    {
      return "Short";
    }

    public static String range(Float a)
    {
      return "Float " + a;
    }

    public static String fixed(short a)
    {
      return "short";
    }

    public static String fixed(int... a)
    {
      return "int...";
    }

    public static String fixed(Integer... a)
    {
      return "Integer...";
    }

    public static String packed(int a, Object... b)
    {
      return "int, Object...";
    }

    public static String packed(int a, long... b)
    {
      return "int, long...";
    }

    public static String fraction(float a)
    {
      return "float";
    }

    public static String fraction(Object a)
    {
      return "Object";
    }
  }

  // An int[] as the second argument may be a list of Python, which Java does not know.
  public static class WithList
  {
    public static String box(Double a, int[] b)
    {
      return "Double " + a;
    }

    public static String box(Number a, int[] b)
    {
      return "Number " + a;
    }

    public static String real(float a, int[] b)
    {
      return "float " + a;
    }

    public static String real(Number a, int[] b)
    {
      return "Number " + a;
    }
  }

  // One of the arguments is changed by each of two overloads.
  public static class Both
  {
    private static String text(Object a, Object b)
    {
      return a + " " + b;
    }

    public static String number(Number a, float b)
    {
      return "Number, float " + text(a, b);
    }

    public static String number(Double a, float b)
    {
      return "Double, float " + text(a, b);
    }

    public static String many(Number a, float... b)
    {
      return "Number, float... " + text(a, b.length);
    }

    public static String many(Double a, float... b)
    {
      return "Double, float... " + text(a, b.length);
    }

    public static String object(Object a, float b)
    {
      return "Object, float " + text(a, b);
    }

    public static String object(Float a, float b)
    {
      return "Float, float " + text(a, b);
    }

    public static String second(int a, Object b)
    {
      return "int, Object " + text(a, b);
    }

    public static String second(int a, Float b)
    {
      return "int, Float " + text(a, b);
    }

    public static String array(Object a, byte[] b)
    {
      return "Object, byte[] " + text(a, java.util.Arrays.toString(b));
    }

    public static String array(Float a, byte[] b)
    {
      return "Float, byte[] " + text(a, java.util.Arrays.toString(b));
    }

    public static String truth(long a, boolean b)
    {
      return "long, boolean " + text(a, b);
    }

    public String truth(float a, float b)
    {
      return "float, float " + text(a, b);
    }

    public static String three(Object a, long b)
    {
      return "Object, long " + text(a, b);
    }

    public static String three(Float a, long b)
    {
      return "Float, long " + text(a, b);
    }

    public static String three(Number a, float b)
    {
      return "Number, float " + text(a, b);
    }
  }

  // Ints of more than 64 bits.
  public static class Large
  {
    public String f(Long a)
    {
      return "Long";
    }

    public String f(double a)
    {
      return "double " + a;
    }

    public static String g(Long a)
    {
      return "Long";
    }

    public String g(Double a)
    {
      return "Double " + a;
    }
  }

  // The overloads that a size of an int chooses between.
  public static class Sizes
  {
    public static String whole(int a)
    {
      return "int " + a;
    }

    public static String whole(long a)
    {
      return "long " + a;
    }

    public static String whole(double a)
    {
      return "double " + a;
    }

    public static String real(float a)
    {
      return "float";
    }

    public static String real(double a)
    {
      return "double";
    }

    public static String real(Object a)
    {
      return "Object " + a;
    }

    public static String box(Integer a)
    {
      return "Integer " + a;
    }

    public static String box(Long a)
    {
      return "Long " + a;
    }

    public static String box(Object a)
    {
      return "Object " + a;
    }
  }

  public static class Index
  {
    public static String one(long a)
    {
      return "long " + a;
    }

    public static String one(Object a)
    {
      return "Object " + a;
    }

    public static String many(long... a)
    {
      return "long... " + a[0] + " " + a[1];
    }

    public static String many(String... a)
    {
      return "String...";
    }

    public static String real(double a)
    {
      return "double " + a;
    }

    public static String real(String a)
    {
      return "String";
    }
  }

  public static class Values
  {
    public static String chars(char... a)
    {
      return "char...";
    }

    public static String chars(Runnable... a)
    {
      return "Runnable...";
    }

    public static String chars(long... a)
    {
      return "long...";
    }

    public static String number(Number a, Object b)
    {
      return "Number";
    }

    public static String number(Object a, Number b)
    {
      return "Object " + a;
    }

    public static String any(Object a)
    {
      return a.getClass().getName();
    }

    public static String notify(boolean a)
    {
      return "static notify(boolean)";
    }
  }

  // The methods with a variable number of arguments come first.
  public static class NoneFirst
  {
    public static String text(String... a)
    {
      return "String...";
    }

    public static String text(String a)
    {
      return "String";
    }
  }

  public static class Listed
  {
    public static String f(Number a, java.util.Collection<?> b)
    {
      return "Number " + a;
    }

    public static String f(Object a, java.util.Collection<?> b)
    {
      return "Object " + a;
    }
  }

  public static class Rounded
  {
    public static String f(float a)
    {
      return "float " + a;
    }

    public String f(Double a)
    {
      return "Double " + a;
    }

    public String f(Object... a)
    {
      return "Object... " + a[0];
    }
  }

  public static class Target
  {
  }

  public static class Custom
  {
    public static String f(Target a)
    {
      return "Target";
    }

    public static String f(Object a)
    {
      return "Object";
    }
  }

  private static String s(Object[] a)
  {
    return a == null ? "null array" : "array of " + a.length;
  }

  public static class None
  {
    public String same(Object a)
    {
      return "Object";
    }

    public String same(Object... a)
    {
      return "Object... " + s(a);
    }

    public String ints(Object a)
    {
      return "Object";
    }

    public String ints(int[] a)
    {
      return "int[]";
    }

    public String array(Object a)
    {
      return "Object";
    }

    public String array(Object[] a)
    {
      return "Object[] " + s(a);
    }

    public String string(Object a)
    {
      return "Object";
    }

    public String string(String a)
    {
      return "String";
    }

    public String strings(Object a)
    {
      return "Object";
    }

    public String strings(String... a)
    {
      return "String... " + s(a);
    }

    public String alone(Object... a)
    {
      return "Object... " + s(a);
    }

    public String second(int i, Object... a)
    {
      return "int,Object... " + s(a);
    }

    public String packed(Object a)
    {
      return "Object";
    }

    public String packed(int... a)
    {
      return "int... " + (a == null ? "null array" : "array");
    }
  }

  public static class EqualsPacked
  {
    public String equals(Object... a)
    {
      return "equals(Object...) " + s(a);
    }
  }

  public static class EqualsArray
  {
    public String equals(int[] a)
    {
      return "equals(int[])";
    }
  }

  public static String[] javaNone()
  {
    None n = new None();
    return new String[]
    {
      n.same(null), n.ints(null), n.array(null), n.string(null), n.strings(null), n.alone(null), n.second(1, null),
      "" + new EqualsPacked().equals(null), "" + new EqualsArray().equals(null), n.packed(null)
    };
  }

  public static String[] javaNone(Object a)
  {
    None n = new None();
    return new String[]
    {
      n.same(a), n.ints(a), n.array(a), n.string(a), n.strings(a), n.alone(a), n.second(1, a),
      "" + new EqualsPacked().equals(a), "" + new EqualsArray().equals(a), n.packed(a)
    };
  }

  public static String[] javaNoneArray(Object[] a)
  {
    None n = new None();
    return new String[]
    {
      n.same(a), n.ints(a), n.array(a), n.string(a), n.strings(a), n.alone(a), n.second(1, a),
      "" + new EqualsPacked().equals(a), "" + new EqualsArray().equals(a), n.packed(a)
    };
  }

  public static String[] javaNoneString(String a)
  {
    None n = new None();
    return new String[]
    {
      n.same(a), n.ints(a), n.array(a), n.string(a), n.strings(a), n.alone(a), n.second(1, a),
      "" + new EqualsPacked().equals(a), "" + new EqualsArray().equals(a), n.packed(a)
    };
  }

  public static String[] javaNoneInts(int[] a)
  {
    None n = new None();
    return new String[]
    {
      n.same(a), n.ints(a), n.array(a), n.string(a), n.strings(a), n.alone(a), n.second(1, a),
      "" + new EqualsPacked().equals(a), "" + new EqualsArray().equals(a), n.packed(a)
    };
  }
}
