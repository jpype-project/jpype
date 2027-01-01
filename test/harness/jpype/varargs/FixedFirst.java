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
package jpype.varargs;

/**
 * Variable arity methods beside others that take the same arguments as they
 * are. Every java... method holds the choice the Java compiler makes for the
 * calls that the test makes from Python.
 */
public class FixedFirst extends FixedFirstBase implements FixedFirstInterface
{
  public final String made;

  public FixedFirst()
  {
    made = "()";
  }

  public FixedFirst(Object a)
  {
    made = "(Object)";
  }

  public FixedFirst(String... a)
  {
    made = "(String...)";
  }

  public static String widen(long a)
  {
    return "long";
  }

  public static String widen(int... a)
  {
    return "int...";
  }

  public static String floating(double a)
  {
    return "double";
  }

  public static String floating(int... a)
  {
    return "int...";
  }

  public static String pair(Object a, Object b)
  {
    return "Object,Object";
  }

  public static String pair(String... a)
  {
    return "String...";
  }

  public static String head(Object a)
  {
    return "Object";
  }

  public static String head(String a, String... b)
  {
    return "String,String...";
  }

  public static String box(int a)
  {
    return "int";
  }

  public static String box(Object... a)
  {
    return "Object...";
  }

  public static String small(byte a)
  {
    return "byte";
  }

  public static String small(Object... a)
  {
    return "Object...";
  }

  public static String letter(char a)
  {
    return "char";
  }

  public static String letter(String... a)
  {
    return "String...";
  }

  // Two methods take an int, the second one only by boxing it.
  public static String phases(long a)
  {
    return "long";
  }

  public static String phases(Object a)
  {
    return "Object";
  }

  public static String phases(int... a)
  {
    return "int...";
  }

  public static String unbox(int a)
  {
    return "int";
  }

  public static String unbox(Integer... a)
  {
    return "Integer...";
  }

  public static String fromChar(int a)
  {
    return "int";
  }

  public static String fromChar(char... a)
  {
    return "char...";
  }

  public static String nullArray(int[] a, long b)
  {
    return "int[],long";
  }

  public static String nullArray(int[] a, int... b)
  {
    return "int[],int...";
  }

  public static String flag(boolean a)
  {
    return "boolean";
  }

  public static String flag(Object... a)
  {
    return "Object...";
  }

  public static String real(float a)
  {
    return "float " + a;
  }

  public static String real(double a)
  {
    return "double " + a;
  }

  public static String real(Object... a)
  {
    return "Object...";
  }

  public static String digits(double a)
  {
    return "double " + a;
  }

  public static String digits(Object... a)
  {
    return "Object... " + a[0];
  }

  public static String floats(float a)
  {
    return "float " + a;
  }

  public static String floats(Object... a)
  {
    return "Object... " + a[0];
  }

  public static String object(Object a)
  {
    return "Object " + a;
  }

  public static String object(double... a)
  {
    return "double... " + a[0];
  }

  // Neither fixed method is the more specific one.
  public static String tie(long a, double b)
  {
    return "long,double";
  }

  public static String tie(double a, long b)
  {
    return "double,long";
  }

  public static String tie(int a, int... b)
  {
    return "int,int...";
  }

  // The array itself is an argument that needs no packing.
  public static String array(Object... a)
  {
    return "Object...";
  }

  public static String array(String[]... a)
  {
    return "String[]...";
  }

  public static String none()
  {
    return "";
  }

  public static String none(int... a)
  {
    return "int...";
  }

  // Declared in part by the superclass and the interface.
  public String inherited(int... a)
  {
    return "int...";
  }

  public String lead(double a, Object... b)
  {
    return "double,Object...";
  }

  public String fromInterface(int... a)
  {
    return "int...";
  }

  // A static method and one of the instance.
  public static String mixed(Object a)
  {
    return "static Object";
  }

  public String mixed(String... a)
  {
    return "String...";
  }

  // In a call on the class only the static method can be meant.
  public String onClass(long a)
  {
    return "long";
  }

  public static String onClass(Object a, int... b)
  {
    return "static Object,int...";
  }

  public static String single(Double a)
  {
    return "Double";
  }

  public static String single(double... a)
  {
    return "double...";
  }

  public static String whole(Integer a)
  {
    return "Integer";
  }

  public String whole(long... a)
  {
    return "long...";
  }

  public static String huge(Number a)
  {
    return "Number";
  }

  public String huge(double... a)
  {
    return "double...";
  }

  public static String flags(double a, int b)
  {
    return "double,int";
  }

  public String flags(boolean a, int... b)
  {
    return "boolean,int...";
  }

  public static String[] javaChoices()
  {
    int i = 5;
    String s = "a";
    FixedFirst o = new FixedFirst();
    return new String[]
    {
      widen(i), widen(i, i), widen(), widen(new int[]{i}),
      floating(i), floating(5), floating(),
      pair(s, s), pair(s, s, s), pair(new String[]{s}),
      head(s), head(s, s), head(null),
      box(i), box(5), box(5000000000L), box(i, i),
      small(5), small((byte) i),
      letter("a"), letter('a'),
      phases(i), unbox(Integer.valueOf(i)), fromChar('a'), nullArray(null, i),
      real(1.5), real(1.5f),
      array(new String[]{s}), array(new String[]{s}, new String[]{s}),
      none(), none(i),
      o.inherited(i), o.inherited(i, i), o.fromInterface(i), o.fromInterface(i, i),
      o.mixed(s), o.mixed(s, s),
      new FixedFirst(s).made, new FixedFirst(s, s).made,
      FixedFirst.onClass(o, i), o.onClass(i),
      single(1.5f), single(1.5), o.whole(5L), o.whole(5), o.whole((short) 5), o.whole((byte) 5), o.huge(5)
    };
  }
}
