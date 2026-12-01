#!/bin/bash
# Runs every project/benchmark/graalpy/*.py benchmark sequentially (never
# concurrently -- each GraalPy/Truffle runtime needs 1GB+ and concurrent
# runs can exhaust RAM on a small machine) with a capped JVM heap, logging
# each script's stdout/stderr to its own file next to its CSV output.
#
# GRAALVM_DIR must point at the GraalVM CE JDK (see pom.xml's version-pin
# comment).  It is used regardless of JAVA_HOME: an ordinary JDK (e.g.
# Temurin) has no bundled libgraal, and running under it silently falls
# back to an interpreter-only "fallback runtime", defeating the point of
# this comparison.
set -u
: "${GRAALVM_DIR:?set GRAALVM_DIR to the GraalVM CE 25.0.2 JDK directory}"
export JAVA_HOME="$GRAALVM_DIR"
cd "$(dirname "$0")"
CP="target/classes:target/lib/*:../../../test/classes:../../../test/harness"
LOGDIR="run_logs"
mkdir -p "$LOGDIR"

FILES="int.py double.py strings.py object.py dispatch.py proxy.py array_flat.py array_multidim.py array_ragged.py array_noncontig.py array_shape.py"

for f in $FILES; do
    echo "=== running $f ==="
    "$JAVA_HOME/bin/java" -Xmx3g -Dpolyglot.engine.CompilerThreads=2 \
        --enable-native-access=ALL-UNNAMED -cp "$CP" \
        org.jpype.bench.graalpy.Bench "$f" > "$LOGDIR/${f%.py}.log" 2>&1
    echo "=== $f exit code: $? ==="
done
echo "=== ALL DONE ==="
