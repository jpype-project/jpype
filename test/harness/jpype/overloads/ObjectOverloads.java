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
