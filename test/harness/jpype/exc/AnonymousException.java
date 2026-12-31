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
package jpype.exc;

import java.util.Base64;

/**
 * Exceptions of anonymous classes, which have no name of their own.
 */
public class AnonymousException
{

  public static void throwIt()
  {
    throw new RuntimeException("boom")
    {
    };
  }

  public static Object returnIt()
  {
    return new RuntimeException("boom")
    {
    };
  }

  /**
   * An anonymous class which extends RuntimeException("boom") and implements
   * Runnable, as Kotlin's "object : RuntimeException(), Runnable" does. javac
   * cannot write one, so these are its class bytes.
   */
  private static final String INTERFACE_CLASS
          = ""
          + "yv66vgAAADQAFAEAJ2pweXBlL2V4Yy9Bbm9ueW1vdXNFeGNlcHRpb24kMUludGVy"
          + "ZmFjZQcAAQEAGmphdmEvbGFuZy9SdW50aW1lRXhjZXB0aW9uBwADAQASamF2YS9s"
          + "YW5nL1J1bm5hYmxlBwAFAQAEYm9vbQgABwEABjxpbml0PgEAFShMamF2YS9sYW5n"
          + "L1N0cmluZzspVgwACQAKCgAEAAsBAAMoKVYBAARDb2RlAQADcnVuAQAMSW5uZXJD"
          + "bGFzc2VzAQAcanB5cGUvZXhjL0Fub255bW91c0V4Y2VwdGlvbgcAEQEAD0VuY2xv"
          + "c2luZ01ldGhvZAAhAAIABAABAAYAAAACAAEACQANAAEADgAAABMAAgABAAAAByoS"
          + "CLcADLEAAAAAAAEADwANAAEADgAAAA0AAAABAAAAAbEAAAAAAAIAEAAAAAoAAQAC"
          + "AAAAAAAAABMAAAAEABIAAA==";

  private static Class<?> interfaceClass;

  private static synchronized RuntimeException newInterface()
          throws ReflectiveOperationException
  {
    if (interfaceClass == null)
      interfaceClass = new ClassLoader(AnonymousException.class.getClassLoader())
      {
        Class<?> define(byte[] b)
        {
          return defineClass(null, b, 0, b.length);
        }
      }.define(Base64.getDecoder().decode(INTERFACE_CLASS));
    return (RuntimeException) interfaceClass.getDeclaredConstructor().newInstance();
  }

  public static void throwInterface() throws ReflectiveOperationException
  {
    throw newInterface();
  }

  public static Object returnInterface() throws ReflectiveOperationException
  {
    return newInterface();
  }

  public static void throwError()
  {
    throw new Error("boom")
    {
    };
  }

  /**
   * An anonymous class extending a local exception class.
   */
  public static void throwOfLocal()
  {
    class Failure extends RuntimeException
    {

      Failure()
      {
        super("boom");
      }
    }
    throw new Failure()
    {
    };
  }

  /**
   * Run the action and report if it threw the given object itself.
   */
  public static boolean throwsSame(Runnable action, Object expected)
  {
    try
    {
      action.run();
    } catch (Throwable th)
    {
      return th == expected;
    }
    return false;
  }

  /**
   * An anonymous class extending a local class, so neither has a canonical
   * name.
   */
  public static Object ofLocal()
  {
    class Local
    {
    }
    return new Local()
    {
    };
  }

  public static Object ofOtherLocal()
  {
    class Other
    {
    }
    return new Other()
    {
    };
  }
}
