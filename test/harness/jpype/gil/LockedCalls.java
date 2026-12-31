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

import java.util.concurrent.CountDownLatch;

// Every method that Python calls implicitly, and the static initializers of
// the nested classes, need LOCK.
public class LockedCalls implements Comparable<LockedCalls>
{

  public static final Object LOCK = new Object();
  // Was the calling thread seen waiting for LOCK?
  public static volatile boolean waited;

  // Take LOCK on a new thread, which calls Python as soon as the thread that
  // called hold() waits for LOCK.
  public static void hold(Runnable callback) throws InterruptedException
  {
    Thread caller = Thread.currentThread();
    CountDownLatch held = new CountDownLatch(1);
    Thread th = new Thread(() ->
    {
      synchronized (LOCK)
      {
        held.countDown();
        long end = System.nanoTime() + 5_000_000_000L;
        while (!waited && System.nanoTime() < end)
          waited = isWaiting(caller);
        callback.run();
      }
    });
    th.setDaemon(true);
    th.start();
    held.await();
  }

  // A thread can wait a moment for a lock of the JVM, for example to load a
  // class.  Only LOCK keeps it waiting.
  private static boolean isWaiting(Thread thread)
  {
    for (int i = 0; i < 20; i++)
    {
      if (thread.getState() != Thread.State.BLOCKED)
      {
        Thread.yield();
        return false;
      }
      try
      {
        Thread.sleep(1);
      } catch (InterruptedException ex)
      {
        return false;
      }
    }
    return true;
  }

  static int locked(int value)
  {
    synchronized (LOCK)
    {
      return value;
    }
  }

  @Override
  public String toString()
  {
    return "text" + locked(1);
  }

  @Override
  public int hashCode()
  {
    return locked(7);
  }

  @Override
  public boolean equals(Object other)
  {
    return locked(1) == 1 && other instanceof LockedCalls;
  }

  @Override
  public int compareTo(LockedCalls other)
  {
    return locked(-1);
  }

  public static class Failure extends RuntimeException
  {

    @Override
    public String getMessage()
    {
      return "message" + locked(1);
    }
  }

  public static class Caused extends RuntimeException
  {

    @Override
    public synchronized Throwable getCause()
    {
      return locked(1) == 1 ? null : this;
    }
  }

  public static class Traced extends RuntimeException
  {

    @Override
    public StackTraceElement[] getStackTrace()
    {
      return locked(1) == 1 ? super.getStackTrace() : null;
    }
  }

  // Its class is private, so it is first wrapped when it is thrown.  The first
  // getMessage() is made without the GIL and does not wait.
  private static class Unwrapped extends RuntimeException
  {

    private int calls;

    @Override
    public String getMessage()
    {
      return calls++ == 0 ? "first" : "message" + locked(1);
    }
  }

  public static void failUnwrapped()
  {
    throw new Unwrapped();
  }

  public static Failure failure()
  {
    return new Failure();
  }

  public static void fail(RuntimeException ex)
  {
    throw ex;
  }
}
