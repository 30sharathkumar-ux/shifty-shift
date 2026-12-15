# Phase 05 · Selected SMS

Open **Income → Inbox → Selected SMS** on Android, iOS or web. Paste one fictional transaction alert or choose **Use sample**. **Preview locally** shows the amount, date, direction and classification. **Approve and queue** sends the displayed financial fields to the selected demo source. The pending item still requires confirmation before it creates a ledger event. **Clear text** and **Discard preview** remove the current selection.

The parser accepts the fictional HDFC, SBI, ICICI and UPI shapes covered in the [fixtures](../mobile/tests/bankAlerts.test.mjs). It also supports the previous fictional fuel, repair, grocery, earnings and payout text. Amounts stay as fixed-point INR strings. Dates include an explicit transaction day and are represented as midnight in Asia/Kolkata. A bank credit or debit starts as a money movement without earnings or expense impact. The user can explicitly classify a bank debit as **Other expense**. A brand name in a message gives no verification claim.

OTP and verification text, spam, balance-only notices, links, failed or pending payments, unsupported attachments and ambiguous formats yield no upload. Paste is an explicit selection from the keyboard. The app clears the text after parsing and retains only the preview or a rejection reason in memory.

## Android share sheet

Android supports a development build that accepts one user-shared `text/plain` message. Enable the flag for both the build and the Metro session. Native sharing is opt-in and paste works with the flag disabled. [Expo sharing configuration](https://docs.expo.dev/versions/v58.0.0/sdk/sharing/) · [Expo development builds](https://docs.expo.dev/develop/development-builds/introduction/)

From the mobile directory after installing the locked dependencies, configure Android Studio, the Android SDK and a device or emulator. On PowerShell run

```powershell
$env:EXPO_PUBLIC_ANDROID_SMS_SHARE = 'true'
npx expo run:android
```

For a later session, start Metro with `npx expo start --dev-client` and the same flag. When switching the share filter on or off, regenerate native files and rebuild the installed app. In a disposable build directory `npx expo prebuild --platform android --clean` regenerates Android from the Expo config. Select a single fictional text from a messaging app and choose **Share → ShiftShield**. The app opens the inbox with the local preview or the rejection reason. Expo Go and the default build support paste. The Android receiver is a native development-build feature.

Dismissing the chooser leaves the app with no selection. Unsupported shares can be discarded and replaced with manually pasted text. Discarding the preview prevents upload. **Disconnect → Stop imports**, or revoking the source consent, cancels queued imports and blocks new uploads and confirmations for that connection. Previously confirmed history follows the ledger's existing rules.

The build declares removal markers for the Android SMS permissions. It uses no SMS runtime prompt, inbox reader, broadcast receiver for messages, accessibility service or notification listener. iOS and web use manual paste. Google Play limits SMS permissions to eligible core functions and reviewed exceptions. The Android share sheet grants only the text the user selects. [Google Play SMS permissions policy](https://support.google.com/googleplay/android-developer/answer/10208820)

## API and verification

`POST /api/v1/inbox/jobs` accepts `kind: "sms"` with the connection ID, fingerprint, INR amount, day, direction, economic type and applicable category or earning source. The server rejects extra fields. It accepts the request only on an active, authorized demo connection. The job uses the existing message queue and shares its leases, retries and revocation behavior. The fingerprint is a local SHA-256 digest of the scoped reference identity or normalized selection when there is no reference. Under one connection, replay produces one evidence record and candidate. Sender, account suffix, reference, balance and original text are excluded from the request.

- Run `npm run test:sms` with Node 22 and `npm run typecheck` from the mobile directory. The parser tests and web export also run in CI.
- Run `python -m pytest -q tests/test_ingestion.py` from backend. The integration test checks the restricted payload, ownership, replay, financial classification and revoke behavior.
- The Chrome fixture run checked that preview, discard and OTP rejection produced zero submissions. The approved request contained only the structured keys. Revocation disabled confirmation. [Local preview screenshot](fixtures/sms-preview.png)
- Expo configuration checks cover both Android share flag values. On-device share delivery could not be exercised in this workspace because the emulator reported insufficient disk space.
