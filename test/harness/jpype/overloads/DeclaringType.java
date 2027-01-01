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

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

/**
 * Overloads of instance methods that different types declare. Java compares
 * only their parameters. The methods that start with "java" make the same
 * calls in Java.
 */
public class DeclaringType
{
  public static class Base
  {
    public String number(Number v)
    {
      return "Base.number(Number)";
    }

    public String two(Number a, CharSequence b)
    {
      return "Base.two(Number,CharSequence)";
    }

    public Object replaced(String v)
    {
      return "Base.replaced(String)";
    }

    public Object replaced(Object v)
    {
      return "Base.replaced(Object)";
    }

    public String fixed(Object v)
    {
      return "Base.fixed(Object)";
    }

    public String box(int v)
    {
      return "Base.box(int)";
    }

    public String real(float v)
    {
      return "Base.real(float)";
    }

    public String exact(double v)
    {
      return "Base.exact(double)";
    }

    public String packed(float v)
    {
      return "Base.packed(float)";
    }

    public String narrow(int v)
    {
      return "Base.narrow(int)";
    }
  }

  public interface Text
  {
    default String text(String v)
    {
      return "Text.text(String)";
    }

    default String fixed(long... v)
    {
      return "Text.fixed(long...)";
    }
  }

  public interface MoreText extends Text
  {
    default String text(CharSequence v)
    {
      return "MoreText.text(CharSequence)";
    }
  }

  public static class Middle extends Base implements MoreText
  {
    // Overrides the general one of two, with a narrower return type.
    @Override
    public String replaced(Object v)
    {
      return "Middle.replaced(Object)";
    }

    public String packed(double... v)
    {
      return "Middle.packed(double...)";
    }
  }

  public static class Sub extends Middle
  {
    public String number(Object v)
    {
      return "Sub.number(Object)";
    }

    public String two(Object a, Object b)
    {
      return "Sub.two(Object,Object)";
    }

    public String text(Object v)
    {
      return "Sub.text(Object)";
    }

    public String box(Integer v)
    {
      return "Sub.box(Integer)";
    }

    public String real(Double v)
    {
      return "Sub.real(Double)";
    }

    public String exact(float v)
    {
      return "Sub.exact(float)";
    }

    public String narrow(short v)
    {
      return "Sub.narrow(short)";
    }
  }

  public static String[] javaSub()
  {
    Sub o = new Sub();
    return new String[]
    {
      o.number(Integer.valueOf(1)), o.number("a"), o.two(1.5, "a"), o.two("a", "a"),
      o.text("a"), o.text(new StringBuilder("a")), o.text(Integer.valueOf(1)),
      (String) o.replaced("a"), o.replaced(Integer.valueOf(1)), o.fixed(Long.valueOf(1)),
      o.box((short) 1), o.real(1.5), o.exact(1.5), o.packed(1.5)
    };
  }

  public interface Variable
  {
    default String equals(Object... v)
    {
      return "Variable.equals(Object...)";
    }
  }

  public static class VariableImpl implements Variable
  {
  }

  public static String javaArray()
  {
    return new VariableImpl().equals((Object[]) null);
  }

  // A parameter of the type variable is a Number in the class file, but Java
  // takes only an Integer for a Bound.
  public static class Generic<T extends Number>
  {
    public String value(T v)
    {
      return "Generic.value(T)";
    }

    public String bridge(T v)
    {
      return "Generic.bridge(T)";
    }

    public String array(T[] v)
    {
      return "Generic.array(T[])";
    }
  }

  public static class Bound extends Generic<Integer>
  {
    @Override
    public String bridge(Integer v)
    {
      return "Bound.bridge(Integer)";
    }
  }

  public static class General extends Bound
  {
    public String value(Object v)
    {
      return "General.value(Object)";
    }

    public String bridge(Object v)
    {
      return "General.bridge(Object)";
    }

