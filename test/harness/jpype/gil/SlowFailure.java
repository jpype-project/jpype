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
package jpype.gil;

// Exceptions whose description lasts until JNI is closed to Python.
public class SlowFailure
{

  private static volatile boolean entered;
  private static volatile boolean described;

  // Wait until JPype has closed JNI to Python.
  static void waitForShutdown()
  {
    entered = true;
    while (!isClosed())
      pause(10);
    described = true;
  }

  // JPype's shutdown hook sets a flag, closes JNI, and returns.
  private static boolean isClosed()
  {
    try
    {
      Class<?> cls = Class.forName("org.jpype.JPypeContext");
      Object context = cls.getMethod("getInstance").invoke(null);
      if (!(Boolean) cls.getMethod("isShutdown").invoke(context))
        return false;
      for (StackTraceElement[] trace : Thread.getAllStackTraces().values())
      {
        for (StackTraceElement frame : trace)
        {
          if (frame.getClassName().equals(cls.getName())
                  && frame.getMethodName().equals("shutdown"))
            return false;
        }
      }
      return true;
    } catch (ReflectiveOperationException ex)
    {
      throw new IllegalStateException(ex);
    }
  }

  // Wait until a thread is in waitForShutdown().
  public static boolean awaitEntered()
  {
    for (int i = 0; i < 1000 && !entered; i++)
      pause(10);
    return entered;
  }

  static void pause(long ms)
  {
    long end = System.nanoTime() + ms * 1_000_000;
    for (long left = ms; left > 0; left = (end - System.nanoTime()) / 1_000_000)
    {
      try
      {
        Thread.sleep(left);
      } catch (InterruptedException ex)
      {
        // The shutdown interrupts threads that are not daemons.
      }
    }
  }

  // Keep the JVM alive until Python had time to use the description.
  public static void delayExit()
  {
    Runtime.getRuntime().addShutdownHook(new Thread(() ->
    {
      for (int i = 0; i < 500 && !described; i++)
        pause(10);
      pause(1000);
    }));
  }

  public static class Message extends RuntimeException
  {

    // The first call is made for the C++ error, without the GIL.
    private int calls;

    @Override
    public String getMessage()
    {
      if (calls++ > 0)
        waitForShutdown();
      return "slow";
    }
  }

  public static class Trace extends RuntimeException
  {

    @Override
    public StackTraceElement[] getStackTrace()
    {
      waitForShutdown();
      return super.getStackTrace();
    }
  }

  public static class Cause extends RuntimeException
  {

    @Override
    public Throwable getCause()
    {
      waitForShutdown();
      return new RuntimeException("cause");
    }
  }
}
