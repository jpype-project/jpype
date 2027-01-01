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
 * Methods with a type variable beside methods of variable arity. In the class
 * file a parameter of the type T takes any object, but Java takes only an
 * Integer for it in a subclass of FixedFirstGeneric&lt;Integer&gt;.
 */
public class FixedFirstGeneric<T>
{
  public String plain(T a)
  {
    return "T";
  }

  public String replaced(T a)
  {
    return "T";
  }

  public String narrow(T a)
  {
    return "T";
  }

  public String array(T[] a)
  {
    return "T[]";
  }

  public static class Bounded<N extends Comparable<N>>
  {
    public String bounded(N a)
    {
      return "N";
    }
  }

  public static class BoundedInteger extends Bounded<Integer>
  {
    public String bounded(String... a)
    {
      return "String...";
    }
  }

  static class NotPublic
  {
    public String visible(long a)
    {
      return "long";
    }

    public String wide(Object a)
    {
      return "Object";
    }
  }

  // The compiler adds bridge methods for visible(long) and wide(Object). The
  // second one does not call wide(Integer).
  public static class Visible extends NotPublic
  {
    public String visible(int... a)
    {
      return "int...";
    }

    public String wide(Integer a)
    {
      return "Integer";
    }

    public String wide(String... a)
    {
      return "String...";
    }
  }

  static class NotPublicGeneric<T>
  {
    T kept;

    public String hidden(T a)
    {
      kept = a;
      return "T";
    }

    public String narrower(T a)
    {
      return "T";
    }
  }

  // The bridge methods for these have no generic signature.
  public static class VisibleOfLong extends NotPublicGeneric<Long>
  {
    public String hidden(char... a)
    {
      return "char...";
    }

    public Long get()
    {
      return kept;
    }
  }

  public static class VisibleOfNumber extends NotPublicGeneric<Number>
  {
    public String narrower(int a)
    {
      return "int";
    }

    public String narrower(Number... a)
    {
      return "Number...";
    }
  }

  public static class OfInteger extends FixedFirstGeneric<Integer>
  {
    public String plain(String... a)
    {
      return "String...";
    }

    // The compiler adds replaced(Object), which casts to an Integer.
    @Override
    public String replaced(Integer a)
    {
      return "Integer";
    }

    public String replaced(String... a)
    {
      return "String...";
    }

    public String array(String[]... a)
    {
      return "String[]...";
    }

    // This type variable can be anything in Java as well.
    public <M> String ofMethod(M a)
    {
      return "M";
    }

    public String ofMethod(String... a)
    {
      return "String...";
    }
  }

  // The compiler adds narrow(Object), which Java does not choose either.
  public static class OfNumber extends FixedFirstGeneric<Number>
  {
    @Override
    public String narrow(Number a)
    {
      return "Number";
    }

    public String narrow(Integer... a)
    {
      return "Integer...";
    }
  }

  public static String[] javaChoices()
  {
    OfInteger o = new OfInteger();
    return new String[]
    {
      o.plain("a"), o.plain(1), o.replaced("a"), o.replaced((String) null), o.replaced(1),
      new OfNumber().narrow(1), o.array(new String[0]), o.array(new Integer[0]), o.ofMethod("a"),
      new BoundedInteger().bounded("a"), new BoundedInteger().bounded(1),
      new Visible().visible(1), new Visible().wide("a"), new Visible().wide(1),
      new VisibleOfLong().hidden('a'), new VisibleOfLong().hidden(1L),
      new VisibleOfNumber().narrower(Integer.valueOf(1))
    };
  }
}
