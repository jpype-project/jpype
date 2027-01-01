package org.jpype;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class Reflector0 implements JPypeReflector
{

  public Reflector0()
  {}

  private static final Method FOR_NAME;

  static
  {
    Method m = null;
    try
    {
      m = Class.class.getMethod("forName", String.class);
    } catch (NoSuchMethodException ex)
    {
    }
    FOR_NAME = m;
  }

  /**
   * Call a method using reflection.
   *
   * This method creates a stackframe so that caller sensitive methods will
   * execute properly.
   *
   * @param method is the method to call.
   * @param obj is the object to operate on, it will be null if the method is
   * static.
   * @param args the arguments to method.
   * @return the object that results form the invocation.
   * @throws java.lang.Throwable throws whatever type the called method
   * produces.
   */
  @Override
  public Object callMethod(Method method, Object obj, Object[] args)
          throws Throwable
  {
    try
    {
      // Class.forName(String) loads with its caller's loader.  On ART the
      // caller seen through Method.invoke is a boot class, so load with
      // this class's loader, which is what the JDK uses for this call.
      if (method.equals(FOR_NAME))
        return Class.forName((String) args[0], true, Reflector0.class.getClassLoader());
      return method.invoke(obj, args);
    } catch (InvocationTargetException ex)
    {
//      ex.printStackTrace();
      throw ex.getCause();
    }
  }
}
