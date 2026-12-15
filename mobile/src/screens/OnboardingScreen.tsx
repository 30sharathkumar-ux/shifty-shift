import React, { useState } from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import { AnimatedEntrance } from "../components/MotionPrimitives";
import {
  PrimaryButton,
  QuickChip,
  SectionCard,
  StatusPill,
} from "../components/QuickPrimitives";
import { getStrings } from "../i18n/translations";
import { colors, radii, spacing } from "../theme/tokens";
import { WorkCategory } from "../types/api";

interface Props {
  language?: string;
  onCreateProfile: (payload: {
    name: string;
    external_auth_id: string;
    preferred_language: string;
    categories: WorkCategory[];
    initialSourceName: string;
    initialSourceCategory: WorkCategory;
    initialBillTitle?: string;
    initialBillAmount?: string;
    initialReserveTarget?: string;
  }) => Promise<void>;
  onCancel: () => void;
}

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "kn", label: "ಕನ್ನಡ" },
  { code: "hi", label: "हिन्दी" },
  { code: "ml", label: "മലയാളം" },
];

const WORK_CATEGORIES: Array<{ code: WorkCategory; label: string }> = [
  { code: "delivery", label: "🛵 Delivery" },
  { code: "driver", label: "🚕 Driver / Auto" },
  { code: "freelancer", label: "💻 Freelancer" },
  { code: "home_service", label: "🔧 Home Service" },
  { code: "other", label: "✨ Other Gig Work" },
];

