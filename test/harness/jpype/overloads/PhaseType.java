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
 * Overloads where a variable arity method or a type variable competes with
 * what Java runs. The methods that start with "java" make the same calls in
 * Java.
 */
public class PhaseType
{
  public static class Real
  {
    public final String made;

    public Real(float v)
    {
      made = "Real(float)";
    }

    public Real(double... v)
    {
      made = "Real(double...) " + v[0];
    }

    public String value(float v)
    {
      return "value(float)";
    }

    public String value(double... v)
    {
      return "value(double...) " + v[0];
    }

    public static String fixed(float v)
    {
      return "static fixed(float)";
    }

    public static String fixed(double... v)
    {
      return "static fixed(double...) " + v[0];
    }

    public String named(String n, float v)
    {
      return "named(String,float)";
    }

    public String named(String n, double... v)
    {
      return "named(String,double...) " + v[0];
    }
  }

  public static String[] javaReal(double d)
  {
    Real o = new Real(1.5f);
    return new String[]
    {
      o.value(d), Real.fixed(d), o.named("a", d), new Real(d).made, o.value(1.5f)
    };
  }

  public interface Doubles
  {
    default String equals(double... v)
    {
      return "Doubles.equals(double...)";
    }
  }

  public static class DoublesImpl implements Doubles
  {
  }

  public static class Base
  {
    public String value(Object v)
    {
      return "Base.value(Object)";
    }

    public String boxed(Number v)
    {
      return "Base.boxed(Number)";
    }
  }

  public static class Packed extends Base
  {
    public String value(Object v, int... w)
    {
      return "Packed.value(Object,int...)";
    }

    // Only JPype converts an int to this.
    public String boxed(Long v)
    {
      return "Packed.boxed(Long)";
    }

    public String boxed(Object... v)
    {
      return "Packed.boxed(Object...)";
    }
  }

  public interface Spread<T>
  {
    @SuppressWarnings("unchecked")
    default String spread(T... v)
    {
      return "Spread.spread(T...)";
    }
  }

  public static class SpreadBase<T>
  {
    @SuppressWarnings("unchecked")
    public String spread(T... v)
    {
      return "SpreadBase.spread(T...)";
    }
  }

  // Java takes only a Long[] for T... here.
  public static class SpreadLong implements Spread<Long>
  {
    public String spread(Object v)
    {
      return "SpreadLong.spread(Object)";
    }
  }

  public static class SpreadBaseLong extends SpreadBase<Long>
  {
    public String spread(Object v)
    {
      return "SpreadBaseLong.spread(Object)";
    }
  }

  // The choice depends on the value of an int.
  public static class Large
  {
    public static String value(long v)
    {
      return "static value(long) " + v;
    }

    public String value(double v)
    {
      return "value(double)";
    }
  }

  // JPype converts a large int from Python to all of these.
  public static class Digits
  {
    public static String value(double v)
    {
      return "static value(double)";
    }

    public String value(Long v)
    {
      return "value(Long) " + v;
    }
  }

  public static class GeneralNumber
  {
    public String value(Number v)
    {
      return "GeneralNumber.value(Number)";
    }

    public String other(short v)
    {
      return "GeneralNumber.other(short)";
    }
  }

  // Java runs the one with a Number for a Short.
  public static class GeneralObject extends GeneralNumber
  {
    public String value(short v)
    {
      return "GeneralObject.value(short)";
    }

    public String value(Object v)
    {
      return "GeneralObject.value(Object)";
    }

    public String other(Number v)
    {
      return "GeneralObject.other(Number)";
    }
  }

  public static class GeneralSub extends GeneralObject
  {
    public String other(Object v)
    {
      return "GeneralSub.other(Object)";
    }
  }

  public interface Open<T>
  {
    default String value(T v)
    {
      return "Open.value(T)";
    }

    String value(short v);
  }

  public static class OpenObject implements Open<Object>
  {
    @Override
    public String value(short v)
    {
      return "OpenObject.value(short)";
    }

    public String value(Number... v)
    {
      return "OpenObject.value(Number...)";
    }

    public String value(double... v)
    {
      return "OpenObject.value(double...)";
    }
  }

  public interface Limited<T extends Number>
  {
    String equals(T v);
  }

  // The compiler adds equals(Number), which Java does not choose.
  public static class LimitedInteger implements Limited<Integer>
  {
    @Override
    public String equals(Integer v)
    {
      return "LimitedInteger.equals(Integer)";
    }

    public String equals(short v)
    {
      return "LimitedInteger.equals(short)";
    }
  }

  static class NotPublic
  {
    public String value(Comparable<?> v)
    {
      return "NotPublic.value(Comparable)";
    }

    public String general(Object v)
    {
      return "NotPublic.general(Object)";
    }
  }

  public interface VisibleDoubles
  {
    default String value(double... v)
    {
      return "VisibleDoubles.value(double...)";
    }
  }

  // The compiler adds value(Comparable), which does not call value(Integer),
  // and general(Object).
  public static class Visible extends NotPublic implements VisibleDoubles
  {
    public static String value(Object v)
    {
      return "static Visible.value(Object)";
    }

    public static String value(Integer v)
    {
      return "static Visible.value(Integer)";
    }

    public static String general(CharSequence v)
    {
      return "static Visible.general(CharSequence)";
    }
  }

  public static class Empty
  {
    public static String value(double... v)
    {
      return "value(double...)";
    }

    public static String value(long... v)
    {
      return "value(long...)";
    }

    public static String value(float... v)
    {
      return "value(float...)";
    }
  }

  public static Object[] javaCalls()
  {
    Object[] array = new Object[]
    {
      1
    };
    return new Object[]
    {
      new DoublesImpl().equals(Double.valueOf(2)), new Packed().value(Integer.valueOf(1)),
      new Packed().boxed(1),
      new SpreadLong().spread(array), new SpreadBaseLong().spread(array),
      new SpreadLong().spread((Object[]) null),
      new OpenObject().value(Short.valueOf((short) 1)), new LimitedInteger().equals(Short.valueOf((short) 1)),
      new Visible().value(Double.valueOf(2)), new Visible().value(Integer.valueOf(1)),
      new Visible().general("a"),
      Empty.value(), new Empty().value()
    };
  }

  public static String javaLarge(long v)
  {
    return new Large().value(v);
  }
}
