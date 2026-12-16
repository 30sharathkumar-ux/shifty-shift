import React from "react";
import { StyleSheet, Text, View } from "react-native";

import { SpringPressable } from "./MotionPrimitives";
import { colors, radii, spacing } from "../theme/tokens";

export function StatusPill({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: "neutral" | "success" | "warning" | "danger" | "info";
}) {
  const palette = {
    neutral: { bg: "#F1F5F9", fg: "#334155", border: "#CBD5E1" },
    success: { bg: colors.emeraldBg, fg: colors.emerald, border: colors.emeraldBorder },
    warning: { bg: colors.amberBg, fg: colors.amber, border: colors.amberBorder },
    danger: { bg: colors.coralBg, fg: colors.coral, border: colors.coralBorder },
    info: { bg: colors.accentBlueSoft, fg: colors.accentBlue, border: "#93C5FD" },
  }[tone];

  return (
    <View
      style={[
        styles.pill,
        { backgroundColor: palette.bg, borderColor: palette.border },
      ]}
    >
      <Text style={[styles.pillText, { color: palette.fg }]}>{label}</Text>
    </View>
  );
}

export function SectionCard({
  children,
  style,
  accessibilityLabel,
}: {
  children: React.ReactNode;
  style?: object;
  accessibilityLabel?: string;
}) {
  return (
    <View style={[styles.card, style]} accessibilityLabel={accessibilityLabel}>
      {children}
    </View>
  );
}

export function QuickChip({
  label,
  selected = false,
  onPress,
}: {
  label: string;
  selected?: boolean;
  onPress: () => void;
}) {
  return (
    <SpringPressable
      onPress={onPress}
      style={[styles.chip, selected && styles.chipSelected]}
    >
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>
        {selected ? `✓ ${label}` : label}
      </Text>
    </SpringPressable>
  );
}

export function PrimaryButton({
  label,
  onPress,
  tone = "primary",
  disabled = false,
}: {
  label: string;
  onPress: () => void;
  tone?: "primary" | "navy" | "success" | "danger";
  disabled?: boolean;
}) {
  const bg = {
    primary: colors.primary,
    navy: colors.navy,
    success: colors.emerald,
    danger: colors.coral,
  }[tone];

  return (
    <SpringPressable
      onPress={onPress}
      disabled={disabled}
      style={[styles.btn, { backgroundColor: bg }]}
    >
      <Text style={styles.btnText}>{label}</Text>
    </SpringPressable>
  );
}

const styles = StyleSheet.create({
  pill: {
    borderWidth: 1,
    borderRadius: radii.pill,
    paddingHorizontal: 9,
    paddingVertical: 3,
    alignSelf: "flex-start",
  },
  pillText: {
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 0.4,
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radii.xl,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 10,
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 2,
  },
  chip: {
    borderWidth: 1,
    borderColor: colors.borderStrong,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.pill,
    paddingHorizontal: 13,
    paddingVertical: 7,
  },
  chipSelected: {
    backgroundColor: colors.navy,
    borderColor: colors.navy,
  },
  chipText: {
    fontSize: 13,
    fontWeight: "600",
    color: colors.text,
  },
  chipTextSelected: {
    color: colors.white,
  },
  btn: {
    borderRadius: radii.md,
    paddingVertical: 13,
    paddingHorizontal: 16,
    alignItems: "center",
    justifyContent: "center",
    shadowColor: "#0F172A",
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.12,
    shadowRadius: 6,
    elevation: 3,
  },
  btnText: {
    color: colors.white,
    fontSize: 14,
    fontWeight: "700",
  },
});
