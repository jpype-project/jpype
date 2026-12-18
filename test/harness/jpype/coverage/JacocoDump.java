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
package jpype.coverage;

import java.lang.reflect.Method;

/**
 * Writes the JaCoCo coverage data when run.
 * <p>
 * Registered by the test suite as a JPype post-shutdown hook when it runs with
 * --jacoco. JaCoCo writes its data from its own JVM shutdown hook, which runs
 * concurrently with JPype's, so code that JPype runs late in shutdown (such
 * as stopping the reference queue) would otherwise go unrecorded.
 */
public class JacocoDump implements Runnable
{

  @Override
  public void run()
  {
    Object agent;
    Method dump;
    try
    {
      ClassLoader loader = ClassLoader.getSystemClassLoader();
      agent = Class.forName("org.jacoco.agent.rt.RT", true, loader)
              .getMethod("getAgent").invoke(null);
      dump = Class.forName("org.jacoco.agent.rt.IAgent", true, loader)
              .getMethod("dump", boolean.class);
    } catch (Exception ex)
    {
      // No agent: nothing to write.
      return;
    }
    // The agent's own exit hook may still hold the lock on the file.
    for (int i = 0; i < 20; i++)
    {
      try
      {
        dump.invoke(agent, false);
        return;
      } catch (Exception ex)
      {
        try
        {
          Thread.sleep(50);
        } catch (InterruptedException ex2)
        {
          return;
        }
      }
    }
  }
}
