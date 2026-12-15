# Install ShiftShield on a USB-connected Android phone

## Readiness on this Windows host · 15 December 2026

| Check | Observed |
|---|---|
| Android project generation | Completed with the locked Expo SDK's prebuild. The project includes the app module, wrapper, Kotlin entry points, share receiver filters, launcher and splash resources. |
| Java and Gradle wrapper | JBR 21.0.11 ran the cached Gradle 9.4.1 wrapper. |
| Android Studio | The installed executable reports the 2025.2 build series (252). Install a Studio release compatible with AGP 9.2 before syncing. |
| Android SDK | Platform-Tools 37.0.1 works. API 37, Build Tools 37.0.0 and NDK 27.1.12297006 were absent. CMake 3.22.1 was installed. React Native's source build selects CMake 3.30.5. |
| Storage | C: had about 0.27 GiB free at the final SDK and ADB inventory. The SDK downloads, Gradle Sync and compilation were deferred. |
| Device | ADB listed no attached device. APK installation and physical-device validation remain unverified. |

## Numbered setup

1. **Make space and install a compatible Android Studio.** Allow several GiB for the SDK, NDK, Maven caches, and first build. Around 10 GiB free on the build and SDK volume is a useful starting allowance. A USB phone avoids the emulator image and data partition. Use Android Studio Quail 1 (2026.1.1), Panda 4 (2025.3.4), or a newer Stable release whose compatibility table includes AGP 9.2. Keep the project on the bundled Gradle and NPM versions. [Studio and SDK compatibility](https://developer.android.com/build/releases/about-agp)

2. **Install the SDK components.** In Android Studio open **Tools → SDK Manager**. Under **SDK Platforms**, choose Android API 37. Under **SDK Tools → Show Package Details**, install **Android SDK Build-Tools 37.0.0** and **NDK (Side by side) 27.1.12297006**. Keep **Android SDK Platform-Tools**, **Command-line Tools (latest)** and CMake. For React Native's source-build path install CMake 3.30.5 alongside the installed 3.22.1. Accept the displayed licenses. The phone can use any supported version at or above Android 7.0 (API 24). Its OS version is independent of the compile SDK. [SDK Manager](https://developer.android.com/tools/sdkmanager) · [NDK and CMake installation](https://developer.android.com/studio/projects/install-ndk)

   The equivalent SDK installation in PowerShell uses the SDK and JDK already found on this PC.

   ```powershell
   $env:JAVA_HOME = "$env:USERPROFILE\.jdks\jbr-21.0.11"
   $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
   $sdkmanager = Join-Path $env:ANDROID_HOME 'cmdline-tools/latest/bin/sdkmanager.bat'
   & $sdkmanager "--sdk_root=$env:ANDROID_HOME" --licenses
   & $sdkmanager "--sdk_root=$env:ANDROID_HOME" 'platforms;android-37' 'build-tools;37.0.0' 'ndk;27.1.12297006' 'cmake;3.30.5' 'platform-tools'
   ```

3. **Check project dependencies.** Run from the actual repository directory below. Node 24.13.0 is already installed here. Node 22.24.0 is the repository baseline. The current workspace already has an installed mobile dependency tree and backend virtual environment. Run installs only if those are missing or the lockfile changes.

   ```powershell
   Set-Location 'C:\Users\30sha\Downloads\ShiftShield-main\ShiftShield-main'
   .\scripts\android-qa\Test-AndroidPrerequisites.ps1 -ListDevices
   ```

   For a new checkout with Python 3.12, from the repository root run:

   ```powershell
   py -3.12 -m venv backend\.venv
   .\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   npm.cmd --prefix mobile ci
   .\scripts\android-qa\Prepare-AndroidProject.ps1
   ```

   The prepare script preserves an existing native tree. The included version was prebuilt with sharing enabled. If native config or dependencies change later, sync those changes deliberately with Expo prebuild in a reviewed QA copy. [Expo local builds](https://docs.expo.dev/guides/local-app-development/)

4. **Open the Gradle project.** In Studio choose **Open** and select exactly:

   ```text
   C:\Users\30sha\Downloads\ShiftShield-main\ShiftShield-main\mobile\android
   ```

   Go to **File → Settings → Build, Execution, Deployment → Build Tools → Gradle**. Use the project's wrapper and select **Add JDK** if necessary. Point it to `C:\Users\30sha\.jdks\jbr-21.0.11`. Select **Sync Project with Gradle Files**. Approve the known project if Studio asks whether you trust it. Allow the first sync to fetch dependencies once space is available. [Android Gradle JDK settings](https://developer.android.com/build/jdks) · [AGP 9.2 compatibility](https://developer.android.com/build/releases/agp-9-2-0-release-notes)

5. **Connect your unlocked phone.** On the phone open **Settings → About phone** and tap **Build number** seven times. The exact menu depends on the phone. Open **Developer options**, enable **USB debugging**, plug in a USB data cable and approve this computer's RSA prompt. Run the prerequisite command with `-ListDevices` again. The phone should show as `device`. [Android physical-device setup](https://developer.android.com/studio/run/device.html)

6. **Start QA and forward both ports.** From the repository root run:

   ```powershell
   .\scripts\android-qa\Start-AndroidQa.ps1
   ```

   The command checks the phone, reverses TCP 8081 and 8002, and starts the two services with logs under `.qa/logs`. With multiple phones use `-Serial 'YOUR_ADB_SERIAL'`. To start services before connecting the phone use `-SkipDevice` and later run the device script below. Alternatively, use two foreground terminals for visible logs and a third terminal for ADB:

   ```powershell
   # Terminal 1 at the repository root
   .\scripts\android-qa\Start-QaBackend.ps1
   # Terminal 2 at the repository root
   .\scripts\android-qa\Start-AndroidMetro.ps1
   # Terminal 3 at the repository root
   .\scripts\android-qa\Connect-AndroidDevice.ps1
   ```

   FastAPI uses `127.0.0.1:8002` and Metro uses `127.0.0.1:8081`. The Metro script sets `EXPO_PUBLIC_API_BASE_URL=http://127.0.0.1:8002/api/v1` and `EXPO_PUBLIC_ANDROID_SMS_SHARE=true`. The QA backend ignores dotenv, uses `.qa/android-phone.sqlite3` and keeps external providers disabled or simulated. Android debug cleartext is limited to loopback. The release manifest explicitly disables cleartext. [ADB](https://developer.android.com/tools/adb) · [Expo public environment variables](https://docs.expo.dev/guides/environment-variables/) · [Android network security configuration](https://developer.android.com/privacy-and-security/security-config)

7. **Install and run.** Use the **app** Run configuration and **debug** build variant in Studio. Choose your phone from the target list and press the green **Run** button. Accept the debug installation if Android asks. In the ShiftShield development launcher, pick the Metro project. If prompted for its URL, enter `http://127.0.0.1:8081`. With Metro in a foreground terminal you can also press **a** after the app has been installed and the ports are reversed.

8. **Open Logcat and iterate.** In Studio choose **View → Tool Windows → Logcat**, select the phone and filter with `package:com.shiftshield.app`. For JavaScript edits keep Metro running and use Fast Refresh, the developer menu's **Reload**, or **r** in Metro. Restart Metro when its environment changes. Changes to Kotlin, the manifest or native modules require a rebuild. [Expo development loop](https://docs.expo.dev/guides/local-app-development/)

## Verification on this host

| Command or check | Result |
|---|---|
| `node node_modules/expo/bin/cli prebuild --platform android --no-install --no-clean --skip-dependency-update react,react-native` from `mobile` with Android sharing enabled | Generated the native project. Expo warned that `expo-system-ui` would be needed to apply the light UI style preference. |
| `.\gradlew.bat --offline --version` from `mobile/android` with the JBR above | Gradle 9.4.1 started. Gradle Sync and APK compilation remain pending. |
| `.\scripts\android-qa\Start-QaBackend.ps1 -SeedOnly`, twice | Applied migrations through `0011_work_sessions` and preserved fixture counts on rerun. |
| QA API and Metro loopback smoke | The API returned three personas, two distinct 850 INR receipts with evidence counts of three and one, the 400 INR settlement difference, historical rates of 100 and 150 INR/hour, and six simulated opportunities. Metro returned `packager-status:running`. |
| `npm.cmd --prefix mobile test` and `npm.cmd --prefix mobile run typecheck` | 33 tests passed on Node 24.13.0. TypeScript passed. |
| `.\.venv\Scripts\python.exe -m pytest -q -W error tests/test_auth_security.py tests/test_gmail_connector.py tests/test_ingestion.py tests/test_shared_documents.py tests/test_ledger_migration.py` from `backend` | 45 passed, two PostgreSQL-only tests skipped. |

## Project pins

| Component | Version or configuration |
|---|---|
| Expo SDK and React Native | Expo 58.1.3, React Native 0.88.2, React 19.3.0 |
| Native client libraries | expo-dev-client 58.0.23, expo-sharing 58.0.24, expo-document-picker 58.0.5, expo-status-bar 58.0.6, react-native-svg 15.16.0 |
| Autolinking | expo-modules-autolinking 58.1.0 plus locked transitive Expo modules |
| Node and npm on this host | Node 24.13.0, npm 11.6.2. Node 22.24.0 remains the baseline. |
| Android Gradle Plugin and wrapper | AGP 9.2.1 from React Native, Gradle 9.4.1 from Expo |
| Kotlin | React Native catalog and Expo fallback 2.2.0. AGP 9.2 documents a 2.2.10 minimum KGP. Gradle's own embedded Kotlin is 2.3.0. The app's resolved KGP still needs Gradle Sync verification. |
| Android compile, target and minimum | 37, 36 and 24 from the bundled catalog |
| Android Build Tools and NDK | 37.0.0 and 27.1.12297006 from the bundled catalog |

[Phone testing guide](PHONE_TESTING_GUIDE.md) · [Feature test matrix](FEATURE_TEST_MATRIX.md) · [Troubleshooting](BUILD_TROUBLESHOOTING.md)
