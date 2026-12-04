#!/bin/sh

# Script for testing coverage locally
PYTHON=python
PIP="python -m pip"
./resolve.sh
$PYTHON setup.py test_java
$PIP install gcovr pytest-cov jedi
$PYTHON setup.py --enable-coverage --enable-build-jar build_ext --inplace
$PYTHON -m pytest -rsx -v test/jpypetest \
	--cov-report=xml:coverage_py.xml \
	--cov-report=html:build/coverage/python \
	--cov=jpype \
	--classpath="build/classes" --jacoco --checkjni
java -jar lib/org.jacoco.cli-0.8.5-nodeps.jar report build/coverage/jacoco.exec \
	--classfiles build/classes/ \
	--html build/coverage/java \
	--sourcefiles native/jpype_module/src/main/java
mkdir build/coverage/cpp
gcovr -r . --html-details -o build/coverage/cpp/jpype.html --exclude-unreachable-branches --exclude-throw-branches

# Java unit tests (no Python needed); report in native/jpype_module/target/site/jacoco
mvn -B -f native/jpype_module/pom.xml test
