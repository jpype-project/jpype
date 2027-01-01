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
 * Overloads split between a class and its subclasses.  Each pair is used
 * by one test, so that the dispatch caches start empty.
 */
public class DispatchCache
{

  public static class StaticBase
  {
    public static String g(Object o)
    {
      return "StaticBase.g(Object)";
    }
  }

  public static class StaticSub extends StaticBase
  {
    public static String g(String s)
    {
      return "StaticSub.g(String)";
    }
  }

  public static class MemberBase
  {
    public String f(Object o)
    {
      return "MemberBase.f(Object)";
    }
  }

  public static class MemberSub extends MemberBase
  {
    public String f(String s)
    {
      return "MemberSub.f(String)";
    }
  }

  public static class Level1
  {
    public static String h(Object o)
    {
      return "Level1.h(Object)";
    }
  }

  public static class Level2 extends Level1
  {
    public static String h(CharSequence s)
    {
      return "Level2.h(CharSequence)";
    }
  }

  public static class Level3 extends Level2
  {
    public static String h(String s)
    {
      return "Level3.h(String)";
    }
  }

  public static class Inherited extends StaticSub
  {
  }

  /**
   * Overloads told apart by the contents of a sequence argument.
   */
  public static class Contents
  {
    public static String h(long[] v)
    {
      return "h(long[])";
    }

    public static String h(double[] v)
    {
      return "h(double[])";
    }

    public static String c(char v)
    {
      return "c(char)";
    }

    public static String c(Object v)
    {
      return "c(Object)";
    }

    public static String r(Runnable v)
    {
      return "r(Runnable)";
    }

    public static String r(java.util.concurrent.Callable v)
    {
      return "r(Callable)";
    }

    public static String f(java.util.function.Supplier v)
    {
      return "f(Supplier)";
    }

    public static String f(java.util.function.Function v)
    {
      return "f(Function)";
    }

    public static String p(java.nio.file.Path v)
    {
      return "p(Path)";
    }

    public static String p(Number v)
    {
      return "p(Number)";
    }

    public static String b(Box v)
    {
      return "b(Box)";
    }

    public static String b(Number v)
    {
      return "b(Number)";
    }

    public static String m(Meta v)
    {
      return "m(Meta)";
    }

    public static String m(Number v)
    {
      return "m(Number)";
    }

    public static String x(Exact v)
    {
      return "x(Exact)";
    }

    public static String x(Number v)
    {
      return "x(Number)";
    }

    public static String e(Excluded v)
    {
      return "e(Excluded)";
    }

    public static String e(Number v)
    {
      return "e(Number)";
    }
  }

  /** Target of a Python conversion that checks an attribute. */
  public static class Box
  {
  }

  /** Target of a Python conversion with a metaclass instance check. */
  public static class Meta
  {
  }

  /** Target of a Python conversion for an exact protocol type. */
  public static class Exact
  {
  }

  /** Target of a Python conversion with an excluded protocol. */
  public static class Excluded
  {
  }

  /** A plain Java class that a test makes callable from Python. */
  public static class Plain
  {
  }

  /** Target of a Python conversion added after a call. */
  public static class Tagged
  {
  }

  public static String tag(Object o)
  {
    return "tag(Object)";
  }

  public static String tag(Tagged t)
  {
    return "tag(Tagged)";
  }

  /**
   * An instance method and a static one that take the same Python arguments
   * when they are called through the class.
   */
  public static class Mixed
  {
    public String s(Object o)
    {
      return "instance";
    }

    public static String s(Mixed m, Object o)
    {
      return "static";
    }
  }

  public static String take(Object o)
  {
    return "take(Object)";
  }

  public static String take(java.util.function.Supplier<?> s)
  {
    return "take(Supplier)";
  }
}
