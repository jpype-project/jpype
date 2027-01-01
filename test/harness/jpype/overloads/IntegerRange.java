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
 * Overloads with a boxed type that can not hold every int from Python.
 */
public class IntegerRange
{
  public static String packed(Integer a)
  {
    return "Integer " + a;
  }

  public static String packed(long... a)
  {
    return "long... " + a[0];
  }

  public static String object(Integer a)
  {
    return "Integer " + a;
  }

  public static String object(Object a)
  {
    return "Object " + a;
  }

  // None of these keeps a large int as it is.
  public static String rounded(Integer a)
  {
    return "Integer " + a;
  }

  public static String rounded(double a)
  {
    return "double " + a;
  }

  public static String truth(Integer a)
  {
    return "Integer " + a;
  }

  public static String truth(boolean a)
  {
    return "boolean " + a;
  }

  // Only the last method keeps a large int as it is.
  public static String whole(Integer a)
  {
    return "Integer " + a;
  }

  public static String whole(Double a)
  {
    return "Double " + a;
  }

  public static String whole(Number a)
  {
    return "Number " + a;
  }

  public static String other(Character a)
  {
    return "Character " + a;
  }

  public static String other(Boolean a)
  {
    return "Boolean " + a;
  }

  public static String other(Object a)
  {
    return "Object " + a;
  }

  public static String small(Byte a)
  {
    return "Byte " + a;
  }

  public static String small(Character a)
  {
    return "Character " + a;
  }

  public static String small(Object a)
  {
    return "Object " + a;
  }

  public static String letter(Byte a)
  {
    return "Byte " + a;
  }

  public static String letter(Character a)
  {
    return "Character " + a;
  }

  public static String narrow(Integer a)
  {
    return "Integer " + a;
  }

  public static String narrow(int... a)
  {
    return "int... " + a[0];
  }

  public static String alone(Integer a)
  {
    return "Integer " + a;
  }

  public static String[] java()
  {
    return new String[]
    {
      packed(2), packed(2147483647), packed(2147483648L), packed(-2147483649L), packed(1L << 40),
      object(1L << 40)
    };
  }
}
