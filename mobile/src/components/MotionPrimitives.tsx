import React, { useEffect, useRef, useState } from "react";
import {
  Animated,
  Easing,
  Pressable,
  StyleProp,
  StyleSheet,
  Text,
  TextStyle,
  View,
  ViewStyle,
} from "react-native";
import Svg, {
  Circle as SvgCircle,
  Defs,
  LinearGradient as SvgLinearGradient,
  Path as SvgPath,
  Stop as SvgStop,
} from "react-native-svg";

import { colors, formatInr, radii } from "../theme/tokens";

export function AnimatedEntrance({
  children,
  delay = 0,
  distance = 14,
  style,
}: {
  children: React.ReactNode;
  delay?: number;
  distance?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const opacity = useRef(new Animated.Value(0)).current;
  const translateY = useRef(new Animated.Value(distance)).current;

  useEffect(() => {
    opacity.setValue(0);
    translateY.setValue(distance);
    Animated.parallel([
      Animated.timing(opacity, {
        toValue: 1,
        duration: 380,
        delay,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }),
      Animated.timing(translateY, {
        toValue: 0,
        duration: 420,
        delay,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }),
    ]).start();
  }, [delay, distance, opacity, translateY]);

  return (
    <Animated.View style={[style, { opacity, transform: [{ translateY }] }]}>
      {children}
    </Animated.View>
  );
}

export function SpringPressable({
  children,
  onPress,
  disabled = false,
  style,
}: {
  children: React.ReactNode;
  onPress: () => void;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const scale = useRef(new Animated.Value(1)).current;

  const animateTo = (val: number) => {
    Animated.spring(scale, {
      toValue: val,
      friction: 6,
      tension: 220,
      useNativeDriver: false,
    }).start();
  };

  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      onPressIn={() => animateTo(0.96)}
      onPressOut={() => animateTo(1)}
    >
      <Animated.View style={[style, { transform: [{ scale }] }, disabled && { opacity: 0.6 }]}>
        {children}
      </Animated.View>
    </Pressable>
  );
}

export function CountUpAmount({
  value,
  prefix = "₹ ",
  suffix = "",
  style,
}: {
  value: string | number;
  prefix?: string;
  suffix?: string;
  style?: StyleProp<TextStyle>;
}) {
  const target = typeof value === "number" ? value : parseFloat(value) || 0;
  const anim = useRef(new Animated.Value(0)).current;
  const [display, setDisplay] = useState<string>(formatInr(target));

  useEffect(() => {
    anim.setValue(0);
    const id = anim.addListener(({ value: progress }) => {
      setDisplay(formatInr(target * progress));
    });
    Animated.timing(anim, {
      toValue: 1,
      duration: 650,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: false,
    }).start(() => {
      setDisplay(formatInr(target));
    });
    return () => {
      anim.removeListener(id);
    };
  }, [anim, target]);

  return (
    <Text style={style}>
      {prefix}
      {display}
      {suffix}
    </Text>
  );
}

export function AnimatedProgressBar({
  percent,
  fillColor,
  trackColor = "#E2E8F0",
  height = 8,
  delay = 120,
}: {
  percent: number;
  fillColor: string;
  trackColor?: string;
  height?: number;
  delay?: number;
}) {
  const clamped = Math.max(0, Math.min(100, percent));
  const widthAnim = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    widthAnim.setValue(0);
    Animated.timing(widthAnim, {
      toValue: clamped,
      duration: 600,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: false,
    }).start();
  }, [clamped, delay, widthAnim]);

  const widthInterpolated = widthAnim.interpolate({
    inputRange: [0, 100],
    outputRange: ["0%", "100%"],
  });

  return (
    <View style={[styles.track, { backgroundColor: trackColor, height }]}>
      <Animated.View
        style={[
          styles.fill,
          { backgroundColor: fillColor, height, width: widthInterpolated },
        ]}
      />
    </View>
  );
}

