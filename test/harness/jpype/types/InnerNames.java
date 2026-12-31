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
package jpype.types;

/**
 * Inner classes that share a name with another member.
 */
public class InnerNames
{

  public static final String Field = "field";

  public static class Field
  {
  }

  public static String Method()
  {
    return "method";
  }

  public static class Method
  {
  }

  public static class Custom
  {
  }

  static class Hidden
  {
  }
}
