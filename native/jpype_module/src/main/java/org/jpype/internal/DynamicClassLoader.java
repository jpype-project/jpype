// --- file: org/jpype/internal/DynamicClassLoader.java ---
package org.jpype.internal;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UnsupportedEncodingException;
import java.nio.charset.StandardCharsets;
import java.net.MalformedURLException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.URL;
import java.net.URLClassLoader;
import java.net.URLConnection;
import java.nio.file.FileSystems;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.PathMatcher;
import java.nio.file.Paths;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Set;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.net.URLDecoder;
import java.util.HashSet;

/**
 * Class loader for JPype.
 *
 * This is augmented to manage directory resources, allow for late loading, and
 * handling of resources on non-ASCII paths.
 */
public class DynamicClassLoader extends URLClassLoader
{

  static DynamicClassLoader INSTANCE = null;

  static DynamicClassLoader install(DynamicClassLoader loader)
  {
    if (INSTANCE != null)
    {
      System.err.println("Class loader already installed");
      return INSTANCE;
    }
    if (loader == null)
      INSTANCE = new org.jpype.internal.DynamicClassLoader(DynamicClassLoader.getSystemClassLoader());
    else
      INSTANCE = loader;
    return INSTANCE;
  }

  HashMap<String, ArrayList<URL>> map = new HashMap<>();
  int code = 0;

  public DynamicClassLoader(ClassLoader parent)
  {
    super(initial(), parent);
  }

  /**
   * Used to keep the cache up to date.
   *
   * @return
   */
  public int getCode()
  {
    return code;
  }

  /**
   * Special routine for handling non-ascii paths.
   *
   * If we are loaded as the system ClassLoader, then we will use
   * "jpype.class.path" rather than "java.class.path" during the load process.
   * We will move it into the expected place after so no one is the wiser.
   *
   * @return
   */
  private static URL[] initial()
  {
    // Check to see if we have a late loaded path
    String cp = System.getProperty("jpype.class.path");
    if (cp == null)
      return new URL[0];

    try
    {
      cp = URLDecoder.decode(cp, "UTF-8");
    } catch (UnsupportedEncodingException ex)
    {
      // ignored
    }

    ArrayList<URL> path = new ArrayList<>();
    int last = 0;
    int next = 0;

    while (next != -1)
    {
      // Find the parts
      next = cp.indexOf(File.pathSeparator, last);
      String element = (next == -1) ? cp.substring(last) : cp.substring(last, next);
      if (!element.isEmpty())
      {
        try
        {
          URL url = Paths.get(element).toUri().toURL();
          if (url != null)
            path.add(url);
        } catch (MalformedURLException ex)
        {
          System.err.println("Malformed url in classpath skipped " + element);
        }
      }
      last = next + 1;
    }

    // Replace the path
    System.clearProperty("jpype.class.path");
    System.setProperty("java.class.path", cp);
    return path.toArray(new URL[0]);
  }

  // This is required to add a Java agent even if it is already in the path
  @SuppressWarnings("unused")
  private void appendToClassPathForInstrumentation(String path) throws Throwable
  {
    addURL(Paths.get(path).toAbsolutePath().toUri().toURL());
  }

  /**
   * Add a set of jars to the classpath.
   *
   * @param root
   * @param glob
   * @throws IOException
   */
  public void addPaths(Path root, String glob) throws IOException
  {
    final PathMatcher pathMatcher = FileSystems.getDefault().getPathMatcher(glob);

    Files.walkFileTree(root, new SimpleFileVisitor<Path>()
    {

      @Override
      public FileVisitResult visitFile(Path path,
              BasicFileAttributes attrs) throws IOException
      {
        if (pathMatcher.matches(root.relativize(path)))
        {
          URL url = path.toUri().toURL();
          addURL(url);
        }
        return FileVisitResult.CONTINUE;
      }

      @Override
      public FileVisitResult visitFileFailed(Path file, IOException exc)
              throws IOException
      {
        return FileVisitResult.CONTINUE;
      }
    });

  }

  /**
   * Add a path to the loader after the JVM is started.
   *
   * @param path
   * @throws FileNotFoundException
   */
  public void addPath(Path path) throws FileNotFoundException
  {
    try
    {
      if (!Files.exists(path))
        throw new FileNotFoundException(path.toString());
      this.addURL(path.toUri().toURL());
    } catch (MalformedURLException ex)
    {
      // This should never happen
      throw new RuntimeException(ex);
    }
  }

  /**
   * Loads a class from the class loader.
   *
   * @param name is the name of the class with java class notation (using dots).
   * @return the class
   * @throws ClassNotFoundException was not found by the class loader.
   * @throws ClassFormatError if the class byte code was invalid.
   */
  @Override
  public Class<?> findClass(String name) throws ClassNotFoundException, ClassFormatError
  {
    String aname = name.replace('.', '/') + ".class";
    URL url = this.getResource(aname);
    if (url == null)
      return Class.forName(name, false, DynamicClassLoader.class.getClassLoader());
    try
    {
      URLConnection connection = url.openConnection();
      try (InputStream is = connection.getInputStream())
      {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        int bytes;
        byte[] d = new byte[1024];
        while ((bytes = is.read(d, 0, d.length)) != -1)
        {
          buffer.write(d, 0, bytes);
        }

        buffer.flush();
        byte[] data = buffer.toByteArray();
        return defineClass(null, data, 0, data.length);
      }
    } catch (IOException ex)
    {
    }
    throw new ClassNotFoundException(name);
  }

