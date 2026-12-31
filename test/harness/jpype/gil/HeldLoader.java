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

import java.io.InputStream;
import java.net.URL;
import java.net.URLClassLoader;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.function.Supplier;

// A class loader that is not parallel capable, so Java takes its monitor to
// load a class.  hold() runs an action while another thread has the monitor.
public class HeldLoader extends URLClassLoader
{

  private final CountDownLatch entered = new CountDownLatch(1);
  private final List<Thread> users = new CopyOnWriteArrayList<>();
  private volatile Object object;
  // Were all users seen waiting for the loader?
  public volatile boolean waited;
  // Loading Late lasts until JNI is closed to Python.
  public volatile boolean slow;
  // Late can't be found.
  public volatile boolean missing;
  // No class file can be read as a resource, as on Android.
  public volatile boolean hidden;

  public HeldLoader()
  {
    super(new URL[]
    {
      HeldLoader.class.getProtectionDomain().getCodeSource().getLocation()
    }, null);
  }

  @Override
  protected Class<?> findClass(String name) throws ClassNotFoundException
  {
    if (slow && name.endsWith("$Late"))
      SlowFailure.waitForShutdown();
    if (missing && name.endsWith("$Late"))
      throw new ClassNotFoundException(name);
    return super.findClass(name);
  }

  @Override
  public InputStream getResourceAsStream(String name)
  {
    return hidden ? null : super.getResourceAsStream(name);
  }

  // Load one of the classes below, but not the classes it names.  The outer
  // class is loaded and the class initialized, so that later only the loading
  // of Late needs the loader.
  public Class<?> find(String name) throws ClassNotFoundException
  {
    loadClass(HeldLoader.class.getName());
    return Class.forName(HeldLoader.class.getName() + "$" + name, true, this);
  }

  // Make the object that take() returns.
  public void make(String name) throws ReflectiveOperationException
  {
    object = find(name).getConstructor().newInstance();
  }

  // Make an object of an anonymous class that extends Shape.
  public void makeAnonymous() throws ReflectiveOperationException
  {
    object = ((Supplier<?>) find("Maker").getConstructor().newInstance()).get();
  }

  public Object take()
  {
    return object;
  }

  // Run the action on a new thread that has the monitor of this loader.  The
  // action must call meet().
  public Thread hold(Runnable action) throws InterruptedException
  {
    Thread th = new Thread(() ->
    {
      synchronized (this)
      {
        action.run();
      }
    });
    th.setDaemon(true);
    th.start();
    entered.await();
    return th;
  }

  // Tell meet() that this thread is about to need the loader.
  public void use()
  {
    users.add(Thread.currentThread());
  }

  // Let hold() return and wait until the given number of threads wait for the
  // loader.
  public void meet(int count)
  {
    entered.countDown();
    long end = System.nanoTime() + 5_000_000_000L;
    waited = false;
    while (!waited && System.nanoTime() < end)
      waited = stayBlocked(count);
  }

  // A thread can wait a moment for a lock of the JVM.  Only this loader keeps
  // it waiting.
  private boolean stayBlocked(int count)
  {
    for (int i = 0; i < 20; i++)
    {
      if (!allBlocked(count))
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

  private boolean allBlocked(int count)
  {
    if (users.size() != count)
      return false;
    for (Thread user : users)
      if (user.getState() != Thread.State.BLOCKED)
        return false;
    return true;
  }

  // An action that needs JPype's list of classes, but not the GIL.
  public Runnable findClassAction()
  {
    return () ->
    {
      meet(1);
      try
      {
        Class<?> cls = Class.forName("org.jpype.JPypeContext");
        Object context = cls.getMethod("getInstance").invoke(null);
        Object manager = cls.getMethod("getTypeManager").invoke(context);
        // A class that JPype has not seen yet.
        manager.getClass().getMethod("findClass", Class.class)
                .invoke(manager, HeldLoader[][].class);
      } catch (ReflectiveOperationException ex)
      {
        throw new IllegalStateException(ex);
      }
    };
  }

  public static class Late
  {
  }

  // Late is loaded when the public methods are read.
  public static class Method
  {

    public Late get()
    {
      return null;
    }
  }

  // Late is loaded when all members are read.
  public static class Hidden
  {

    private Late field;
  }

  // Late is loaded when the methods are read, after the fields.
  public static class Partial
  {

    public int field = 3;

    private void use(Late value)
    {
    }
  }

  public abstract static class Shape
  {

    public Late get()
    {
      return null;
    }
  }

  public static class Maker implements Supplier<Object>
  {

    @Override
    public Object get()
    {
      return new Shape()
      {
      };
    }
  }

  // Inner is loaded when the inner classes are looked up, and Late when the
  // members of Inner are read.
  public static class Nested
  {

    public static class Inner
    {

      private Late field;
    }
  }

  // Late is loaded when the inner classes are looked up.  The constants and
  // the private member are there for the reading of the class file.
  public static class Broken
  {

    public static final long LONG = 1L << 40;
    public static final double DOUBLE = 0.1;

    public static class Good
    {
    }

    public static class Bad extends Late
    {
    }

    private static class Secret extends Late
    {
    }

    public static double hello()
    {
      Supplier<Object> other = Secret::new;
      return other == null ? LONG : DOUBLE;
    }
  }

  // Late is loaded when Inner or Built is initialized.
  public static class Static
  {

    public static class Inner
    {

      public static final Object value = make();

      private static Object make()
      {
        return new Late();
      }
    }

    // Only a constructor is public.
    public static class Built
    {

      static
      {
        new Late();
      }
    }
  }

  // An inner class that can be missing itself.
  public static class Partless
  {

    public static class Late
    {
    }
  }

  // Late is loaded when a method that takes a Method is first called.
  public static class Argument
  {

    public int accept(Method value)
    {
      return 5;
    }
  }
}