export function OnboardingScreen({ language: initialLang = "en", onCreateProfile, onCancel }: Props) {
  const [name, setName] = useState("Suresh Gowda");
  const [language, setLanguage] = useState(initialLang || "en");
  const t = getStrings(language).onboarding;
  const [categories, setCategories] = useState<WorkCategory[]>(["delivery"]);
  const [sourceName, setSourceName] = useState("QuickBite Delivery");
  const [billTitle, setBillTitle] = useState("Room Rent");
  const [billAmount, setBillAmount] = useState("");
  const [reserveTarget, setReserveTarget] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSpeakName = () => {
    const g = globalThis as Record<string, any>;
    const SR = g.SpeechRecognition || g.webkitSpeechRecognition;
    if (!SR) {
      setFormError("Browser mic name capture unavailable; pick a name preset below.");
      return;
    }
    try {
      const rec = new SR();
      rec.lang = language === "kn" ? "kn-IN" : language === "hi" ? "hi-IN" : language === "ml" ? "ml-IN" : "en-IN";
      rec.onresult = (ev: any) => {
        const spoken = String(ev?.results?.[0]?.[0]?.transcript || "").trim();
        if (spoken.length >= 2) setName(spoken);
      };
      rec.start();
    } catch {
      setFormError("Mic unavailable; pick a name preset below.");
    }
  };

  const toggleCategory = (code: WorkCategory) => {
    setCategories((prev) => {
      if (prev.includes(code)) {
        return prev.length > 1 ? prev.filter((c) => c !== code) : prev;
      }
      return [...prev, code];
    });
  };

  const handleSubmit = async () => {
    const trimmedName = name.trim();
    if (trimmedName.length < 2) {
      setFormError("Please enter your display name (at least 2 characters).");
      return;
    }
    if (!sourceName.trim()) {
      setFormError("Please enter at least one earning platform or client name.");
      return;
    }
    setFormError(null);
    setSubmitting(true);
    try {
      const slug = trimmedName.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 24);
      const uniqueHandle = `worker-${slug || "user"}-${Date.now().toString().slice(-5)}`;
      await onCreateProfile({
        name: trimmedName,
        external_auth_id: uniqueHandle,
        preferred_language: language,
        categories,
        initialSourceName: sourceName.trim(),
        initialSourceCategory: categories[0] || "delivery",
        initialBillTitle: billTitle.trim() || undefined,
        initialBillAmount: billAmount.trim() || undefined,
        initialReserveTarget: reserveTarget.trim() || undefined,
      });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not create profile");
      setSubmitting(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <AnimatedEntrance delay={0} distance={12}>
        <SectionCard>
          <View style={styles.rowBetween}>
            <Text style={styles.title}>{t.title}</Text>
            <StatusPill label={t.badge} tone="info" />
          </View>
          <Text style={styles.subtitle}>{t.subtitle}</Text>

          {formError && (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{formError}</Text>
            </View>
          )}

          <View style={styles.rowBetween}>
            <Text style={styles.label}>1. Your Name: {name}</Text>
            <Pressable onPress={handleSpeakName}>
              <Text style={styles.subtitle}>🎙️ Speak Name</Text>
            </Pressable>
          </View>
          <View style={styles.chipWrap}>
            {["Suresh Gowda", "Kavya Nair", "Imran Khan", "Lakshmi Devi"].map((presetName) => (
              <QuickChip
                key={presetName}
                label={presetName}
                selected={name === presetName}
                onPress={() => setName(presetName)}
              />
            ))}
          </View>

          <Text style={styles.label}>{t.langHeading}</Text>
          <View style={styles.chipWrap}>
            {LANGUAGES.map((l) => (
              <QuickChip
                key={l.code}
                label={l.label}
                selected={language === l.code}
                onPress={() => setLanguage(l.code)}
              />
            ))}
          </View>

          <Text style={styles.label}>3. What Kind of Work Do You Do? (multi-select)</Text>
          <View style={styles.chipWrap}>
            {WORK_CATEGORIES.map((c) => (
              <QuickChip
                key={c.code}
                label={c.label}
                selected={categories.includes(c.code)}
                onPress={() => toggleCategory(c.code)}
              />
            ))}
          </View>

          <Text style={styles.label}>4. Primary Income Source / Platform</Text>
          <View style={styles.chipWrap}>
            {["QuickBite Delivery", "CityRide Cabs", "Swiggy", "Uber", "Freelance Clients"].map(
              (preset) => (
                <QuickChip
                  key={preset}
                  label={preset}
                  selected={sourceName === preset}
                  onPress={() => setSourceName(preset)}
                />
              )
            )}
          </View>
          <Text style={styles.label}>5. Optional Upcoming Essential Bill (Rent / EMI)</Text>
          <View style={styles.chipWrap}>
            {[
              { label: "Skip for now", title: "Room Rent", amt: "" },
              { label: "Room Rent ₹5,500", title: "Room Rent", amt: "5500" },
              { label: "Bike EMI ₹2,400", title: "Bike EMI", amt: "2400" },
            ].map((b) => (
              <QuickChip
                key={b.label}
                label={b.label}
                selected={billAmount === b.amt && (b.amt === "" || billTitle === b.title)}
                onPress={() => {
                  setBillTitle(b.title);
                  setBillAmount(b.amt);
                }}
              />
            ))}
          </View>

          <Text style={styles.label}>6. Optional Emergency Reserve Target (₹)</Text>
          <View style={styles.chipWrap}>
            {["", "2000", "5000", "10000"].map((tgt) => (
              <QuickChip
                key={tgt || "skip"}
                label={tgt ? `₹${tgt}` : "Skip for now"}
                selected={reserveTarget === tgt}
                onPress={() => setReserveTarget(tgt)}
              />
            ))}
          </View>

          <View style={styles.privacyCard}>
            <StatusPill label="TRUST & PRIVACY" tone="success" />
            <Text style={styles.privacyText}>
              ShiftShield stores only the income, expense, and commitment records you choose to
              enter or import. We never ask for UPI PINs, OTPs, or bank passwords.
            </Text>
          </View>

          <PrimaryButton
            label={submitting ? "..." : t.createBtn}
            onPress={handleSubmit}
            disabled={submitting}
            tone="primary"
          />

          <Pressable style={styles.cancelBtn} onPress={onCancel}>
            <Text style={styles.cancelText}>← Back to Profiles</Text>
          </Pressable>
        </SectionCard>
      </AnimatedEntrance>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.md, paddingBottom: 32 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  title: { fontSize: 17, fontWeight: "800", color: colors.navy, flex: 1 },
  subtitle: { fontSize: 13, color: colors.textSecondary, lineHeight: 19 },
  label: { fontSize: 12, fontWeight: "800", color: colors.text, marginTop: 4 },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 7 },
  twoCol: { flexDirection: "row", gap: 8 },
  input: {
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.white,
  },
  errorBox: {
    backgroundColor: colors.coralBg,
    borderColor: colors.coralBorder,
    borderWidth: 1,
    borderRadius: radii.sm,
    padding: 10,
  },
  errorText: { fontSize: 12, fontWeight: "700", color: colors.coral },
  privacyCard: {
    backgroundColor: colors.emeraldBg,
    borderColor: colors.emeraldBorder,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 12,
    gap: 6,
  },
  privacyText: { fontSize: 12, color: colors.text, lineHeight: 18 },
  cancelBtn: { alignItems: "center", paddingVertical: 8 },
  cancelText: { fontSize: 13, fontWeight: "700", color: colors.textSecondary },
});
