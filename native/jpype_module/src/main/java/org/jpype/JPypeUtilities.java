package org.jpype;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.net.URISyntaxException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.function.Predicate;

public class JPypeUtilities
{

  // a functional interface can only re-declare a public non-final method from Object
  // this should end up being an array of equals, hashCode and toString
  private static final Method[] OBJECT_METHODS
          = Arrays.stream(Object.class.getMethods())
                  .filter(m -> !Modifier.isFinal(m.getModifiers()))
                  .toArray(Method[]::new);

  private static final Predicate<Class> isSealed;

  static
  {
    Predicate<Class> result;
    try
    {
      // Plain Method reflection rather than MethodHandles/MethodHandleProxies
      // (which java.lang.invoke exposes) - MethodHandleProxies isn't part
      // of Android's platform API, and Method.invoke() does the same job
      // here without needing it.
      Method m = Class.class.getMethod("isSealed");
      result = c ->
      {
        try
        {
          return (Boolean) m.invoke(c);
        } catch (ReflectiveOperationException e)
        {
          return false;
        }
      };
    } catch (NoSuchMethodException e)
    {
      // if isSealed doesn't exist then neither do sealed classes
      result = c -> false;
    }
    isSealed = result;
  }

  public static Path getJarPath(Class c)
  {
    try
    {
      return Paths.get(c.getProtectionDomain().getCodeSource().getLocation()
              .toURI()).getParent();
    } catch (URISyntaxException ex)
    {
      return null;
    }
  }

  public static Method getFunctionalInterfaceMethod(Class cls)
  {
    if (!cls.isInterface() || cls.isAnnotation() || isSealed.test(cls))
      return null;

    Method result = null;
    for (Method m : cls.getMethods())
    {
      if (Modifier.isAbstract(m.getModifiers()))
      {
        if (isObjectMethodOverride(m))
          continue;

        if (result != null && !equals(m, result))
          return null;

        if (result == null || cls.equals(m.getDeclaringClass()))
          result = m;
      }
    }
    return result;
  }

  /**
   * Check if a method redeclares a public method of java.lang.Object, such as
   * Comparator.equals(Object).  Every object already has an implementation of
   * these, so an implementer of the interface need not supply one.
   */
  public static boolean isObjectMethodOverride(Method m)
  {
    for (Method objectMethod : OBJECT_METHODS)
    {
      if (equals(m, objectMethod))
        return true;
    }
    return false;
  }

  private static boolean equals(Method a, Method b)
  {
    // this should be the fastest possible short circuit
    if (a.getParameterCount() != b.getParameterCount())
      return false;

    if (!a.getName().equals(b.getName()))
      return false;

    // if the return types are different it wouldn't compile
    // parameters must be exactly the same and may not be an extended class
    if (!Arrays.equals(a.getParameterTypes(), b.getParameterTypes()))
      return false;

    // if declared exceptions were different it wouldn't compile
    // if it did compile then it is an override
    return true;
  }

}