    public String array(Object v)
    {
      return "General.array(Object)";
    }
  }

  public static String[] javaGeneral()
  {
    General o = new General();
    return new String[]
    {
      o.value(Long.valueOf(1)), o.bridge(Long.valueOf(1)), o.bridge(Integer.valueOf(1))
    };
  }

  // Here the parameter is an Object in the class file, and an Integer in Java.
  public static class Open<T>
  {
    public String value(T v)
    {
      return "Open.value(T)";
    }
  }

  public interface Numeric
  {
    default String value(Number v)
    {
      return "Numeric.value(Number)";
    }
  }

  public static class OpenNumeric extends Open<Integer> implements Numeric
  {
  }

  public static String javaOpen()
  {
    return new OpenNumeric().value(Integer.valueOf(1));
  }

  // Here both are in one class, and Java takes the one with the variable.
  public static class Within<T extends Number>
  {
    public String value(T v)
    {
      return "Within.value(T)";
    }

    public String value(Object v)
    {
      return "Within.value(Object)";
    }
  }

  public static String javaWithin()
  {
    return new Within<Integer>().value(Integer.valueOf(1));
  }

  public static class Instance
  {
    public String self()
    {
      return "Instance.self()";
    }
  }

  public static class Static extends Instance
  {
    public static String self(Static v)
    {
      return "Static.self(Static)";
    }
  }

  public static class StaticSub extends Static
  {
  }

  public static String javaStatic()
  {
    return Static.self(new StaticSub());
  }

  public static class StaticArray extends Instance
  {
    public static String self(Object... v)
    {
      return "StaticArray.self(Object...)";
    }
  }

  public static String javaStaticArray()
  {
    return StaticArray.self(new StaticArray());
  }

  // JPype also converts an int to a Long or a char to a short, which Java does
  // not.  A method that takes them so is not better than one that Java runs.
  public interface Converted
  {
    default String number(Long v)
    {
      return "Converted.number(Long)";
    }

    default String character(short v)
    {
      return "Converted.character(short)";
    }

    default String array(Object v)
    {
      return "Converted.array(Object)";
    }

    default String mixed(Double v, Object... w)
    {
      return "Converted.mixed(Double,Object...)";
    }
  }

  public static class Exact
  {
    public String number(Number v)
    {
      return "Exact.number(Number)";
    }

    public String character(int v)
    {
      return "Exact.character(int)";
    }

    public String array(Object... v)
    {
      return "Exact.array(Object...)";
    }

    public String mixed(double v, Object[] w)
    {
      return "Exact.mixed(double,Object[])";
    }
  }

  public static class Both extends Exact implements Converted
  {
  }

  public static String[] javaBoth()
  {
    Both o = new Both();
    return new String[]
    {
      o.array(new Object[0]),
      o.mixed(Double.valueOf(1.5), new String[0])
    };
  }

  public static class Packed
  {
    public String general(int... v)
    {
      return "Packed.general(int...)";
    }

    public String general(long... v)
    {
      return "Packed.general(long...)";
    }
  }

  public static class PackedNumber extends Packed
  {
    public String general(Number v)
    {
      return "PackedNumber.general(Number)";
    }
  }

  public static class PackedObject extends PackedNumber
  {
    public String general(Object v)
    {
      return "PackedObject.general(Object)";
    }
  }

  // The order of more than eight overloads needs more than one word.
  public static class Many
  {
    public String many(StringBuilder v)
    {
      return "Many.many(StringBuilder)";
    }

    public String many(String v)
    {
      return "Many.many(String)";
    }

    public String many(Thread v)
    {
      return "Many.many(Thread)";
    }

    public String many(java.util.ArrayList<?> v)
    {
      return "Many.many(ArrayList)";
    }

    public String many(java.util.HashMap<?, ?> v)
    {
      return "Many.many(HashMap)";
    }

    public String many(java.util.Random v)
    {
      return "Many.many(Random)";
    }

