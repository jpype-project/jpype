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
package org.jpype.ref;

import java.lang.ref.ReferenceQueue;
import java.util.ArrayList;
import java.util.List;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

/**
 * JPypeReferenceSet is pure bookkeeping except for flush(), which calls the
 * native JPypeReferenceNative.removeHostReference for every live entry. That
 * needs a real native cleanup pointer, so flush() is only exercised here with
 * entries whose cleanup is already 0, which return before the native call.
 * Live entries use a fake nonzero cleanup and are never flushed.
 */
public class JPypeReferenceSetNGTest
{

  private final ReferenceQueue<Object> queue = new ReferenceQueue<>();

  private JPypeReference ref(long host, long cleanup)
  {
    return new JPypeReference(queue, new Object(), host, cleanup);
  }

  @Test
  public void testSizeStartsAtZero()
  {
    assertEquals(new JPypeReferenceSet().size(), 0);
  }

  @Test
  public void testAddIgnoresZeroCleanupReferences()
  {
    JPypeReferenceSet set = new JPypeReferenceSet();
    set.add(ref(1L, 0L));
    assertEquals(set.size(), 0);
    assertTrue(set.pools.isEmpty());
  }

  @Test
  public void testRemoveIgnoresZeroCleanupReferences()
  {
    JPypeReferenceSet set = new JPypeReferenceSet();
    // Must return before touching ref.pool, which was never assigned.
    set.remove(ref(1L, 0L));
    assertEquals(set.size(), 0);
  }

  @Test
  public void testAddAndRemove()
  {
    JPypeReferenceSet set = new JPypeReferenceSet();
    JPypeReference a = ref(1L, 99L);
    JPypeReference b = ref(2L, 99L);
    JPypeReference c = ref(3L, 99L);
    set.add(a);
    set.add(b);
    set.add(c);
    assertEquals(set.size(), 3);
    assertEquals(a.index, 0);
    assertEquals(c.index, 2);

    // Removing from the middle moves the tail entry into the hole.
    set.remove(a);
    assertEquals(set.size(), 2);
    assertEquals(a.cleanup, 0L);
    assertEquals(a.pool, -1);
    assertEquals(c.index, 0);
    assertSame(set.pools.get(0).entries[0], c);
    assertEquals(set.pools.get(0).tail, 2);
  }

  /**
   * Filling a pool opens a new one; freeing a slot in the first pool makes it
   * the current pool again once the second fills.
   */
  @Test
  public void testPoolsFillAndReuse()
  {
    JPypeReferenceSet set = new JPypeReferenceSet();
    List<JPypeReference> refs = new ArrayList<>();
    for (int i = 0; i < JPypeReferenceSet.SIZE; ++i)
    {
      JPypeReference r = ref(i + 1, 99L);
      refs.add(r);
      set.add(r);
    }
    assertEquals(set.pools.size(), 1);
    assertNull(set.current);

    set.add(ref(1000L, 99L));
    assertEquals(set.pools.size(), 2);
    assertSame(set.current, set.pools.get(1));

    set.remove(refs.get(5));
    for (int i = 1; i < JPypeReferenceSet.SIZE; ++i)
      set.add(ref(2000L + i, 99L));
    // The second pool is full, so the first pool with a free slot is reused.
    assertSame(set.current, set.pools.get(0));
    assertEquals(set.size(), 2 * JPypeReferenceSet.SIZE - 1);
  }

  /**
   * Seeds a pool directly (add() refuses zero-cleanup entries) so flush()
   * iterates a non-empty pool without reaching the native cleanup call.
   */
  @Test
  public void testFlushSkipsZeroCleanupEntriesAndResetsTail()
  {
    JPypeReferenceSet set = new JPypeReferenceSet();
    JPypeReferenceSet.Pool pool = new JPypeReferenceSet.Pool(0);
    pool.entries[0] = ref(999L, 0L);
    pool.tail = 1;
    set.pools.add(pool);

    set.flush();

    assertEquals(pool.tail, 0);
  }

  @Test
  public void testReferenceEqualityUsesHost()
  {
    JPypeReference a = ref(42L, 1L);
    JPypeReference b = ref(42L, 2L);
    JPypeReference c = ref(43L, 1L);
    assertEquals(a, b);
    assertEquals(a.hashCode(), b.hashCode());
    assertNotEquals(a, c);
    assertNotEquals(a, "not a reference");
  }
}
