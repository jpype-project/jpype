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
package jpype.classloader;

import java.io.IOException;
import java.net.URL;
import java.util.Enumeration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * A system class loader that takes a lock while it looks for the package in
 * {@link #target}, either in getResources or in the Enumeration it returns.
 */
public class LockingClassLoader extends ClassLoader
{

  public static final Object LOCK = new Object();
  public static volatile CountDownLatch entered;
  private static volatile String target;
  private static volatile boolean late;

  public LockingClassLoader(ClassLoader parent)
  {
    super(parent);
  }

  /**
   * Take the lock for the next lookups of a package.
   *
   * @param path is the package, with slashes.
   * @param inEnumeration is true to take it in the Enumeration.
   */
  public static void watch(String path, boolean inEnumeration)
  {
    entered = new CountDownLatch(1);
    late = inEnumeration;
    target = path;
  }

  /**
   * Hold the lock until JPype has closed the JVM to Python, and then keep the
   * JVM alive while Python uses what the lookup returned.
   */
  public static void holdUntilShutdown() throws InterruptedException
  {
    CountDownLatch held = new CountDownLatch(1);
    CountDownLatch released = new CountDownLatch(1);
    Thread holder = new Thread(() ->
    {
      synchronized (LOCK)
      {
        held.countDown();
        while (!isClosed())
          pause(10);
      }
      released.countDown();
    });
    holder.setDaemon(true);
    holder.start();
    held.await();
    Runtime.getRuntime().addShutdownHook(new Thread(() ->
    {
      try
      {
        released.await(10, TimeUnit.SECONDS);
      } catch (InterruptedException ex)
      {
        // Go on
      }
      pause(1000);
    }));
  }

  // The harness is compiled without the classes of JPype.
  // JPype's shutdown hook sets a flag, closes the JVM to Python, and returns.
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

  private static void pause(long ms)
  {
    try
    {
      Thread.sleep(ms);
    } catch (InterruptedException ex)
    {
      // Go on
    }
  }

  private static void lock()
  {
    entered.countDown();
    synchronized (LOCK)
    {
    }
  }

  @Override
  public Enumeration<URL> getResources(String name) throws IOException
  {
    Enumeration<URL> found = super.getResources(name);
    if (!name.equals(target))
      return found;
    if (!late)
    {
      lock();
      return found;
    }
    return new Enumeration<URL>()
    {
      @Override
      public boolean hasMoreElements()
      {
        lock();
        return found.hasMoreElements();
      }

      @Override
      public URL nextElement()
      {
        return found.nextElement();
      }
    };
  }
}
