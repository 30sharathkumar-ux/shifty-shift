import { useEffect } from "react";
import { AppState, Linking } from "react-native";
import { clearSharedPayloads, getSharedPayloads } from "expo-sharing";

import { parseSharedBankAlert } from "./bankAlerts";
import { selectSharedDocument } from "./documentShare";
import type { SelectedSmsShareProps } from "./SelectedSmsShare";

export function SelectedSmsShare({ onSelection, onDocument }: SelectedSmsShareProps) {
  useEffect(() => {
    if (process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE !== "true") return;

    function receiveSelection() {
      try {
        const payloads = getSharedPayloads();
        if (payloads.length === 0) return;
        try {
          const result = parseSharedBankAlert(payloads);
          const document = selectSharedDocument(payloads, result);
          if (document) onDocument(document);
          else if (result) onSelection(result);
        } finally {
          clearSharedPayloads();
        }
      } catch {
        // A build with no share receiver can still import through the paste field.
      }
    }

    const links = Linking.addEventListener("url", ({ url }) => {
      if (url === "shiftshield://expo-sharing") receiveSelection();
    });
    const state = AppState.addEventListener("change", (current) => {
      if (current === "active") receiveSelection();
    });
    receiveSelection();
    return () => {
      links.remove();
      state.remove();
    };
  }, [onSelection, onDocument]);
  return null;
}
