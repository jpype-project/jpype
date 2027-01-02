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

import java.io.Serializable;

/**
 * Overloads that are more specific than each other in a circle. An array is
 * both Cloneable and Serializable, so f(Cloneable...) is more specific than
 * f(Serializable), and f(Serializable...) is more specific than f(Cloneable).
 */
public class Circle
{

  /** Cloneable and nothing else. */
  public static class Plain implements Cloneable
  {
  }

  public final String made;

  public Circle(Cloneable a)
  {
    made = "Cloneable";
  }

  public Circle(Cloneable... a)
  {
    made = "Cloneable...";
  }

  public Circle(Serializable a)
  {
    made = "Serializable";
  }

  public Circle(Serializable... a)
  {
    made = "Serializable...";
  }

  public String call(Cloneable a)
  {
    return "Cloneable";
  }

  public String call(Cloneable... a)
  {
    return "Cloneable...";
  }

  public String call(Serializable a)
  {
    return "Serializable";
  }

  public String call(Serializable... a)
  {
    return "Serializable...";
  }

  /**
   * The same with a method that is more specific than all of the circle.
   */
  public static class More
  {

    public static class Both implements Cloneable, Serializable
    {
    }

    public final String made;

    public More(Cloneable a)
    {
      made = "Cloneable";
    }

    public More(Cloneable... a)
    {
      made = "Cloneable...";
    }

    public More(Serializable a)
    {
      made = "Serializable";
    }

    public More(Serializable... a)
    {
      made = "Serializable...";
    }

    public More(Both... a)
    {
      made = "Both...";
    }
  }

  // What Java chooses for the calls of the test.
  public static String[] javaCalls(Cloneable c, String s, More.Both b)
  {
    Circle o = new Circle(c);
    return new String[]
    {
      o.call(c), o.call(s), o.call(c, c), o.call(s, s),
      o.made, new Circle(s).made, new Circle(c, c).made, new Circle(s, s).made,
      new More().made, new More(b, b).made, new More(c, c).made, new More(s).made
    };
  }
}
