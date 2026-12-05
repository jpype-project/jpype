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
package jpype.ref;

import java.lang.reflect.Method;

/**
 * Calls a static method from a daemon thread, over and over, so that one
 * call lands while Python is exiting.
 */
public class ExitRace implements Runnable
{

  private final Method method;
  private final Object[] args;

  private ExitRace(Method method, Object[] args)
  {
    this.method = method;
    this.args = args;
  }

  public static void start(Method method, Object... args)
  {
    Thread thread = new Thread(new ExitRace(method, args), "ExitRace");
    thread.setDaemon(true);
    thread.start();
  }

  @Override
  public void run()
  {
    try
    {
      while (true)
      {
        method.invoke(null, args);
      }
    } catch (ReflectiveOperationException ex)
    {
      throw new RuntimeException(ex);
    }
  }
}