  @Override
  public URL findResource(String name)
  {
    // Check local first
    URL url = super.findResource(name);
    if (url != null)
      return url;

    // Both with and without / should generate the same result
    if (name.endsWith("/"))
      name = name.substring(0, name.length() - 1);
    if (map.containsKey(name))
      return map.get(name).get(0);

    // We have some resource which must be sourced to a particular class loader
    if (name.startsWith("org/jpype/"))
      return getResource("META-INF/versions/0/" + name);
    return null;
  }

  @Override
  public Enumeration<URL> findResources(String name) throws IOException
  {
    ArrayList<URL> out = new ArrayList<>();
    out.addAll(Collections.list(super.findResources(name)));
    // Both with and without / should generate the same result
    if (name.endsWith("/"))
      name = name.substring(0, name.length() - 1);
    if (map.containsKey(name))
      out.addAll(map.get(name));
    return Collections.enumeration(out);
  }

  /**
   * Add a resource to the search.
   *
   * Many jar files lack directory support which is needed for the packaging
   * import.
   *
   * @param name
   * @param url
   */
  public void addResource(String name, URL url)
  {
    if (!this.map.containsKey(name))
      this.map.put(name, new ArrayList<>());
    this.map.get(name).add(url);
  }

  @Override
  public void addURL(URL url)
  {
    // Mark our cache as dirty
    code = code * 98745623 + url.hashCode();

    // add to the search tree
    super.addURL(url);

    // See if it is a path
    Path path;
    try
    {
      path = Paths.get(url.toURI());
    } catch (URISyntaxException ex)
    {
      return;
    }

    // Scan for missing resources
    scanJar(path);
  }

  /**
   * Recreate missing directory entries for Jars that lack indexing.
   *
   * Some jar files are missing the directory entries that prevents us from
   * properly importing their contents. This procedure scans a jar file when
   * loaded to build missing directories.
   *
   * @param path Path to the jar file.
   */
  void scanJar(Path path)
  {
    // Validate the input path
    if (path == null || !Files.exists(path) || Files.isDirectory(path))
      return;

    try (JarFile jarFile = new JarFile(path.toFile()))
    {
      registerEagerServices(jarFile);

      Enumeration<JarEntry> entries = jarFile.entries();
      URI absoluteUri = path.toAbsolutePath().toUri();
      Set<String> directoryEntries = new HashSet<>();

      while (entries.hasMoreElements())
      {
        JarEntry entry = entries.nextElement();
        String entryName = entry.getName();

        // Skip META-INF directory
        if (entryName.startsWith("META-INF/"))
        {
          continue;
        }

        // If the jar already contains directory entries, exit early
        if (entry.isDirectory())
          return;

        // Process the entry name to identify missing directories
        int separatorIndex = 0;
        while (true)
        {
          separatorIndex = entryName.indexOf("/", separatorIndex);
          if (separatorIndex == -1)
            break;

          String directoryName = entryName.substring(0, separatorIndex);
          separatorIndex++;

          // Skip if the directory is already processed
          if (!directoryEntries.add(directoryName))
            continue;

          // Construct the jar URL for the missing directory.  absoluteUri is
          // already percent-encoded; passing it through the multi-argument
          // URI constructor would quote each '%' a second time.
          URL jarUrl = new URL("jar:" + absoluteUri + "!/" + directoryName + "/");
          this.addResource(directoryName, jarUrl);
        }
      }
    } catch (IOException ex)
    {
      // Log the exception for debugging purposes
      System.err.println("Failed to process jar file: " + path);
      ex.printStackTrace();
    }
    // Log the exception for debugging purposes

  }

  /**
   * Services whose registry (unlike a normal ServiceLoader consumer) is
   * populated exactly once and never rescanned, so providers added to the
   * classpath after the registry's first use are otherwise invisible even
   * though the class itself loads fine.
   */
  private static final String[] EAGER_SPI_SERVICES = {
    "java.sql.Driver"
  };

  /**
   * Force-initialize any providers listed under {@link #EAGER_SPI_SERVICES}
   * so their self-registering static initializer runs (the JDBC-mandated
   * pattern every java.sql.Driver implementation follows for compatibility
   * with the pre-JDBC-4 Class.forName("...") loading convention). Called
   * whenever a jar is added to this loader so a driver jar added after the
   * JVM has started still gets picked up by java.sql.DriverManager.
   *
   * @param jf the jar being added.
   */
  private void registerEagerServices(JarFile jf)
  {
    for (String service : EAGER_SPI_SERVICES)
    {
      JarEntry entry = jf.getJarEntry("META-INF/services/" + service);
      if (entry == null)
        continue;
      try (BufferedReader reader = new BufferedReader(
              new InputStreamReader(jf.getInputStream(entry), StandardCharsets.UTF_8)))
      {
        String line;
        while ((line = reader.readLine()) != null)
        {
          int hash = line.indexOf('#');
          if (hash != -1)
            line = line.substring(0, hash);
          line = line.trim();
          if (line.isEmpty())
            continue;
          try
          {
            Class.forName(line, true, this);
          } catch (Throwable ex)
          {
            // Best effort - a provider that fails to initialize here would
            // have failed the same way under normal SPI loading.
          }
        }
      } catch (IOException ex)
      {
        // Malformed provider-configuration file - ignore
      }
    }
  }

}
