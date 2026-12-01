package org.jpype;

/**
 *
 * @author nelson85
 */
public class PyExceptionProxy extends RuntimeException
{

  // public: read from org.jpype.internal.Support (a different package).
  public long cls;
  public long value;

  public PyExceptionProxy(long l0, long l1)
  {
    cls = l0;
    value = l1;
  }

}
