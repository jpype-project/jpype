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
package python.datetime;

import java.time.Duration;
import static org.testng.Assert.*;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

public class PyTimeDeltaNGTest extends PyTestHarness
{

  @Test
  public void testAccessors()
  {
    PyTimeDelta td = DateTime.using(context).timeDelta(1, 2, 3);

    assertEquals(td.days(), 1);
    assertEquals(td.seconds(), 2);
    assertEquals(td.microseconds(), 3);
  }

  @Test
  public void testNormalization()
  {
    // Matches CPython: timedelta(seconds=-1) normalizes to
    // days=-1, seconds=86399, microseconds=0.
    PyTimeDelta td = DateTime.using(context).timeDelta(0, -1, 0);

    assertEquals(td.days(), -1);
    assertEquals(td.seconds(), 86399);
    assertEquals(td.microseconds(), 0);
  }

  @Test
  public void testTotalSeconds()
  {
    PyTimeDelta td = DateTime.using(context).timeDelta(1, 2, 3);

    assertEquals(td.totalSeconds(), 86402.000003, 0.0000001);
  }

  @Test
  public void testToDuration()
  {
    PyTimeDelta td = DateTime.using(context).timeDelta(1, 2, 3);

    assertEquals(td.toDuration(), Duration.ofDays(1).plusSeconds(2).plusNanos(3000));
  }

  @Test
  public void testTimeDeltaFromDuration()
  {
    Duration duration = Duration.ofHours(3).plusMillis(500);
    PyTimeDelta td = DateTime.using(context).timeDeltaFromDuration(duration);

    assertEquals(td.totalSeconds(), 3 * 3600 + 0.5, 0.0000001);
  }

  @Test
  public void testCompareTo()
  {
    DateTime factory = DateTime.using(context);
    PyTimeDelta shorter = factory.timeDelta(0, 1, 0);
    PyTimeDelta longer = factory.timeDelta(0, 2, 0);

    assertTrue(shorter.compareTo(longer) < 0);
    assertTrue(longer.compareTo(shorter) > 0);
  }

  @Test
  public void testTimeDeltaFromLargeDuration()
  {
    Duration[] durations =
    {
      Duration.ofSeconds(3_000_000_000L, 123_456_000),
      Duration.ofSeconds(-3_000_000_000L, 5_000),
      Duration.ofDays(999_999_999L),
      Duration.ofSeconds(-1, 1_000)
    };
    for (Duration duration : durations)
    {
      PyTimeDelta td = DateTime.using(context).timeDeltaFromDuration(duration);
      assertEquals(td.toDuration(), duration);
    }
  }
}
