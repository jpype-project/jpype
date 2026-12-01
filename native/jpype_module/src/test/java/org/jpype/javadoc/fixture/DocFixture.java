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
package org.jpype.javadoc.fixture;

import java.io.IOException;
import java.util.List;

/**
 * A class whose javadoc exercises the extractor, transformer and renderer.
 * <p>
 * It uses <b>bold</b>, <i>italic</i>, <em>emphasis</em>, {@code inline code},
 * a link to {@link DocOther}, a member link to {@link #compute(int, String)}
 * and an entity &amp; a non-breaking&nbsp;space.
 *
 * <ul>
 * <li>first bullet</li>
 * <li>second bullet with {@code code}</li>
 * </ul>
 *
 * <ol>
 * <li>first step</li>
 * <li>second step</li>
 * </ol>
 *
 * <pre>
 *   int x = 1;
 *   x += 2;
 * </pre>
 *
 * <pre>{@code
 *   List<String> list = new ArrayList<>();
 * }</pre>
 *
 * <blockquote>A quoted remark.</blockquote>
 *
 * <dl>
 * <dt>Term</dt>
 * <dd>Definition</dd>
 * </dl>
 *
 * <h2>A heading</h2>
 * Text after a line<br>break.
 * <hr>
 * <table>
 * <caption>A table</caption>
 * <tr><th>Key</th><th>Value</th></tr>
 * <tr><td>a</td><td>1</td></tr>
 * </table>
 *
 * @param <T> the element type
 * @author Fixture Author
 * @version 1.0
 * @since 1.2
 * @see DocOther
 * @see <a href="https://example.invalid/">an external page</a>
 */
public class DocFixture<T> implements Comparable<DocFixture<T>>
{

  /**
   * The answer to everything.
   *
   * @see #compute(int, String)
   */
  public static final int ANSWER = 42;

  /**
   * A mutable value.
   */
  public String name;

  /**
   * Creates an empty fixture.
   */
  public DocFixture()
  {
  }

  /**
   * Creates a named fixture.
   *
   * @param name the name to use.
   * @throws IllegalArgumentException if the name is empty.
   */
  public DocFixture(String name)
  {
    this.name = name;
  }

  /**
   * Computes something.
   * <p>
   * The result of {@link DocOther#helper()} is not used.
   *
   * @param count how many times, see {@link #ANSWER}.
   * @param label a label for the result.
   * @return the computed value.
   * @throws IOException if reading fails.
   * @throws IllegalStateException if the fixture is closed.
   * @since 1.3
   */
  public int compute(int count, String label) throws IOException
  {
    return count;
  }

  /**
   * Computes with no label.
   *
   * @param count how many times.
   * @return the computed value.
   */
  public int compute(int count)
  {
    return count;
  }

  /**
   * Collects values.
   *
   * @param <R> the result type.
   * @param values the values to collect.
   * @return the collected values.
   * @deprecated use {@link #compute(int)} instead.
   */
  @Deprecated
  @SafeVarargs
  public final <R> List<R> collect(R... values)
  {
    return null;
  }

  /**
   * {@inheritDoc}
   */
  @Override
  public int compareTo(DocFixture<T> o)
  {
    return 0;
  }

  /**
   * Returns a string.
   *
   * @implNote This is a note for implementors.
   * @apiNote This is a note for callers.
   * @implSpec This is required of implementors.
   */
  @Override
  public String toString()
  {
    return "DocFixture";
  }
}
