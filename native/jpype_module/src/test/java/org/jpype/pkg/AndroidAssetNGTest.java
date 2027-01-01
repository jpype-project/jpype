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
package org.jpype.pkg;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import org.kivy.android.PythonActivity;
import static org.testng.Assert.*;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;

/**
 * Drives the Android asset lookup in JPypePackageManager on the desktop
 * through the stand-in org.kivy.android.PythonActivity from the test
 * sources. The lookup caches its results in static fields, which are reset
 * around every test.
 */
@Test(singleThreaded = true)
public class AndroidAssetNGTest
{

  private static final String LIST = "jpype-android-packages.txt";

  @BeforeMethod
  @AfterMethod
  public void reset() throws Exception
  {
    PythonActivity.mActivity = null;
    set("androidAssetManager", null);
    set("androidAssetManagerResolved", false);
    set("androidPackageNames", null);
    set("androidPackageNamesLoaded", false);
  }

  private static void set(String name, Object value) throws Exception
  {
    Field f = JPypePackageManager.class.getDeclaredField(name);
    f.setAccessible(true);
    f.set(null, value);
  }

  private static Object get(String name) throws Exception
  {
    Field f = JPypePackageManager.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
  }

  private static boolean isPackageAsset(String path) throws Exception
  {
    Method m = JPypePackageManager.class.getDeclaredMethod("isPackageAsset", String.class);
    m.setAccessible(true);
    return (Boolean) m.invoke(null, path);
  }

  private static String read(InputStream is) throws Exception
  {
    try (BufferedReader r = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8)))
    {
      return r.readLine();
    }
  }

  @Test
  public void testActivityNotStartedIsNotCached() throws Exception
  {
    // The activity class exists but mActivity is not set yet.
    assertNull(JPypePackageManager.openAndroidAsset("anything"));
    assertFalse(isPackageAsset("com/example"));
    assertEquals(get("androidAssetManagerResolved"), false);
    assertEquals(get("androidPackageNamesLoaded"), false);

    // Once the activity starts, a later call succeeds.
    PythonActivity.Activity activity = new PythonActivity.Activity();
    activity.assets.files.put("hello.txt", "hi");
    PythonActivity.mActivity = activity;
    assertEquals(read(JPypePackageManager.openAndroidAsset("hello.txt")), "hi");
    assertEquals(get("androidAssetManagerResolved"), true);
  }

  @Test
  public void testOpenMissingAssetReturnsNull()
  {
    PythonActivity.mActivity = new PythonActivity.Activity();
    assertNull(JPypePackageManager.openAndroidAsset("missing.txt"));
  }

  @Test
  public void testPackageListAsset() throws Exception
  {
    PythonActivity.Activity activity = new PythonActivity.Activity();
    activity.assets.files.put(LIST, "com.example\n\n  com.example.sub  \n");
    PythonActivity.mActivity = activity;

    assertTrue(isPackageAsset("com/example"));
    assertTrue(isPackageAsset("com/example/sub"));
    assertFalse(isPackageAsset("com/other"));
    assertEquals(get("androidPackageNamesLoaded"), true);

    // The list is read once and then cached.
    activity.assets.files.remove(LIST);
    assertTrue(isPackageAsset("com/example"));
  }

  @Test
  public void testMissingPackageListIsPermanent() throws Exception
  {
    PythonActivity.mActivity = new PythonActivity.Activity();
    assertFalse(isPackageAsset("com/example"));
    assertEquals(get("androidPackageNamesLoaded"), true);
    assertNull(get("androidPackageNames"));
  }

  @Test
  public void testActivityWithoutAssetsResolvesToNull() throws Exception
  {
    PythonActivity.mActivity = new PythonActivity.BrokenActivity();
    assertNull(JPypePackageManager.openAndroidAsset("anything"));
    assertEquals(get("androidAssetManagerResolved"), true);
    assertNull(get("androidAssetManager"));
  }

  @Test
  public void testAssetManagerWithoutOpenReturnsNull() throws Exception
  {
    set("androidAssetManager", new Object());
    set("androidAssetManagerResolved", true);
    assertNull(JPypePackageManager.openAndroidAsset("anything"));
    assertFalse(isPackageAsset("com/example"));
    assertEquals(get("androidPackageNamesLoaded"), true);
  }
}
