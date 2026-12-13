import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  Pressable,
  StyleSheet,
  KeyboardTypeOptions,
} from "react-native";
import Feather from "@expo/vector-icons/Feather";
export const green = "#006853",
  ink = "#132f30",
  muted = "#526969",
  mint = "#ddf6ec",
  line = "#dce6e3",
  rust = "#95400e";
export const styles = StyleSheet.create({
  card: {
    padding: 20,
    borderRadius: 21,
    backgroundColor: "white",
    borderColor: line,
    borderWidth: 1,
    gap: 14,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 10,
  },
  stack: { gap: 16 },
  title: { color: ink, fontWeight: "700", fontSize: 20, letterSpacing: -0.4 },
  hero: {
    fontSize: 42,
    fontWeight: "700",
    letterSpacing: -1.5,
    color: "white",
  },
  text: { fontSize: 15, lineHeight: 22, color: ink },
  small: { color: muted, fontSize: 13, lineHeight: 20 },
  input: {
    minHeight: 46,
    borderWidth: 1,
    borderColor: "#afc6c1",
    borderRadius: 12,
    padding: 11,
    fontSize: 16,
    color: ink,
    backgroundColor: "white",
  },
  button: {
    borderRadius: 13,
    paddingHorizontal: 15,
    minHeight: 45,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: 8,
  },
});
export function Button({
  label,
  on,
  icon,
  soft = false,
  danger = false,
}: {
  label: string;
  on: () => void;
  icon?: keyof typeof Feather.glyphMap;
  soft?: boolean;
  danger?: boolean;
}) {
  const color = soft ? green : "white";
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={on}
      style={({ pressed }) => [
        styles.button,
        {
          opacity: pressed ? 0.7 : 1,
          backgroundColor: danger ? "#962e27" : soft ? mint : green,
        },
      ]}
    >
      {icon && <Feather name={icon} size={17} color={color} />}
      <Text style={{ fontWeight: "600", fontSize: 15, color }}>{label}</Text>
    </Pressable>
  );
}
export function Field({
  label,
  value,
  set,
  numeric,
  multi,
  placeholder,
}: {
  label: string;
  value: string;
  set: (v: string) => void;
  numeric?: boolean;
  multi?: boolean;
  placeholder?: string;
}) {
  return (
    <View style={{ gap: 6 }}>
      <Text style={{ color: ink, fontWeight: "600" }}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={muted}
        placeholder={placeholder}
        value={value}
        onChangeText={set}
        keyboardType={numeric ? "decimal-pad" : "default"}
        multiline={multi}
        style={[
          styles.input,
          multi && { minHeight: 98, textAlignVertical: "top" },
        ]}
      />
    </View>
  );
}
export function Card({
  title,
  children,
}: {
  title?: string;
  children: React.ReactNode;
}) {
  return (
    <View style={styles.card}>
      {title && <Text style={styles.title}>{title}</Text>}
      {children}
    </View>
  );
}
export function Row({ children }: { children: React.ReactNode }) {
  return <View style={styles.row}>{children}</View>;
}
export function Note({ children }: { children: React.ReactNode }) {
  return <Text style={styles.small}>{children}</Text>;
}
export function Pair({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.row}>
      <Text style={[styles.text, { flex: 1 }]}>{label}</Text>
      <Text style={[styles.text, { fontWeight: "700" }]}>{value}</Text>
    </View>
  );
}
export function Options({
  items,
  value,
  set,
}: {
  items: string[];
  value: string;
  set: (s: string) => void;
}) {
  return (
    <Row>
      {items.map((x) => (
        <Button key={x} label={x} soft={x !== value} on={() => set(x)} />
      ))}
    </Row>
  );
}
export const money = (v: unknown) =>
  v == null
    ? "Missing"
    : Number(v).toLocaleString("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 0,
        maximumFractionDigits: 2,
      });
export const dateLabel = (day: string) =>
  new Date(day + "T12:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
  });
export function Review({
  summary,
  save,
  label = "Review",
  confirm = "Confirm",
}: {
  summary: string;
  save: () => void;
  label?: string;
  confirm?: string;
}) {
  const [draft, set] = useState<string | null>(null);
  return draft === summary ? (
    <View style={{ gap: 10 }}>
      <Text style={styles.text}>{summary}</Text>
      <Row>
        <Button
          label={confirm}
          on={() => {
            set(null);
            save();
          }}
        />
        <Button soft label="Cancel" on={() => set(null)} />
      </Row>
    </View>
  ) : (
    <Button label={label} on={() => set(summary)} />
  );
}
