/*
 *  Licensed under the Apache License, Version 2.0 (the "License"); you may not
 *  use this file except in compliance with the License. You may obtain a copy of
 *  the License at
 *
 *  http://www.apache.org/licenses/LICENSE-2.0
 *
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
 *  WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
 *  License for the specific language governing permissions and limitations under
 *  the License.
 *
 *  See NOTICE file for details.
 */
package org.jpype.internal;

import java.lang.reflect.Field;
import java.util.List;
import java.util.logging.Logger;
import org.jpype.MainInterpreter;
import static org.testng.Assert.*;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

/**
 * Covers a handful of {@code NativeContext} members that are otherwise only
 * exercised indirectly.
 *
 * <p>
 * {@code NativeContext} has a private constructor and is only ever created
 * as part of standing up a live embedded interpreter (see
 * {@link python.lang.PyTestHarness}), so these tests reach it through the
 * already-running {@code context} field ({@code context.getContext()}),
 * exactly like {@code ProxyTypeBridgeNGTest} does.</p>
 */
public class NativeContextNGTest extends PyTestHarness
{

  @Test
  public void testGetLoggerReturnsMainInterpreterLogger()
  {
    Logger logger = NativeContext.getLogger();
    assertNotNull(logger);
    // See NativeContext: LOGGER = Logger.getLogger(MainInterpreter.class.getName())
    assertEquals(logger.getName(), MainInterpreter.class.getName());
    // Static accessor should always return the same singleton logger.
    assertSame(NativeContext.getLogger(), logger);
  }

  @Test
  public void testAddPostRegistersRunnableInPostHooks() throws Exception
  {
    NativeContext ctx = context.getContext();
    Runnable hook = () ->
    {
    };
    Field postHooksField = NativeContext.class.getDeclaredField("postHooks");
    postHooksField.setAccessible(true);
    @SuppressWarnings("unchecked")
    List<Runnable> postHooks = (List<Runnable>) postHooksField.get(ctx);

    int before = postHooks.size();
    ctx._addPost(hook);
    try
    {
      assertEquals(postHooks.size(), before + 1);
      assertSame(postHooks.get(postHooks.size() - 1), hook);
    } finally
    {
      // Don't leave a dangling reference to a throwaway lambda hanging off
      // the shared, suite-lifetime NativeContext.
      postHooks.remove(hook);
    }
  }

  @Test
  public void testClearInterruptWhenNotInterruptedDoesNotThrow() throws Exception
  {
    NativeContext ctx = context.getContext();
    assertFalse(Thread.currentThread().isInterrupted());
    // Neither x=false nor x=true should throw when there is nothing to clear.
    ctx.clearInterrupt(false);
    ctx.clearInterrupt(true);
    assertFalse(Thread.currentThread().isInterrupted());
  }

  @Test
  public void testClearInterruptClearsPendingInterruptFlag() throws Exception
  {
    NativeContext ctx = context.getContext();
    // Only the main signal-handling thread acknowledges interrupts; on any
    // other thread clearInterrupt() must leave the interrupt alone.
    boolean isMain = Thread.currentThread() == Signal.main;
    Thread.currentThread().interrupt();
    boolean threw = false;
    try
    {
      ctx.clearInterrupt(true);
    } catch (InterruptedException ex)
    {
      threw = true;
    }
    boolean stillInterrupted = Thread.interrupted();
    if (isMain)
    {
      assertTrue(threw, "an interrupt on the main thread must be propagated");
      assertFalse(stillInterrupted, "propagating the interrupt must clear it");
    } else
    {
      assertFalse(threw);
      assertTrue(stillInterrupted, "another thread's interrupt must be left alone");
    }
  }
}
