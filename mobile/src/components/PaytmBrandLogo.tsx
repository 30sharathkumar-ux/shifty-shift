import React from "react";
import { StyleSheet, Text, View } from "react-native";
import Svg, {
  Circle,
  Defs,
  LinearGradient,
  Path,
  Rect,
  Stop,
} from "react-native-svg";

import { colors } from "../theme/tokens";

export function PaytmShiftShieldMark({
  dark = false,
  size = "sm",
}: {
  dark?: boolean;
  size?: "sm" | "lg";
}) {
  const isLg = size === "lg";
  return (
    <View style={styles.brandWrap}>
      <View style={styles.paytmWordRow}>
        <Text
          style={[
            styles.payWord,
            {
              fontSize: isLg ? 24 : 15,
              color: dark ? colors.white : "#002970",
            },
          ]}
        >
          pay
        </Text>
        <Text
          style={[
            styles.tmWord,
            { fontSize: isLg ? 24 : 15, color: "#00BAF2" },
          ]}
        >
          tm
        </Text>
      </View>

      <Text
        style={[
          styles.crossTxt,
          { color: dark ? "#64748B" : "#94A3B8", fontSize: isLg ? 18 : 13 },
        ]}
      >
        ×
      </Text>

      <View style={styles.shieldRow}>
        <ShiftShieldVectorIcon size={isLg ? 30 : 20} />
        <Text
          style={[
            styles.shiftWord,
            {
              fontSize: isLg ? 19 : 14,
              color: dark ? colors.white : "#002970",
            },
          ]}
        >
          ShiftShield
        </Text>
      </View>
    </View>
  );
}

export function ShiftShieldVectorIcon({ size = 24 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 32 32">
      <Defs>
        <LinearGradient id="shieldGrad" x1="0" y1="0" x2="1" y2="1">
          <Stop offset="0" stopColor="#00BAF2" />
          <Stop offset="1" stopColor="#0E62F5" />
        </LinearGradient>
      </Defs>
      <Path
        d="M16 2L5 6.5V14.8C5 21.8 9.7 28.1 16 30C22.3 28.1 27 21.8 27 14.8V6.5L16 2Z"
        fill="url(#shieldGrad)"
      />
      <Path
        d="M11.5 16.2L14.6 19.3L21 12.8"
        stroke="#FFFFFF"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
    </Svg>
  );
}

export function WalletVectorIcon({ size = 22 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      <Rect x="3" y="6" width="18" height="13" rx="3" stroke="#0E62F5" strokeWidth="2" />
      <Path d="M3 10H21" stroke="#00BAF2" strokeWidth="2" />
      <Circle cx="16.5" cy="14" r="1.5" fill="#0E62F5" />
    </Svg>
  );
}

export function BellVectorIcon({ size = 20 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      <Path
        d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"
        stroke="#002970"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <Path
        d="M13.73 21a2 2 0 0 1-3.46 0"
        stroke="#002970"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}

export function MicVectorIcon({
  size = 24,
  color = "#FFFFFF",
}: {
  size?: number;
  color?: string;
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      <Rect x="9" y="2.5" width="6" height="11" rx="3" fill={color} />
      <Path
        d="M5 10.5A7 7 0 0 0 19 10.5"
        stroke={color}
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <Path d="M12 17.5V21.5M8.5 21.5H15.5" stroke={color} strokeWidth="2.2" strokeLinecap="round" />
    </Svg>
  );
}

export function TwinBarsVectorIcon({ size = 20 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      <Rect x="4" y="10" width="4" height="10" rx="1.5" fill="#22C55E" />
      <Rect x="10" y="5" width="4" height="15" rx="1.5" fill="#3B82F6" />
      <Rect x="16" y="8" width="4" height="12" rx="1.5" fill="#8B5CF6" />
    </Svg>
  );
}

const styles = StyleSheet.create({
  brandWrap: { flexDirection: "row", alignItems: "center", gap: 6 },
  paytmWordRow: { flexDirection: "row", alignItems: "baseline" },
  payWord: { fontWeight: "900", letterSpacing: -0.6 },
  tmWord: { fontWeight: "900", letterSpacing: -0.6 },
  crossTxt: { fontWeight: "700" },
  shieldRow: { flexDirection: "row", alignItems: "center", gap: 5 },
  shiftWord: { fontWeight: "900", letterSpacing: -0.3 },
});
