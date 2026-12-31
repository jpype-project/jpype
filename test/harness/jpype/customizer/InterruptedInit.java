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
package jpype.customizer;

/**
 * Only for test_customizer's interrupted-initializer tests; nothing else may
 * load these, so the first JClass() runs the customizers.
 */
public class InterruptedInit
{

  public static abstract class Base
  {
  }

  public static class Outer extends Base
  {

    public int getValue()
    {
      return 1;
    }

    /** An inner class that is complete before its parent. */
    public static class First extends Outer
    {
    }

    public static class Second
    {
    }
  }
}
