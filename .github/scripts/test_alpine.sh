#!/bin/sh
# Test JPype on Alpine (musl): install the sdist from dist/, then run the test
# suite with run_wheel_tests.py.  Runs in a python:<version>-alpine container
# with the checkout as the working directory (the "alpine" job of build.yml):
#
#     docker run --rm -v "$PWD:/w" -w /w -e JDK=11 python:3.11-alpine \
#         sh .github/scripts/test_alpine.sh [pytest args...]
#
# The test jars are expected in lib/ (the test-jars action); otherwise
# run_wheel_tests.py fetches them with ivy.
set -eu
: "${JDK:?set JDK to the major version of the JDK, e.g. 11}"
project=$(pwd)
jdk=/usr/lib/jvm/java-$JDK-openjdk

apk add --no-cache build-base cmake samurai "openjdk$JDK-jdk" apache-ant
# apache-ant may pull in another JDK; use the one asked for.  musl doesn't
# reuse the libjvm.so that JPype loads by path for the one libjava.so needs
# by name, so it must be on LD_LIBRARY_PATH (doc/install.rst, #1602).
export JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" LD_LIBRARY_PATH="$jdk/lib/server"
export PIP_ROOT_USER_ACTION=ignore PIP_DISABLE_PIP_VERSION_CHECK=1

python -m pip install -v dist/*.tar.gz
# Not from the checkout, so that jpype is imported from site-packages.
cd /tmp
exec python "$project/.github/scripts/run_wheel_tests.py" "$project" "$@"
