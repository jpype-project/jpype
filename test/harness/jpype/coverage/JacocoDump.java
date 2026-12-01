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

/**
 * Writes the JaCoCo coverage data at the end of JPype's shutdown.
 *
 * JaCoCo writes its data from a JVM shutdown hook. JPype's own shutdown also
 * runs from a shutdown hook, and deliberately waits for other hooks first, so
 * JaCoCo's data is written before the shutdown code has run. Registered as a
 * JPype post-shutdown hook, this writes the data again once shutdown is done.
 *
 * Reflection keeps the harness free of a compile-time JaCoCo dependency.
 */
public class JacocoDump implements Runnable
{

  @Override
  public void run()
  {
    try
    {
      Object agent = Class.forName("org.jacoco.agent.rt.RT")
              .getMethod("getAgent").invoke(null);
      Class.forName("org.jacoco.agent.rt.IAgent")
              .getMethod("dump", boolean.class).invoke(agent, false);
    } catch (ReflectiveOperationException | RuntimeException ex)
    {
      // No agent loaded, or it is already shut down.
      System.err.println("JaCoCo dump at shutdown failed: " + ex);
    }
  }
}
