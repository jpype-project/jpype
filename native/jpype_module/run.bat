java  ^
   -Djava.util.logging.config.file=logging.properties ^
   -Djpype.nocache=true ^
   -cp target\test-classes ^
   --enable-native-access=org.jpype ^
   --module-path=target\org.jpype-1.8.2.dev0.jar  ^
   --add-modules=org.jpype runner/HelloWorldMain 

