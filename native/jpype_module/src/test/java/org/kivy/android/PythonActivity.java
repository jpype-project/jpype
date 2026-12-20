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
package org.kivy.android;

import java.io.ByteArrayInputStream;
import java.io.FileNotFoundException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * Stand-in for the Kivy/python-for-android activity, which
 * JPypePackageManager reaches by reflection to read assets on Android.
 *
 * Only the shape used by that reflection is reproduced: a static mActivity
 * whose getAssets() returns an object with an open(String) method.
 */
public class PythonActivity
{

  public static Object mActivity;

  /**
   * An activity whose asset manager serves the given name to contents map.
   */
  public static class Activity
  {

    public final AssetManager assets = new AssetManager();

    public AssetManager getAssets()
    {
      return assets;
    }
  }

  /**
   * An activity without getAssets(), so the reflective lookup fails.
   */
  public static class BrokenActivity
  {
  }

  public static class AssetManager
  {

    public final Map<String, String> files = new HashMap<>();

    public InputStream open(String name) throws FileNotFoundException
    {
      String contents = files.get(name);
      if (contents == null)
        throw new FileNotFoundException(name);
      return new ByteArrayInputStream(contents.getBytes(StandardCharsets.UTF_8));
    }
  }
}
