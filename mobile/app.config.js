module.exports = ({ config }) => {
  if (process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE !== "true") return config;
  return {
    ...config,
    scheme: config.scheme || "shiftshield",
    plugins: [...(config.plugins ?? []), ["expo-sharing", {
      android: { enabled: true, singleShareMimeTypes: ["text/plain", "image/png", "image/jpeg", "image/webp", "application/pdf"] },
      ios: { enabled: false },
    }]],
  };
};
