#!/usr/bin/env bash
# Build Thermal HUD without Gradle.  ./build.sh        -> test + build/thermal-hud.apk
#                                     ./build.sh test   -> unit test only
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
BT="$SDK/build-tools/36.1.0"
JAR="$SDK/platforms/android-36/android.jar"
export JAVA_HOME="${JAVA_HOME:-$(brew --prefix openjdk@17)}"
export PATH="$JAVA_HOME/bin:$PATH"
KEYSTORE="${THERMAL_HUD_KEYSTORE:-$HOME/.android/thermal-hud.keystore}"

rm -rf build && mkdir -p build/classes build/test-classes build/dex

# Unit tests: Level, OverlayMatch, CloserPolicy and A11yList are plain Java, so they run on the JDK.
javac -d build/test-classes src/local/thermalhud/Level.java src/local/thermalhud/OverlayMatch.java \
  src/local/thermalhud/CloserPolicy.java src/local/thermalhud/A11yList.java \
  src/local/thermalhud/FrameRate.java \
  test/local/thermalhud/LevelTest.java test/local/thermalhud/OverlayMatchTest.java \
  test/local/thermalhud/CloserPolicyTest.java test/local/thermalhud/A11yListTest.java \
  test/local/thermalhud/FrameRateTest.java
java -cp build/test-classes local.thermalhud.LevelTest
java -cp build/test-classes local.thermalhud.A11yListTest
java -cp build/test-classes local.thermalhud.CloserPolicyTest
java -cp build/test-classes local.thermalhud.FrameRateTest test/fixtures
java -Djava.awt.headless=true -cp build/test-classes local.thermalhud.OverlayMatchTest test/fixtures
[[ "${1:-}" == test ]] && exit 0

javac -Xlint:-options -source 8 -target 8 -bootclasspath "$JAR" -d build/classes \
  $(find src -name '*.java')
"$BT/d8" --release --min-api 34 --lib "$JAR" --output build/dex $(find build/classes -name '*.class')

"$BT/aapt2" compile --dir res -o build/res.zip
"$BT/aapt2" link -o build/unsigned.apk -I "$JAR" --manifest AndroidManifest.xml build/res.zip \
  --min-sdk-version 34 --target-sdk-version 36
(cd build/dex && zip -q ../unsigned.apk classes.dex)
"$BT/zipalign" -f -p 4 build/unsigned.apk build/aligned.apk

if [[ ! -f "$KEYSTORE" ]]; then
  keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android \
    -alias thermalhud -keyalg RSA -keysize 2048 -validity 36500 -dname "CN=Thermal HUD" >/dev/null
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:android --ks-key-alias thermalhud \
  --out build/thermal-hud.apk build/aligned.apk
"$BT/apksigner" verify build/thermal-hud.apk
echo "built build/thermal-hud.apk"