    public String many(java.util.Date v)
    {
      return "Many.many(Date)";
    }

    public String many(java.util.BitSet v)
    {
      return "Many.many(BitSet)";
    }

    public String many(java.util.Locale v)
    {
      return "Many.many(Locale)";
    }

    public String many(java.util.UUID v)
    {
      return "Many.many(UUID)";
    }
  }

  public static class ManySub extends Many
  {
    public String many(Object v)
    {
      return "ManySub.many(Object)";
    }
  }

  /**
   * Loads the classes in MissingType, but not the one that the signature of a
   * method names.
   */
  public static class PartialLoader extends ClassLoader
  {
    public PartialLoader()
    {
      super(DeclaringType.class.getClassLoader());
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException
    {
      if (name.equals("jpype.overloads.MissingType$Absent"))
        throw new ClassNotFoundException(name);
      Class<?> cls = findLoadedClass(name);
      if (cls != null)
        return cls;
      if (!name.startsWith("jpype.overloads.MissingType"))
        return super.loadClass(name, resolve);
      try (InputStream in = getResourceAsStream(name.replace('.', '/') + ".class"))
      {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (int c = in.read(); c >= 0; c = in.read())
          out.write(c);
        return defineClass(name, out.toByteArray(), 0, out.size());
      } catch (IOException ex)
      {
        throw new ClassNotFoundException(name, ex);
      }
    }
  }

  // Each is called with a Python value that has a Java type of its own, such as
  // a bool, a numpy scalar or an int that needs a long.
  public static class Value
  {
    public String truth(Integer v)
    {
      return "Value.truth(Integer)";
    }

    public String names(String[] v)
    {
      return "Value.names(String[])";
    }

    public String flag(Number v)
    {
      return "Value.flag(Number)";
    }

    public String single(Float v)
    {
      return "Value.single(Float)";
    }

    public String whole(Long v)
    {
      return "Value.whole(Long)";
    }

    public String boxed(Integer v)
    {
      return "Value.boxed(Integer)";
    }

    public String letter(int v)
    {
      return "Value.letter(int)";
    }

    public String array(Object v)
    {
      return "Value.array(Object)";
    }

    public String array(Object... v)
    {
      return "Value.array(Object...)";
    }

    public String point(Object v)
    {
      return "Value.point(Object)";
    }
  }

  public static class ValueArray extends Value
  {
    public String truth(Number v)
    {
      return "ValueArray.truth(Number)";
    }

    public String point(float v)
    {
      return "ValueArray.point(float)";
    }

    public String array(int... v)
    {
      return "ValueArray.array(int...)";
    }
  }

  public static class ValueObject extends ValueArray
  {
    public String truth(boolean v)
    {
      return "ValueObject.truth(boolean)";
    }

    public String truth(Object v)
    {
      return "ValueObject.truth(Object)";
    }

    public String names(Object[] v)
    {
      return "ValueObject.names(Object[])";
    }

    public String flag(Object v)
    {
      return "ValueObject.flag(Object)";
    }

    public String single(Object v)
    {
      return "ValueObject.single(Object)";
    }

    public String whole(Object v)
    {
      return "ValueObject.whole(Object)";
    }

    public String boxed(Object v)
    {
      return "ValueObject.boxed(Object)";
    }

    public String letter(long v)
    {
      return "ValueObject.letter(long)";
    }

    public String point(double v)
    {
      return "ValueObject.point(double)";
    }

    @Override
    public String array(Object v)
    {
      return "ValueObject.array(Object)";
    }
  }

  public static class ValueSub extends ValueObject
  {
  }

  public static String[] javaValue()
  {
    ValueObject o = new ValueSub();
    return new String[]
    {
      o.single(1.5f), o.whole(1L), o.whole(1L << 40), o.boxed(1),
      o.letter('a'), o.point(1.5), o.array(new int[]{1}),
      o.truth(true)
    };
  }
}
