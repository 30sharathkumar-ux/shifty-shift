import React from "react";
import { Image, ScrollView, StyleSheet, Text, View } from "react-native";
import Svg, { Path } from "react-native-svg";

import { AnimatedEntrance, SpringPressable } from "../components/MotionPrimitives";
import {
  MicVectorIcon,
  PaytmShiftShieldMark,
  ShiftShieldVectorIcon,
  TwinBarsVectorIcon,
} from "../components/PaytmBrandLogo";
import { getStrings, LANGUAGE_OPTIONS, normalizeLang } from "../i18n/translations";
import { colors, radii, spacing } from "../theme/tokens";

const GIG_WORKERS_HERO = require("../../assets/gig-workers-hero.png");

interface Props {
  language?: string;
  onChangeLang?: (lang: string) => void;
  onGetStarted: () => void;
  onVoiceStart: () => void;
}

export function SplashScreen({ language = "en", onChangeLang, onGetStarted, onVoiceStart }: Props) {
  const t = getStrings(language).splash;
  const activeLang = normalizeLang(language);

  return (
    <ScrollView contentContainerStyle={styles.container}>
      {/* Subtle Paytm-style translucent sky arc behind hero */}
      <View style={styles.swooshBackdrop} pointerEvents="none">
        <Svg width="100%" height={200} viewBox="0 0 400 200">
          <Path
            d="M -20 155 Q 190 55 420 130"
            stroke="rgba(14, 98, 245, 0.11)"
            strokeWidth="2"
            fill="none"
          />
          <Path
            d="M -20 175 Q 200 78 420 150"
            stroke="rgba(0, 186, 242, 0.13)"
            strokeWidth="1.5"
            fill="none"
          />
        </Svg>
      </View>

      {/* Top Partner Pill + Language Switcher */}
      <AnimatedEntrance delay={0} distance={8}>
        <View style={styles.topRow}>
          <View style={styles.brandPill}>
            <PaytmShiftShieldMark size="sm" />
          </View>
          {onChangeLang && (
            <View style={{ flexDirection: "row", gap: 6, marginTop: 8 }}>
              {LANGUAGE_OPTIONS.map((opt) => {
                const selected = activeLang === opt.code;
                return (
                  <SpringPressable
                    key={opt.code}
                    style={[
                      {
                        paddingHorizontal: 10,
                        paddingVertical: 4,
                        borderRadius: radii.pill,
                        backgroundColor: selected ? "#0E62F5" : "#FFFFFF",
                        borderWidth: 1,
                        borderColor: selected ? "#0E62F5" : "#D6E4F7",
                      },
                    ]}
                    onPress={() => onChangeLang(opt.code)}
                  >
                    <Text
                      style={{
                        fontSize: 11,
                        fontWeight: "800",
                        color: selected ? "#FFFFFF" : "#1E3A5F",
                      }}
                    >
                      {opt.nativeLabel}
                    </Text>
                  </SpringPressable>
                );
              })}
            </View>
          )}
        </View>
      </AnimatedEntrance>

      {/* Hero Lockup */}
      <AnimatedEntrance delay={40} distance={12}>
        <View style={styles.heroHeader}>
          <View style={styles.logoBadge}>
            <ShiftShieldVectorIcon size={38} />
          </View>
          <Text style={styles.appTitle}>ShiftShield</Text>
          <Text style={styles.tagline}>{t.tagline}</Text>
          <Text style={styles.subtitle}>{t.subtitle}</Text>
        </View>
      </AnimatedEntrance>

      {/* Clean Spotless Hero Photo — exact aspect ratio, zero overlays */}
      <AnimatedEntrance delay={90} distance={14}>
        <View style={styles.photoCard}>
          <Image
            source={GIG_WORKERS_HERO}
            style={styles.workersHeroImg}
            resizeMode="cover"
          />
        </View>
      </AnimatedEntrance>

      {/* 3-Pillar Feature Tiles matching Reference Layout */}
      <AnimatedEntrance delay={130} distance={12}>
        <View style={styles.featureGrid}>
          <View style={styles.featureTile}>
            <View style={[styles.featureIconCircle, { backgroundColor: "#E0F2FE" }]}>
              <MicVectorIcon size={19} color="#0E62F5" />
            </View>
            <Text style={styles.featureTitle}>{t.f1Title}</Text>
            <Text style={styles.featureSub}>{t.f1Sub}</Text>
          </View>

          <View style={styles.featureTile}>
            <View style={[styles.featureIconCircle, { backgroundColor: "#DBEAFE" }]}>
              <ShiftShieldVectorIcon size={19} />
            </View>
            <Text style={styles.featureTitle}>{t.f2Title}</Text>
            <Text style={styles.featureSub}>{t.f2Sub}</Text>
          </View>

          <View style={styles.featureTile}>
            <View style={[styles.featureIconCircle, { backgroundColor: "#DCFCE7" }]}>
              <TwinBarsVectorIcon size={19} />
            </View>
            <Text style={styles.featureTitle}>{t.f3Title}</Text>
            <Text style={styles.featureSub}>{t.f3Sub}</Text>
          </View>
        </View>
      </AnimatedEntrance>

      {/* Action CTAs */}
      <AnimatedEntrance delay={170} distance={12}>
        <View style={styles.ctaArea}>
          <SpringPressable style={styles.getStartedBtn} onPress={onGetStarted}>
            <Text style={styles.getStartedText}>{t.getStarted}</Text>
          </SpringPressable>

          <SpringPressable style={styles.voiceBtn} onPress={onVoiceStart}>
            <MicVectorIcon size={17} color="#0B1B36" />
            <Text style={styles.voiceBtnText}>{t.speakCopilot}</Text>
          </SpringPressable>

          <View style={styles.footerRow}>
            <View style={styles.footerLine} />
            <Text style={styles.footerCaption}>{t.footer}</Text>
            <View style={styles.footerLine} />
          </View>
        </View>
      </AnimatedEntrance>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    backgroundColor: "#F2F7FE",
    paddingHorizontal: spacing.md + 4,
    paddingTop: 18,
    paddingBottom: 18,
    justifyContent: "space-between",
    gap: 13,
  },
  swooshBackdrop: {
    position: "absolute",
    top: 20,
    left: 0,
    right: 0,
  },
  topRow: { alignItems: "center" },
  brandPill: {
    backgroundColor: colors.white,
    borderRadius: radii.pill,
    paddingHorizontal: 18,
    paddingVertical: 8,
    borderWidth: 1,
    borderColor: "#E1ECFA",
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
  },
  heroHeader: { alignItems: "center", gap: 4 },
  logoBadge: {
    width: 64,
    height: 64,
    borderRadius: 20,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: "#E1ECFA",
    alignItems: "center",
    justifyContent: "center",
    shadowColor: "#0E62F5",
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.12,
    shadowRadius: 16,
    marginBottom: 4,
  },
  appTitle: {
    fontSize: 32,
    fontWeight: "900",
    color: "#001F54",
    letterSpacing: -0.8,
  },
  tagline: {
    fontSize: 15,
    fontWeight: "800",
    color: "#0E62F5",
  },
  subtitle: {
    fontSize: 12.5,
    fontWeight: "500",
    color: colors.textSecondary,
    textAlign: "center",
    lineHeight: 18,
    paddingHorizontal: 14,
    marginTop: 2,
  },
  photoCard: {
    borderRadius: 20,
    overflow: "hidden",
    backgroundColor: "#FFFFFF",
    width: "100%",
    aspectRatio: 460 / 212,
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.14,
    shadowRadius: 18,
    elevation: 6,
  },
  workersHeroImg: {
    width: "100%",
    height: "100%",
  },
  featureGrid: {
    flexDirection: "row",
    gap: 10,
  },
  featureTile: {
    flex: 1,
    backgroundColor: colors.white,
    borderRadius: 18,
    paddingVertical: 12,
    paddingHorizontal: 6,
    alignItems: "center",
    gap: 4,
    borderWidth: 1,
    borderColor: "#E6EFFA",
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
  },
  featureIconCircle: {
    width: 36,
    height: 36,
    borderRadius: 99,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 2,
  },
  featureTitle: { fontSize: 12, fontWeight: "800", color: "#001F54" },
  featureSub: { fontSize: 10.5, fontWeight: "500", color: colors.textMuted },
  ctaArea: { gap: 10 },
  getStartedBtn: {
    backgroundColor: "#0A68F5",
    borderRadius: radii.pill,
    paddingVertical: 15,
    alignItems: "center",
    shadowColor: "#0A68F5",
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.30,
    shadowRadius: 14,
    elevation: 6,
  },
  getStartedText: { color: colors.white, fontSize: 16, fontWeight: "800", letterSpacing: 0.2 },
  voiceBtn: {
    flexDirection: "row",
    gap: 8,
    backgroundColor: colors.white,
    borderRadius: radii.pill,
    paddingVertical: 13,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: "#D6E3F3",
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.04,
    shadowRadius: 6,
  },
  voiceBtnText: { color: "#0B1B36", fontSize: 13, fontWeight: "700" },
  footerRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginTop: 2,
  },
  footerLine: {
    flex: 1,
    height: 1,
    backgroundColor: "#DCE7F5",
  },
  footerCaption: {
    fontSize: 10,
    fontWeight: "600",
    color: colors.textMuted,
    textAlign: "center",
  },
});
