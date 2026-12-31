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
 * Throws an exception whose wrapper is first built when Java throws it. The
 * exception class is private, so loading this class does not build it.
 */
public class FailedThrow
{

  private static class Failing extends RuntimeException
  {

    Failing()
    {
      super("thrown by Java");
    }
  }

  public static void throwIt()
  {
    throw new Failing();
  }
}
