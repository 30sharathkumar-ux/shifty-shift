import React, { useState } from "react";
import { Platform } from "react-native";
import * as Picker from "expo-document-picker";
import { File } from "expo-file-system";
import { Button, Card, Note, money } from "./ui";
import { api } from "./api";
export function Receipt({ run, edit }: any) {
  const [result, set] = useState<any>();
  async function scan() {
    const p = await Picker.getDocumentAsync({
      type: ["image/png", "image/jpeg"],
      copyToCacheDirectory: true,
      base64: false,
    });
    if (p.canceled) return;
    set(null);
    const a = p.assets[0];
    const local = Platform.OS === "web" ? null : new File(a.uri);
    try {
      if ((a.size || 0) > 2000000) throw Error("Choose an image under 2 MB");
      const image = local
        ? await local.base64()
        : await new Promise<string>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result).split(",")[1]);
            reader.onerror = () => reject(Error("Could not read image"));
            reader.readAsDataURL(a.file!);
          });
      set(await api("ocr", { image, confirm: true }));
    } finally {
      local?.delete();
    }
  }
  return (
    <Card title="Scan a receipt or payout">
      <Note>
        Choose a fictional English INR image to send to this app’s server for
        one scan. Only confirmed records and an image fingerprint are saved. PNG
        or JPEG up to 2 MB.
      </Note>
      <Button soft icon="camera" label="Choose and scan" on={() => run(scan)} />
      {result && (
        <>
          <Note>
            OCR text confidence {result.confidence}% · Verify all fields.{" "}
            {result.draft.label} {money(result.draft.amount)} {result.draft.day}
          </Note>
          {result.duplicate ? (
            <Note>This image has already been recorded.</Note>
          ) : (
            <Button
              label="Review scan"
              on={() =>
                edit({
                  ...result.draft,
                  fromAssistant: true,
                  scan: result.fingerprint,
                })
              }
            />
          )}
        </>
      )}
    </Card>
  );
}
