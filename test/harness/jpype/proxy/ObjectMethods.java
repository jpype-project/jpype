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
package jpype.proxy;

/**
 * Interfaces that declare methods with the names of Object's methods.
 */
public class ObjectMethods
{

  /** All of these are public methods of Object. */
  public interface Redeclared
  {
    int value();

    @Override
    boolean equals(Object other);

    @Override
    int hashCode();

    @Override
    String toString();
  }

  /** An overload, which Object does not have. */
  public interface Overloaded
  {
    boolean equals(String other);
  }

  /** Object's clone() is protected, so an implementer must supply this. */
  public interface PublicClone
  {
    Object clone();
  }

  public static String describe(Redeclared a, Object b)
  {
    return a.value() + " " + a.equals(a) + " " + a.equals(b)
            + " " + (a.hashCode() == a.hashCode()) + " " + a.toString();
  }
}
