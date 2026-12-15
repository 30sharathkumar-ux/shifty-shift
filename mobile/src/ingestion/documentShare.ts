import type { SharePayload } from "expo-sharing";
import type { AlertResult } from "./bankAlerts";
import type { SharedDocument } from "./SelectedSmsShare";

export const documentTypes = ["application/pdf", "image/png", "image/jpeg", "image/webp"];

export function selectSharedDocument(payloads: SharePayload[], bankAlert: AlertResult | null): SharedDocument | null {
  if (payloads.length !== 1 || bankAlert?.ok) return null;
  const { shareType, mimeType, value } = payloads[0];
  if (shareType === "text" && mimeType === "text/plain" && bankAlert?.reason === "unsupported"
    && value.length <= 16384 && !/https?:\/\/|www\./i.test(value)
    && /\b(receipt|invoice|fuel|settlement|base earnings|expected payout)\b/i.test(value)) {
    return { text: value };
  }
  if ((shareType !== "file" && shareType !== "image") || !mimeType
    || !documentTypes.includes(mimeType) || !/^content:\/\//i.test(value)) return null;
  return {
    file: { fileUri: value, mimeType, fileName: mimeType === "application/pdf" ? "receipt.pdf" : "receipt-image" },
  };
}
