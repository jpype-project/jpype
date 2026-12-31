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
package jpype.collection;

/**
 * An ArrayList that refuses to remove a range and refuses to remove a single
 * item, so that clearing a sublist fails after the list has accepted new items
 * and the attempt to take those items out again fails as well.
 */
public class FailingRemoveList extends java.util.ArrayList<Object>
{

  @Override
  protected void removeRange(int from, int to)
  {
    throw new IllegalStateException("removeRange refused");
  }

  @Override
  public Object remove(int index)
  {
    throw new UnsupportedOperationException("remove refused");
  }
}
