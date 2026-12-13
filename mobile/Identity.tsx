import React, { useState } from "react";
import { Text, TextInput } from "react-native";
import { api } from "./api";
import { Card, Review, Note, styles } from "./ui";
export function Recover({ start }: any) {
  const [code, set] = useState("");
  return (
    <Card title="Return to a saved demo">
      <TextInput
        style={styles.input}
        accessibilityLabel="Recovery code"
        placeholder="Single-use recovery code"
        secureTextEntry
        autoCapitalize="none"
        value={code}
        onChangeText={set}
      />
      <Review
        label="Recover session"
        summary="Use this code and sign out the previous session?"
        save={() => start({ code })}
      />
    </Card>
  );
}
export function Identity({ run, save }: any) {
  const [code, set] = useState("");
  return (
    <Card title="Session access">
      <Note>
        Sessions last seven days. Store a private one-time code to reopen this
        demo. A new code replaces the previous one.
      </Note>
      <Review
        label="Create recovery code"
        summary="Replace any existing recovery code?"
        save={() =>
          run(async () => set((await api("recovery", { confirm: true })).code))
        }
      />
      {code && (
        <Text selectable style={styles.text}>
          {code}
        </Text>
      )}
      <Review
        label="Sign out"
        summary="Sign out now? You will need your saved code to return."
        save={() => save("logout", {})}
      />
    </Card>
  );
}
