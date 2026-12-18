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
package jpype.method;

import jdk.internal.reflect.CallerSensitive;

/**
 * Caller sensitive methods need special handling.
 *
 * So we need to test each possible path (different return types and arguments).
 *
 * We will pretend our methods are also CallerSensitive.
 */
public class Caller
{

  @CallerSensitive
  public static Object callObjectStatic()
  {
    return new Caller();
  }

  @CallerSensitive
  public Object callObjectMember()
  {
    return new Caller();
  }

  @CallerSensitive
  public static void callVoidStatic()
  {
  }

  @CallerSensitive
  public void callVoidMember()
  {
  }

  @CallerSensitive
  public static int callIntegerStatic()
  {
    return 123;
  }

  @CallerSensitive
  public int callIntegerMember()
  {
    return 123;
  }

  @CallerSensitive
  public Object callArgs(Object a, Object b)
  {
    return b;
  }

  @CallerSensitive
  public int callArg1(int a)
  {
    return a;
  }

  @CallerSensitive
  public Object callVarArgs(Object a, Object... b)
  {
    return b;
  }

  // One member per primitive type, for argument boxing and return
  // unboxing through the reflective call.
  @CallerSensitive
  public boolean callBoolean(boolean v)
  {
    return !v;
  }

  @CallerSensitive
  public byte callByte(byte v)
  {
    return (byte) (v + 1);
  }

  @CallerSensitive
  public char callChar(char v)
  {
    return (char) (v + 1);
  }

  @CallerSensitive
  public short callShort(short v)
  {
    return (short) (v + 1);
  }

  @CallerSensitive
  public long callLong(long v)
  {
    return v + 1;
  }

  @CallerSensitive
  public float callFloat(float v)
  {
    return v * 2;
  }

  @CallerSensitive
  public double callDouble(double v)
  {
    return v * 2;
  }

  @CallerSensitive
  public static long callLongStatic(long v)
  {
    return v + 1;
  }

  @CallerSensitive
  public int[] callArray(int[] v)
  {
    return v;
  }

  @CallerSensitive
  public void callThrows(String message)
  {
    throw new IllegalStateException(message);
  }

  public Class callStackWalker1()
  {
    return StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE).getCallerClass();
  }

  @CallerSensitive
  public Class callStackWalker2()
  {
    return StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE).getCallerClass();
  }

};