export function PulseDot({ color = colors.coral }: { color?: string }) {
  const pulse = useRef(new Animated.Value(1)).current;
  const fade = useRef(new Animated.Value(0.85)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.parallel([
        Animated.sequence([
          Animated.timing(pulse, {
            toValue: 1.65,
            duration: 900,
            easing: Easing.out(Easing.ease),
            useNativeDriver: false,
          }),
          Animated.timing(pulse, {
            toValue: 1,
            duration: 900,
            easing: Easing.in(Easing.ease),
            useNativeDriver: false,
          }),
        ]),
        Animated.sequence([
          Animated.timing(fade, {
            toValue: 0.2,
            duration: 900,
            useNativeDriver: false,
          }),
          Animated.timing(fade, {
            toValue: 0.85,
            duration: 900,
            useNativeDriver: false,
          }),
        ]),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [fade, pulse]);

  return (
    <View style={styles.dotContainer}>
      <Animated.View
        style={[
          styles.dotHalo,
          { backgroundColor: color, opacity: fade, transform: [{ scale: pulse }] },
        ]}
      />
      <View style={[styles.dotCore, { backgroundColor: color }]} />
    </View>
  );
}

export function SkeletonDashboard() {
  const shimmer = useRef(new Animated.Value(0.45)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(shimmer, {
          toValue: 0.9,
          duration: 650,
          useNativeDriver: false,
        }),
        Animated.timing(shimmer, {
          toValue: 0.45,
          duration: 650,
          useNativeDriver: false,
        }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [shimmer]);

  return (
    <View style={styles.skeletonWrap}>
      <Animated.View style={[styles.skeletonHero, { opacity: shimmer }]} />
      <View style={styles.skeletonRow}>
        {[0, 1, 2, 3].map((i) => (
          <Animated.View key={i} style={[styles.skeletonTile, { opacity: shimmer }]} />
        ))}
      </View>
      <Animated.View style={[styles.skeletonCard, { opacity: shimmer }]} />
      <Animated.View style={[styles.skeletonCard, { opacity: shimmer, height: 110 }]} />
    </View>
  );
}

export function AnimatedVoiceWave({ active }: { active: boolean }) {
  const barCount = 19;
  const anims = useRef(
    Array.from({ length: barCount }, (_, idx) => new Animated.Value(0.2 + ((idx % 4) * 0.12)))
  ).current;

  useEffect(() => {
    if (!active) {
      anims.forEach((a, idx) => a.setValue(0.2 + ((idx % 4) * 0.1)));
      return;
    }
    const loops = anims.map((a, idx) =>
      Animated.loop(
        Animated.sequence([
          Animated.timing(a, {
            toValue: 0.35 + (((idx * 7) % 6) * 0.12),
            duration: 240 + (idx % 5) * 70,
            useNativeDriver: false,
          }),
          Animated.timing(a, {
            toValue: 0.15 + ((idx % 3) * 0.08),
            duration: 240 + (idx % 4) * 70,
            useNativeDriver: false,
          }),
        ])
      )
    );
    loops.forEach((l) => l.start());
    return () => loops.forEach((l) => l.stop());
  }, [active, anims]);

  return (
    <View style={styles.waveRow}>
      {anims.map((val, idx) => {
        const h = val.interpolate({
          inputRange: [0, 1],
          outputRange: [8, 48],
        });
        const isCenter = Math.abs(idx - Math.floor(barCount / 2)) <= 3;
        return (
          <Animated.View
            key={idx}
            style={[
              styles.waveBar,
              {
                height: h,
                backgroundColor: isCenter ? "#38BDF8" : "#00BAF2",
                opacity: isCenter ? 1 : 0.72,
              },
            ]}
          />
        );
      })}
    </View>
  );
}

export function SparklineTrendChart({
  values,
  lineColor = "#00BAF2",
  height = 64,
}: {
  values: number[];
  lineColor?: string;
  height?: number;
}) {
  const pts = values.length >= 2 ? values : [45, 52, 48, 62, 58, 72, 85];
  const minVal = Math.min(...pts);
  const maxVal = Math.max(...pts, minVal + 1);
  const w = 280;
  const h = height;
  const padX = 8;
  const padY = 10;

  const coords = pts.map((v, idx) => {
    const x = padX + (idx / (pts.length - 1)) * (w - padX * 2);
    const ratio = (v - minVal) / (maxVal - minVal || 1);
    const y = h - padY - ratio * (h - padY * 2);
    return { x, y };
  });

  const lineD = coords.reduce((acc, pt, idx) => {
    if (idx === 0) return `M ${pt.x} ${pt.y}`;
    const prev = coords[idx - 1];
    const cx = (prev.x + pt.x) / 2;
    return `${acc} C ${cx} ${prev.y}, ${cx} ${pt.y}, ${pt.x} ${pt.y}`;
  }, "");

  const areaD = `${lineD} L ${coords[coords.length - 1].x} ${h} L ${coords[0].x} ${h} Z`;

  return (
    <View style={{ width: "100%", height }}>
      <Svg width="100%" height={height} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
        <Defs>
          <SvgLinearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
            <SvgStop offset="0" stopColor={lineColor} stopOpacity="0.32" />
            <SvgStop offset="1" stopColor={lineColor} stopOpacity="0.02" />
          </SvgLinearGradient>
        </Defs>
        <SvgPath d={areaD} fill="url(#sparkFill)" />
        <SvgPath
          d={lineD}
          stroke={lineColor}
          strokeWidth="2.8"
          fill="none"
          strokeLinecap="round"
        />
        {coords.map((pt, idx) => (
          <SvgCircle
            key={idx}
            cx={pt.x}
            cy={pt.y}
            r={idx === coords.length - 1 ? 4.2 : 2.8}
            fill="#FFFFFF"
            stroke={lineColor}
            strokeWidth="2"
          />
        ))}
      </Svg>
    </View>
  );
}

export function WeeklyBarChart({
  items,
}: {
  items: Array<{ label: string; value: number }>;
}) {
  const maxVal = Math.max(...items.map((i) => i.value), 1);

  return (
    <View style={styles.barChartWrap}>
      {items.map((item, idx) => {
        const pct = Math.max(8, Math.round((item.value / maxVal) * 76));
        const isPeak = item.value >= maxVal * 0.9 && maxVal > 0;
        return (
          <View key={`${item.label}-${idx}`} style={styles.barCol}>
            <View style={styles.barTrack}>
              <View
                style={[
                  styles.barFill,
                  {
                    height: pct,
                    backgroundColor: isPeak ? colors.paytmCyan : colors.primary,
                  },
                ]}
              />
            </View>
            <Text style={styles.barLabel}>{item.label}</Text>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  track: {
    width: "100%",
    borderRadius: radii.pill,
    overflow: "hidden",
  },
  fill: {
    borderRadius: radii.pill,
  },
  dotContainer: {
    width: 12,
    height: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  dotHalo: {
    position: "absolute",
    width: 10,
    height: 10,
    borderRadius: 99,
  },
  dotCore: {
    width: 7,
    height: 7,
    borderRadius: 99,
  },
  skeletonWrap: { padding: 16, gap: 14 },
  skeletonHero: { height: 155, borderRadius: radii.xl, backgroundColor: "#CBD5E1" },
  skeletonRow: { flexDirection: "row", gap: 8 },
  skeletonTile: { flex: 1, height: 64, borderRadius: radii.md, backgroundColor: "#CBD5E1" },
  skeletonCard: { height: 145, borderRadius: radii.lg, backgroundColor: "#CBD5E1" },
  waveRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 4,
    height: 54,
  },
  waveBar: {
    width: 4,
    borderRadius: 99,
  },
  sparkRow: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 8,
    paddingTop: 6,
  },
  sparkCol: {
    flex: 1,
    alignItems: "center",
    justifyContent: "flex-end",
    gap: 2,
  },
  sparkDot: {
    width: 6,
    height: 6,
    borderRadius: 99,
  },
  sparkStem: {
    width: "65%",
    borderTopLeftRadius: 6,
    borderTopRightRadius: 6,
  },
  barChartWrap: {
    flexDirection: "row",
    alignItems: "flex-end",
    justifyContent: "space-between",
    gap: 8,
    paddingTop: 10,
    paddingHorizontal: 2,
  },
  barCol: {
    flex: 1,
    alignItems: "center",
    gap: 5,
  },
  barTrack: {
    height: 82,
    width: "100%",
    justifyContent: "flex-end",
    alignItems: "center",
  },
  barFill: {
    width: "68%",
    borderTopLeftRadius: 8,
    borderTopRightRadius: 8,
    borderBottomLeftRadius: 3,
    borderBottomRightRadius: 3,
  },
  barLabel: {
    fontSize: 10,
    fontWeight: "700",
    color: colors.textMuted,
  },
});
