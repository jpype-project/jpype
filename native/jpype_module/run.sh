java  \
    -Djava.util.logging.config.file=logging.properties  \
    -Djpype.nocache=true \
    -Dpython.executable=python3.12  \
    -Dpython.config.home=/usr  \
    -Djpype.path=../..  \
    -cp target/test-classes/  \
    --enable-native-access=org.jpype \
    --module-path=target/org.jpype-1.8.2.dev0.jar  \
    --add-modules=org.jpype runner/HelloWorldMain \

