# Android build and connection troubleshooting

## Build host

| Symptom | What to check |
|---|---|
| Studio reports an incompatible AGP | Open **Help → About**. This host's Studio executable reports build series 252 (2025.2). Install a compatible release that supports AGP 9.2 and API 37, then open the generated Android folder again. [Studio compatibility](https://developer.android.com/build/releases/about-agp) |
| SDK location missing | Find the SDK location in **Tools → SDK Manager**. Let Studio generate `mobile/android/local.properties` on this PC, or set `ANDROID_HOME` to the SDK. The local file is ignored by Git. |
| Failed to find target android-37 or Build Tools 37.0.0 | Install those exact packages in SDK Manager. Keeping API 36 installed is fine. The phone does not need API 37. |
| NDK or CMake not found | Show package details in **SDK Tools** and install NDK **27.1.12297006** and the requested side-by-side CMake. The RN source path defaults to **3.30.5**. If a module requests **3.22.1**, it can remain installed alongside it. [SDK component setup](https://developer.android.com/studio/projects/install-ndk) |
| Java or Kotlin Gradle errors | Select the tested JBR 21.0.11 as the Gradle JDK and use the generated wrapper. Retry sync after SDK installation. Gradle's embedded Kotlin and the Android Kotlin Gradle plugin are separate versions. If sync emits a specific KGP conflict, save that dependency error before changing the catalog or Expo versions. |
| Node not found in Gradle | Confirm `node -v` in PowerShell, use a supported version, and restart Studio after changing PATH so the Gradle process inherits it. |
| Disk space error or Gradle daemon disappears | Check free space on the SDK, Gradle cache and workspace volumes. The previous build exhausted C: and the Android QA check still found about 0.27 GiB free. Use a larger volume or free space you control. Start with the SDK packages and sync in this guide once there is adequate room. |
| Offline plugin or Maven cache error | Wrapper version check can work without Maven dependencies. First real sync needs access to the repositories in the generated Gradle files. Inspect the first dependency URL or artifact in the error. |
| Prebuild warns about `expo-system-ui` | The optional package controls native use of the light style preference. The current lockfile keeps its existing modules. The generated launcher and splash resources are present. |
| Studio offers to upgrade AGP or Gradle | Use a compatible Studio version with the bundled versions. Avoid changing the wrapper and app dependencies to resolve an IDE-only compatibility issue. |
| Install reports `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | An existing build has a different signing key. Use the original key, or back up any needed phone data and explicitly uninstall just the old ShiftShield build before using Run. Uninstalling removes that app's device-local data. |
| SDK directory path or CMake reports long path issues | A shorter build workspace on a drive with adequate room can help. Preserve the whole repository so Android still sees `../node_modules`. Inspect the exact Ninja/CMake version in the failure. |

Lightweight checks without compiling:

```powershell
.\scripts\android-qa\Test-AndroidPrerequisites.ps1 -ListDevices
$env:JAVA_HOME = "$env:USERPROFILE\.jdks\jbr-21.0.11"
Set-Location mobile\android
.\gradlew.bat --offline --version
```

After SDK installation and adequate space, use Studio **Sync Project with Gradle Files**. For the CLI equivalent of the debug compile, run `.\gradlew.bat :app:assembleDebug` from `mobile/android` with the same JDK. A successful build produces the debug APK under `mobile/android/app/build/outputs/apk/debug`. Installation and launch still need the authorized phone.

## Phone and USB

Let the phone stay unlocked while you authorize the PC. Try a data cable and a direct USB port. Windows sometimes needs the device manufacturer's ADB driver. Check **Device Manager** and use the official link for that manufacturer. [Android USB driver guidance](https://developer.android.com/studio/run/oem-usb)

```powershell
$adb = Join-Path "$env:LOCALAPPDATA\Android\Sdk" 'platform-tools/adb.exe'
& $adb devices -l
# Substitute the phone serial when there is more than one ADB target.
& $adb -s 'YOUR_ADB_SERIAL' reverse tcp:8081 tcp:8081
& $adb -s 'YOUR_ADB_SERIAL' reverse tcp:8002 tcp:8002
& $adb -s 'YOUR_ADB_SERIAL' reverse --list
```

- **unauthorized** means the phone has not approved the host RSA key. Reconnect and approve the prompt.
- **offline** means the connection has not completed. Unlock, reconnect, and check the cable or driver.
- **No device** means ADB can run but cannot see a USB debugging device.
- If the phone drops the reverse rules on reconnect, run `Connect-AndroidDevice.ps1` again.

## App cannot connect

1. Check the host responses. Metro returns `packager-status:running`. Health shows `ShiftShield Android QA` and mock payout mode.

   ```powershell
   curl.exe http://127.0.0.1:8081/status
   curl.exe http://127.0.0.1:8002/api/v1/health
   Get-NetTCPConnection -LocalPort 8002,8081 -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
   ```

2. Check the reverse mappings and the development launcher's Metro URL. Use `http://127.0.0.1:8081` on the phone after reversing. The generated debug network config allows localhost and 127.0.0.1. Leave release HTTPS and authentication unchanged.
3. Check that Metro was started with the QA script to embed `http://127.0.0.1:8002/api/v1` and the Android share flag. If a different server or cached bundle is loaded, stop the old Metro and run `Start-AndroidMetro.ps1 -Clear`, then reload the app.
4. If a port is already in use, inspect its process from the command above. Stop only the known QA terminals or the confirmed QA listener processes. The combined script reports launcher PIDs and writes its log paths under `.qa/logs`.
5. If session authentication fails after a backend restart, do a full dev-client reload. The local signing key is process-local and restarting invalidates the previous session.
6. For share-sheet failures, check that the installed binary was built from the supplied Android directory and that the same flag is enabled in Metro. Share one selected text or one supported file. Inspect the **Merged Manifest** in Studio and **Logcat** after the build. The generated source manifest has removal markers for restricted SMS permissions.

See the [numbered setup](ANDROID_STUDIO_SETUP.md) and [manual test guide](PHONE_TESTING_GUIDE.md).
