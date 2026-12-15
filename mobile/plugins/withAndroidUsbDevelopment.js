// Limit Android debug HTTP to USB loopback and leave release signing explicit.
const { AndroidConfig, withAndroidManifest, withAppBuildGradle, withAndroidStyles, withDangerousMod } = require("expo/config-plugins");
const fs = require("node:fs");
const path = require("node:path");

const loopback = `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
    <domain-config cleartextTrafficPermitted="true">
        <domain>localhost</domain>
        <domain>127.0.0.1</domain>
    </domain-config>
</network-security-config>
`;

const splashMark = `<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="96dp" android:height="96dp" android:viewportWidth="32" android:viewportHeight="32">
    <path android:fillColor="#00BAF2" android:pathData="M16,2 L5,6.5 V14.8 C5,21.8 9.7,28.1 16,30 C22.3,28.1 27,21.8 27,14.8 V6.5 Z"/>
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF" android:strokeWidth="2.6"
        android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="M11.5,16.2 L14.6,19.3 L21,12.8"/>
</vector>
`;
const splashWindow = `<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:drawable="#081D3F" />
    <item android:drawable="@drawable/shiftshield_splash_mark" android:gravity="center"
        android:width="96dp" android:height="96dp" />
</layer-list>
`;
const splash31 = `<resources>
    <style name="Theme.App.SplashScreen" parent="AppTheme">
        <item name="android:windowSplashScreenBackground">#081D3F</item>
        <item name="android:windowSplashScreenAnimatedIcon">@drawable/shiftshield_splash_mark</item>
        <item name="android:windowBackground">@drawable/shiftshield_splash_window</item>
    </style>
</resources>
`;

module.exports = function withAndroidUsbDevelopment(config) {
  config = withAndroidStyles(config, (mod) => {
    const style = mod.modResults.resources.style.find((item) => item.$.name === "Theme.App.SplashScreen");
    const item = style?.item?.find((entry) => entry.$.name === "android:windowBackground");
    if (!item) throw new Error("Review the Android splash theme before applying the ShiftShield mark.");
    item._ = "@drawable/shiftshield_splash_window";
    return mod;
  });
  config = withAndroidManifest(config, (mod) => {
    AndroidConfig.Manifest.getMainApplicationOrThrow(mod.modResults).$["android:usesCleartextTraffic"] = "false";
    return mod;
  });
  config = withAppBuildGradle(config, (mod) => {
    const stockSigning = /    signingConfigs \{\s*debug \{\s*storeFile file\('debug\.keystore'\)\s*storePassword 'android'\s*keyAlias 'androiddebugkey'\s*keyPassword 'android'\s*\}\s*\}/;
    if (stockSigning.test(mod.modResults.contents)) {
      mod.modResults.contents = mod.modResults.contents
        .replace(stockSigning, "")
        .replace(/^[ \t]*signingConfig signingConfigs\.debug\r?\n/gm, "");
    }
    return mod;
  });
  return withDangerousMod(config, ["android", (mod) => {
    const android = mod.modRequest.platformProjectRoot;
    const res = path.join(android, "app", "src", "main", "res");
    for (const [file, contents] of Object.entries({
      "drawable/shiftshield_splash_mark.xml": splashMark,
      "drawable/shiftshield_splash_window.xml": splashWindow,
      "values-v31/shiftshield_splash.xml": splash31,
    })) {
      const resource = path.join(res, file);
      fs.mkdirSync(path.dirname(resource), { recursive: true });
      fs.writeFileSync(resource, contents);
    }
    for (const variant of ["debug", "debugOptimized"]) {
      const source = path.join(android, "app", "src", variant);
      const manifest = path.join(source, "AndroidManifest.xml");
      if (!fs.existsSync(manifest)) continue;
      const current = fs.readFileSync(manifest, "utf8");
      const resource = "@xml/shiftshield_usb_network";
      if (current.includes("android:networkSecurityConfig=") && !current.includes(resource)) {
        throw new Error("Merge the USB policy with the existing Android network security config.");
      }
      const next = current.includes(resource) ? current : current.replace(
        /<application android:usesCleartextTraffic="true"/,
        `<application android:usesCleartextTraffic="false" android:networkSecurityConfig="${resource}"`,
      );
      if (!next.includes(resource)) throw new Error("Review the custom Android debug manifest before applying USB settings.");
      const xml = path.join(source, "res", "xml");
      fs.mkdirSync(xml, { recursive: true });
      fs.writeFileSync(path.join(xml, "shiftshield_usb_network.xml"), loopback);
      if (next !== current) fs.writeFileSync(manifest, next);
    }
    return mod;
  }]);
};
