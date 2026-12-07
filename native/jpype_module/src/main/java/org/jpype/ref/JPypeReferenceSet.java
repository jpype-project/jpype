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

import java.util.ArrayList;

/**
 *
 * @author nelson85
 */
public class JPypeReferenceSet
{

  static final int SIZE = 256;
  ArrayList<Pool> pools = new ArrayList<>();
  Pool current;
  private int items;
  // Set by flush(): later references are refused, for the caller to release.
  private boolean closed;

  JPypeReferenceSet()
  {
  }

  int size()
  {
    return items;
  }

  /**
   * Add a reference to the set.
   *
   * This should be O(1).
   *
   * @param ref
   */
  /**
   * Adds a reference.
   *
   * @return false if the set was flushed, in which case the caller still
   * owns the reference and must release it.
   */
  synchronized boolean add(JPypeReference ref)
  {
    if (ref.cleanup == 0)
      return true;
    if (closed)
    {
      // Not tracked: the worker must not release it as well.
      ref.cleanup = 0;
      return false;
    }

    this.items++;
    if (current == null)
    {
      current = new Pool(pools.size());
      pools.add(current);
    }

    if (current.add(ref))
    {
      // It is full
      current = null;

      // Find a free pool
      for (Pool pool : pools)
      {
        if (pool.tail < SIZE)
        {
          current = pool;
          return true;
        }
      }
    }
    return true;
  }

  /**
   * Accepts references again after a flush().
   */
  synchronized void open()
  {
    closed = false;
  }

  /**
   * Remove a reference from the set.
   *
   * @param ref
   */
  /**
   * Removes a reference.
   *
   * @return its cleanup function, which the caller now owns, or 0 if it was
   * already removed or released by flush().
   */
  synchronized long remove(JPypeReference ref)
  {
    long cleanup = ref.cleanup;
    if (cleanup == 0)
      return 0;
    pools.get(ref.pool).remove(ref);
    this.items--;
    ref.cleanup = 0;
    ref.pool = -1;
    return cleanup;
  }

  /**
   * Release all resources.
   *
   * This is triggered by shutdown to release an current Python references that
   * are being held.
   *
   */
  void flush()
  {
    // Taken under the lock and released outside it: releasing takes the
    // GIL, and a Python thread holding the GIL may be waiting in add().
    // A worker still running releases only what it removes first, so each
    // reference is released once.  Once flushed the set refuses new
    // references, so none is left behind.
    long[] hosts;
    long[] cleanups;
    int n = 0;
    synchronized (this)
    {
      closed = true;
      hosts = new long[items];
      cleanups = new long[items];
      for (Pool pool : pools)
      {
        for (int i = 0; i < pool.tail; ++i)
        {
          JPypeReference ref = pool.entries[i];
          long cleanup = ref.cleanup;
          // Sanity check to prevent calling cleanup on a null pointer
          if (cleanup == 0)
            continue;
          ref.cleanup = 0;
          ref.pool = -1;
          if (n == hosts.length)
          {
            hosts = java.util.Arrays.copyOf(hosts, n * 2 + 1);
            cleanups = java.util.Arrays.copyOf(cleanups, n * 2 + 1);
          }
          hosts[n] = ref.hostReference;
          cleanups[n] = cleanup;
          n++;
        }
        pool.tail = 0;
      }
      items = 0;
      current = null;
    }
    for (int i = 0; i < n; ++i)
      JPypeReferenceNative.removeHostReference(hosts[i], cleanups[i]);
  }

//<editor-fold desc="internal" defaultstate="collapsed">
  static class Pool
  {

    JPypeReference[] entries = new JPypeReference[SIZE];
    int tail;
    int id;

    Pool(int id)
    {
      this.id = id;
    }

    boolean add(JPypeReference ref)
    {
      ref.pool = id;
      ref.index = tail;
      entries[tail++] = ref;
      return (tail == entries.length);
    }

    void remove(JPypeReference ref)
    {
      entries[ref.index] = entries[--tail];
      entries[ref.index].index = ref.index;
    }
  }
//</editor-fold>
}
