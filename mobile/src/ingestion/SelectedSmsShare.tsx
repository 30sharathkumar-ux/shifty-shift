import type { AlertResult } from "./bankAlerts";

import type { DocumentFile } from "../types/api";

export type SharedDocument = { text: string } | { file: DocumentFile };

export interface SelectedSmsShareProps {
  onDocument: (selection: SharedDocument) => void;
  onSelection: (result: AlertResult) => void;
}

export function SelectedSmsShare(_props: SelectedSmsShareProps) {
  return null;
}
