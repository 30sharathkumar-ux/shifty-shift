import * as DocumentPicker from "expo-document-picker";
import React, { useEffect, useRef, useState } from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import { normalizeRecordedAudioForStt } from "../utils/wavRecorder";

import {
  AnimatedEntrance,
  PulseDot,
  SpringPressable,
} from "../components/MotionPrimitives";
import {
  PrimaryButton,
  QuickChip,
  SectionCard,
  StatusPill,
} from "../components/QuickPrimitives";
import { getStrings } from "../i18n/translations";
import { colors, radii, spacing } from "../theme/tokens";
import {
  CopilotQueryResponse,
  ProposedEarningEntry,
  ProposedExpenseEntry,
  ScamShieldAnalyzeResponse,
} from "../types/api";

interface Props {
  preferredLanguage: string;
  initialMode?: "copilot" | "scamshield";
  lastResponse: CopilotQueryResponse | null;
  ttsAudioBase64?: string | null;
  scamResult: ScamShieldAnalyzeResponse | null;
  speechModeNote: string | null;
  onAskCopilot: (message: string, language?: string) => Promise<void>;
  onSendVoiceTranscript: (transcript: string, languageHint?: string) => Promise<void>;
  onSendVoiceAudio: (payload: {
    fileUri?: string;
    fileName?: string;
    mimeType?: string;
    webFile?: Blob;
    languageHint?: string;
  }) => Promise<void>;
  onConfirmProposedEntries: (
    earnings: ProposedEarningEntry[],
    expenses: ProposedExpenseEntry[]
  ) => Promise<void>;
  onAnalyzeScamMessage: (messageText: string) => Promise<void>;
}

const LANG_TO_BCP47: Record<string, string> = {
  en: "en-IN",
  kn: "kn-IN",
  hi: "hi-IN",
  ml: "ml-IN",
};

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "kn", label: "ಕನ್ನಡ" },
  { code: "hi", label: "हिन्दी" },
  { code: "ml", label: "മലയാളം" },
];

const SUGGESTED_PROMPTS = [
  { label: "⛽ Fuel Cost", text: "How much did fuel cost me this month?" },
  { label: "📉 35% Drop", text: "What if I earn 35% less next week?" },
  {
    label: "🎙️ Log ₹900 Shift",
    text: "I earned 900 from delivery today, spent 180 on petrol, and 70 on food",
  },
  {
    label: "🗣️ ಕನ್ನಡ Rent Check",
    text: "Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?",
  },
];

export function AskAiScreen({
  preferredLanguage,
  initialMode = "copilot",
  lastResponse,
  ttsAudioBase64,
  scamResult,
  speechModeNote,
  onAskCopilot,
  onSendVoiceTranscript,
  onSendVoiceAudio,
  onConfirmProposedEntries,
  onAnalyzeScamMessage,
}: Props) {
  const [mode, setMode] = useState<"copilot" | "scamshield">(initialMode);
  const t = getStrings(preferredLanguage).askAi;
  const [message, setMessage] = useState("");
  const [scamText, setScamText] = useState(
    "URGENT: Your payout wallet is suspended. Pay ₹10 to unblock immediately at https://bit.ly/verify-wallet"
  );
  const [selectedLang, setSelectedLang] = useState(preferredLanguage || "en");
  const [confirmMessage, setConfirmMessage] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const recognitionRef = useRef<{ stop?: () => void } | null>(null);
  const mediaRecorderRef = useRef<any>(null);
  const mediaStreamRef = useRef<any>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioPlayerRef = useRef<{ pause?: () => void } | null>(null);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    if (preferredLanguage) {
      setSelectedLang(preferredLanguage);
    }
  }, [preferredLanguage]);

  const g = globalThis as Record<string, any>;
  const SpeechRecognitionCtor = g.SpeechRecognition || g.webkitSpeechRecognition;
  const speechSynth = g.speechSynthesis;

  const stopSpeaking = () => {
    if (audioPlayerRef.current && typeof audioPlayerRef.current.pause === "function") {
      audioPlayerRef.current.pause();
      audioPlayerRef.current = null;
    }
    if (speechSynth && typeof speechSynth.cancel === "function") {
      speechSynth.cancel();
    }
    setIsSpeaking(false);
  };

  const speakText = (text: string, langCode: string) => {
    stopSpeaking();
    const AudioCtor = g.Audio;
    if (ttsAudioBase64 && AudioCtor) {
      try {
        const audio = new AudioCtor(`data:audio/wav;base64,${ttsAudioBase64}`);
        audio.onended = () => setIsSpeaking(false);
        audio.onerror = () => setIsSpeaking(false);
        audioPlayerRef.current = audio;
        setIsSpeaking(true);
        audio.play?.();
        return;
      } catch {
        setIsSpeaking(false);
      }
    }
    const UtteranceCtor = g.SpeechSynthesisUtterance;
    if (!speechSynth || !UtteranceCtor) {
      setVoiceError("Audio playback is unavailable on this device.");
      return;
    }
    const utterance = new UtteranceCtor(text);
    utterance.lang = LANG_TO_BCP47[langCode] || "en-IN";
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);
    setIsSpeaking(true);
    speechSynth.speak(utterance);
  };

  useEffect(() => {
    if (autoSpeak && lastResponse?.reply_text) {
      speakText(lastResponse.reply_text, lastResponse.detected_language || selectedLang);
    }
    return () => {
      stopSpeaking();
    };
  }, [lastResponse?.reply_text, ttsAudioBase64]);

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop?.();
    };
  }, []);

  const handleSend = async () => {
    if (!message.trim()) return;
    setConfirmMessage(null);
    setVoiceError(null);
    await onAskCopilot(message.trim(), selectedLang);
  };

  const handleVoiceSim = async () => {
    const text =
      message.trim() ||
      "Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?";
    setConfirmMessage(null);
    setVoiceError(null);
    await onSendVoiceTranscript(text, selectedLang);
  };

  const handleToggleLiveMic = async () => {
    setVoiceError(null);
    if (isListening) {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
        return;
      }
      recognitionRef.current?.stop?.();
      setIsListening(false);
      return;
    }

    const nav = g.navigator as any;
    const MediaRecorderCtor = g.MediaRecorder;
    if (nav?.mediaDevices?.getUserMedia && MediaRecorderCtor) {
      try {
        const stream = await nav.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        const preferredMime = MediaRecorderCtor.isTypeSupported?.("audio/webm")
          ? "audio/webm"
          : MediaRecorderCtor.isTypeSupported?.("audio/mp4")
            ? "audio/mp4"
            : "";
        const recorder = preferredMime
          ? new MediaRecorderCtor(stream, { mimeType: preferredMime })
          : new MediaRecorderCtor(stream);
        audioChunksRef.current = [];
        recorder.ondataavailable = (ev: any) => {
          if (ev?.data && ev.data.size > 0) audioChunksRef.current.push(ev.data);
        };
        recorder.onstop = async () => {
          const finalMime = recorder.mimeType || preferredMime || "audio/webm";
          const chunksCopy = [...audioChunksRef.current];
          mediaStreamRef.current?.getTracks?.().forEach((t: any) => t.stop?.());
          mediaStreamRef.current = null;
          mediaRecorderRef.current = null;
          setIsListening(false);
          const totalBytes = chunksCopy.reduce((acc, c) => acc + c.size, 0);
          if (totalBytes < 250) {
            setVoiceError("Audio too short. Please tap Speak Live and talk for 1-5 seconds.");
            return;
          }
          setConfirmMessage(null);
          try {
            const normalized = await normalizeRecordedAudioForStt(chunksCopy, finalMime);
            await onSendVoiceAudio({
              webFile: normalized.blob,
              fileName: normalized.fileName,
              mimeType: normalized.mimeType,
              languageHint: selectedLang,
            });
          } catch (err) {
            setVoiceError(err instanceof Error ? err.message : "Voice audio query failed");
          }
        };
        mediaRecorderRef.current = recorder;
        setIsListening(true);
        recorder.start();
        return;
      } catch {
        mediaStreamRef.current?.getTracks?.().forEach((t: any) => t.stop?.());
        mediaStreamRef.current = null;
      }
    }

    if (!SpeechRecognitionCtor) {
      setVoiceError(
        "Live mic is unavailable here. Use the bottom Voice Dock quick commands, Upload Audio, or Voice Demo."
      );
      return;
    }
    try {
      const rec = new SpeechRecognitionCtor();
      rec.lang = LANG_TO_BCP47[selectedLang] || "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = async (event: any) => {
        const transcript = String(event?.results?.[0]?.[0]?.transcript || "").trim();
        setIsListening(false);
        if (!transcript) {
          setVoiceError("No speech detected. Please speak clearly and try again.");
          return;
        }
        setMessage(transcript);
        setConfirmMessage(null);
        try {
          await onSendVoiceTranscript(transcript, selectedLang);
        } catch (err) {
          setVoiceError(err instanceof Error ? err.message : "Voice query failed");
        }
      };
      rec.onerror = (event: any) => {
        setIsListening(false);
        setVoiceError(`Mic capture error: ${event?.error || "permission denied or unavailable"}`);
      };
      rec.onend = () => {
        setIsListening(false);
      };
      recognitionRef.current = rec;
      setIsListening(true);
      rec.start();
    } catch (err) {
      setIsListening(false);
      setVoiceError(err instanceof Error ? err.message : "Unable to start microphone");
    }
  };

  const handleUploadAudioFile = async () => {
    setVoiceError(null);
    setConfirmMessage(null);
    try {
      const picked = await DocumentPicker.getDocumentAsync({
        type: ["audio/*", "audio/wav", "audio/mpeg", "audio/mp4", "audio/webm"],
        copyToCacheDirectory: true,
      });
      if (picked.canceled || !picked.assets?.length) return;
      const asset = picked.assets[0];
      await onSendVoiceAudio({
        fileUri: asset.uri,
        fileName: asset.name,
        mimeType: asset.mimeType,
        webFile: (asset as unknown as { file?: Blob }).file,
        languageHint: selectedLang,
      });
    } catch (err) {
      setVoiceError(
        err instanceof Error
          ? err.message
          : "Audio STT upload failed (ensure SARVAM_API_KEY or OPENAI_API_KEY is configured)."
      );
    }
  };

  const handleConfirm = async () => {
    if (!lastResponse) return;
    await onConfirmProposedEntries(
      lastResponse.proposed_earnings,
      lastResponse.proposed_expenses
    );
    setConfirmMessage("Confirmed entries saved to ledger and dashboard updated.");
  };

  const handleScamCheck = async () => {
    if (!scamText.trim()) return;
    await onAnalyzeScamMessage(scamText.trim());
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.segmentBar}>
        <Pressable
          style={[styles.segmentBtn, mode === "copilot" && styles.segmentActive]}
          onPress={() => setMode("copilot")}
        >
          <Text style={[styles.segmentText, mode === "copilot" && styles.segmentTextActive]}>
            {t.modeCopilot}
          </Text>
        </Pressable>
        <Pressable
          style={[styles.segmentBtn, mode === "scamshield" && styles.segmentActive]}
          onPress={() => setMode("scamshield")}
        >
          <Text style={[styles.segmentText, mode === "scamshield" && styles.segmentTextActive]}>
            {t.modeScam}
          </Text>
        </Pressable>
      </View>

      {mode === "copilot" ? (
        <>
          <SectionCard>
            <View style={styles.rowBetween}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 7 }}>
                <PulseDot color={colors.emerald} />
                <Text style={styles.sectionTitle}>{t.titleCopilot}</Text>
              </View>
              <StatusPill label="TOOL-GROUNDED" tone="success" />
            </View>
            <Text style={styles.helperText}>
              Tap Speak Live or say any command in English, Kannada, Hindi, or Malayalam. Zero typing needed — answers come strictly from deterministic ShiftShield calculations.
            </Text>

            <View style={styles.chipWrap}>
              {LANGUAGES.map((lang) => (
                <QuickChip
                  key={lang.code}
                  label={lang.label}
                  selected={selectedLang === lang.code}
                  onPress={() => setSelectedLang(lang.code)}
                />
              ))}
            </View>

            <View style={styles.chipWrap}>
              {SUGGESTED_PROMPTS.map((item) => (
                <SpringPressable
                  key={item.label}
                  style={styles.promptPill}
                  onPress={async () => {
                    setMessage(item.text);
                    setConfirmMessage(null);
                    setVoiceError(null);
                    await onSendVoiceTranscript(item.text, selectedLang);
                  }}
                >
                  <Text style={styles.promptPillText}>{item.label}</Text>
                </SpringPressable>
              ))}
            </View>

            <View style={styles.voicePromptBanner}>
              <Text style={styles.voicePromptText}>
                {message
                  ? `Last query: “${message}”`
                  : "Speak naturally: “Today I earned 1500 from delivery and spent 350 on petrol” or tap a voice chip above."}
              </Text>
            </View>

            <View style={styles.rowGap}>
              <View style={{ flex: 1 }}>
                <SpringPressable
                  style={[styles.voiceBtn, isListening && styles.voiceBtnListening]}
                  onPress={handleToggleLiveMic}
                >
                  <Text style={[styles.voiceBtnText, isListening && styles.voiceBtnListeningText]}>
                    {isListening ? t.stopListening : t.speakLive}
                  </Text>
                </SpringPressable>
              </View>
              <View style={{ flex: 1 }}>
                <SpringPressable style={styles.miniActionBtnCenter} onPress={handleUploadAudioFile}>
                  <Text style={styles.miniActionText}>📎 Upload Audio Clip</Text>
                </SpringPressable>
              </View>
            </View>

            <View style={styles.voiceToolsRow}>
              <SpringPressable style={styles.miniActionBtn} onPress={handleVoiceSim}>
                <Text style={styles.miniActionText}>🗣️ Kannada Voice Demo</Text>
              </SpringPressable>
              <SpringPressable
                style={[styles.miniActionBtn, autoSpeak && styles.miniActionActive]}
                onPress={() => {
                  const next = !autoSpeak;
                  setAutoSpeak(next);
                  if (!next) stopSpeaking();
                }}
              >
                <Text style={[styles.miniActionText, autoSpeak && styles.miniActionActiveText]}>
                  {autoSpeak ? "🔊 Auto TTS: ON" : "🔇 Auto TTS: OFF"}
                </Text>
              </SpringPressable>
            </View>

            {isListening && (
              <View style={styles.listeningBanner}>
                <PulseDot color={colors.coral} />
                <Text style={styles.listeningText}>
                  Listening in {LANG_TO_BCP47[selectedLang] || "en-IN"}... speak your shift or question
                </Text>
              </View>
            )}

            {voiceError && (
              <View style={styles.warnBox}>
                <Text style={styles.warnLine}>! {voiceError}</Text>
              </View>
            )}

            {speechModeNote && (
              <Text style={styles.metaText}>Speech provider: {speechModeNote}</Text>
            )}
          </SectionCard>

          {confirmMessage && (
            <View style={styles.toast}>
              <Text style={styles.toastText}>✓ {confirmMessage}</Text>
            </View>
          )}

          {lastResponse && (
            <AnimatedEntrance key={lastResponse.reply_text} delay={20} distance={12}>
              <SectionCard>
              <View style={styles.rowBetween}>
                <StatusPill label={lastResponse.intent.toUpperCase()} tone="info" />
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <SpringPressable
                    style={styles.speakChip}
                    onPress={() =>
                      isSpeaking
                        ? stopSpeaking()
                        : speakText(
                            lastResponse.reply_text,
                            lastResponse.detected_language || selectedLang
                          )
                    }
                  >
                    <Text style={styles.speakChipText}>
                      {isSpeaking ? t.stopListening : t.replayVoice}
                    </Text>
                  </SpringPressable>
                  <Text style={styles.metaText}>
                    {lastResponse.detected_language.toUpperCase()} · {lastResponse.llm_provider_used}
                  </Text>
                </View>
              </View>

              <View style={styles.answerBubble}>
                <Text style={styles.answerText}>{lastResponse.reply_text}</Text>
              </View>

              {lastResponse.requires_confirmation && (
                <View style={styles.confirmBox}>
                  <StatusPill label="CONFIRMATION REQUIRED" tone="warning" />
                  {lastResponse.proposed_earnings.map((e, idx) => (
                    <Text key={`e-${idx}`} style={styles.confirmLine}>
                      + Earning: ₹{e.gross_amount} ({e.source_name})
                      {e.is_ambiguous ? ` — ${e.ambiguity_reason}` : ""}
                    </Text>
                  ))}
                  {lastResponse.proposed_expenses.map((x, idx) => (
                    <Text key={`x-${idx}`} style={styles.confirmLine}>
                      - Expense ({x.expense_type}): {x.category} ₹{x.amount}
                    </Text>
                  ))}
                  <PrimaryButton
                    label="Confirm & Save to Ledger"
                    onPress={handleConfirm}
                    tone="success"
                  />
                </View>
              )}

              {Object.keys(lastResponse.supporting_figures).length > 0 && (
                <View style={styles.figuresBox}>
                  <Text style={styles.subTitle}>Verified Tool Figures</Text>
                  <View style={styles.figuresGrid}>
                    {Object.entries(lastResponse.supporting_figures).map(([k, v]) => (
                      <View key={k} style={styles.figureTile}>
                        <Text style={styles.figureKey}>{k.replace(/_/g, " ")}</Text>
                        <Text style={styles.figureVal}>{v}</Text>
                      </View>
                    ))}
                  </View>
                </View>
              )}

              {lastResponse.tool_traces.length > 0 && (
                <View style={styles.subBox}>
                  <Text style={styles.subTitle}>Tools Executed</Text>
                  {lastResponse.tool_traces.map((t, idx) => (
                    <Text key={idx} style={styles.metaText}>
                      • {t.tool_name}: {t.summary}
                    </Text>
                  ))}
                </View>
              )}

              {lastResponse.warnings.length > 0 && (
                <View style={styles.warnBox}>
                  {lastResponse.warnings.map((w, idx) => (
                    <Text key={idx} style={styles.warnLine}>
                      ! {w}
                    </Text>
                  ))}
                </View>
              )}
            </SectionCard>
            </AnimatedEntrance>
          )}
        </>
      ) : (
        <View style={styles.scamDarkContainer}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <Text style={{ fontSize: 20 }}>🛡️</Text>
              <Text style={styles.scamDarkTitle}>{t.scamTitle}</Text>
            </View>
            <View style={styles.highRiskBadge}>
              <Text style={styles.highRiskBadgeText}>
                {scamResult && scamResult.indicators.length > 0 ? t.highRisk : t.lowRisk}
              </Text>
            </View>
          </View>

          <View style={styles.scamHeroAlert}>
            <Text style={{ fontSize: 22 }}>⚠️</Text>
            <Text style={styles.scamHeroHeading}>
              {scamResult && scamResult.indicators.length === 0
                ? t.lowRisk
                : t.suspiciousDetected}
            </Text>
          </View>

          <View style={styles.scamQuoteBox}>
            <Text style={styles.scamQuoteText}>“{scamText}”</Text>
          </View>

          <View style={styles.chipWrap}>
            {[
              {
                label: "🚨 Payout Unlock Fee",
                text: "URGENT: Your payout wallet is suspended. Pay ₹10 to unblock immediately at https://bit.ly/verify-wallet",
              },
              {
                label: "🔑 Fake KYC / OTP Ask",
                text: "Bank KYC expired! Share OTP and UPI PIN or install AnyDesk within 15 minutes.",
              },
              {
                label: "✅ Official App Notice",
                text: "Your weekly settlement summary is ready inside your official delivery partner app.",
              },
            ].map((sample) => (
              <SpringPressable
                key={sample.label}
                style={styles.scamPresetChip}
                onPress={async () => {
                  setScamText(sample.text);
                  await onAnalyzeScamMessage(sample.text);
                }}
              >
                <Text style={styles.scamPresetText}>{sample.label}</Text>
              </SpringPressable>
            ))}
          </View>

          <SpringPressable style={styles.dontPayBtn} onPress={handleScamCheck}>
            <Text style={styles.dontPayText}>
              {scamResult && scamResult.indicators.length > 0
                ? t.dontPay
                : t.analyzeBtn}
            </Text>
          </SpringPressable>

          {scamResult && (
            <AnimatedEntrance key={scamResult.assessment_status} delay={20} distance={12}>
              <View style={styles.scamReasonsCard}>
                <Text style={styles.scamReasonsHeader}>{t.whySuspicious}</Text>
                {scamResult.indicators.length > 0 ? (
                  scamResult.indicators.map((ind) => (
                    <View key={ind.code} style={styles.scamBulletRow}>
                      <View style={styles.scamExclaim}>
                        <Text style={styles.scamExclaimText}>!</Text>
                      </View>
                      <View style={{ flex: 1 }}>
                        <Text style={styles.scamBulletTitle}>{ind.title}</Text>
                        <Text style={styles.scamBulletSub}>{ind.explanation}</Text>
                      </View>
                    </View>
                  ))
                ) : (
                  <Text style={styles.scamBulletSub}>{scamResult.disclaimer}</Text>
                )}

                <Text style={[styles.scamReasonsHeader, { marginTop: 6 }]}>Official Reporting</Text>
                {scamResult.official_reporting_guidance.map((g, idx) => (
                  <Text key={idx} style={styles.scamBulletSub}>
                    • {g}
                  </Text>
                ))}
              </View>
            </AnimatedEntrance>
          )}
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.md, gap: 12, paddingBottom: 28 },
  segmentBar: {
    flexDirection: "row",
    backgroundColor: "#E2E8F0",
    borderRadius: radii.md,
    padding: 3,
    gap: 3,
  },
  segmentBtn: { flex: 1, paddingVertical: 8, borderRadius: 9, alignItems: "center" },
  segmentActive: { backgroundColor: colors.white },
  segmentText: { fontSize: 12, fontWeight: "700", color: colors.textSecondary },
  segmentTextActive: { color: colors.navy },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  rowGap: { flexDirection: "row", gap: 8 },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: colors.text },
  helperText: { fontSize: 12, color: colors.textSecondary, lineHeight: 18 },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 7 },
  promptPill: {
    backgroundColor: colors.accentBlueSoft,
    borderColor: "#93C5FD",
    borderWidth: 1,
    borderRadius: radii.pill,
    paddingHorizontal: 11,
    paddingVertical: 6,
  },
  promptPillText: { fontSize: 12, fontWeight: "700", color: colors.accentBlue },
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
  multiline: { minHeight: 78, textAlignVertical: "top" },
  voicePromptBanner: {
    backgroundColor: colors.surfaceMuted,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  voicePromptText: { fontSize: 12, color: colors.textMuted, lineHeight: 18 },
  miniActionBtnCenter: {
    backgroundColor: colors.surfaceMuted,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    paddingVertical: 13,
    alignItems: "center",
    justifyContent: "center",
  },
  voiceBtn: {
    borderWidth: 1,
    borderColor: colors.primary,
    borderRadius: radii.md,
    paddingVertical: 13,
    alignItems: "center",
    justifyContent: "center",
  },
  voiceBtnText: { color: colors.primary, fontSize: 14, fontWeight: "700" },
  voiceBtnListening: {
    backgroundColor: colors.coralBg,
    borderColor: colors.coral,
  },
  voiceBtnListeningText: { color: colors.coral },
  voiceToolsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  miniActionBtn: {
    backgroundColor: colors.surfaceMuted,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  miniActionText: { fontSize: 12, fontWeight: "700", color: colors.text },
  miniActionActive: {
    backgroundColor: colors.emeraldBg,
    borderColor: colors.emeraldBorder,
  },
  miniActionActiveText: { color: colors.emerald },
  listeningBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: colors.coralBg,
    borderWidth: 1,
    borderColor: colors.coralBorder,
    borderRadius: radii.sm,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  listeningText: { fontSize: 12, fontWeight: "700", color: colors.coral, flex: 1 },
  speakChip: {
    backgroundColor: colors.accentBlueSoft,
    borderWidth: 1,
    borderColor: "#93C5FD",
    borderRadius: radii.pill,
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  speakChipText: { fontSize: 11, fontWeight: "700", color: colors.accentBlue },
  metaText: { fontSize: 12, color: colors.textMuted, lineHeight: 17 },
  toast: {
    backgroundColor: colors.emeraldBg,
    borderColor: colors.emeraldBorder,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 10,
  },
  toastText: { color: colors.emerald, fontSize: 13, fontWeight: "700" },
  answerBubble: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 13,
    borderLeftWidth: 4,
    borderLeftColor: colors.primary,
  },
  answerText: { fontSize: 15, color: colors.text, lineHeight: 22 },
  confirmBox: {
    backgroundColor: colors.amberBg,
    borderColor: colors.amberBorder,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 12,
    gap: 8,
  },
  confirmLine: { fontSize: 13, fontWeight: "600", color: colors.text },
  figuresBox: { gap: 6 },
  figuresGrid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  figureTile: {
    width: "48%",
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    padding: 9,
    borderWidth: 1,
    borderColor: colors.border,
  },
  figureKey: { fontSize: 10, fontWeight: "700", color: colors.textMuted, textTransform: "uppercase" },
  figureVal: { fontSize: 13, fontWeight: "800", color: colors.text, marginTop: 2 },
  subBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    padding: 10,
    gap: 4,
  },
  subTitle: { fontSize: 12, fontWeight: "800", color: colors.text },
  warnBox: {
    backgroundColor: colors.coralBg,
    borderRadius: radii.sm,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.coralBorder,
    gap: 4,
  },
  warnLine: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  scamResultBox: {
    backgroundColor: colors.coralBg,
    borderColor: colors.coralBorder,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 12,
    gap: 8,
  },
  bodyText: { fontSize: 13, color: colors.text, lineHeight: 19 },
  indicatorCard: {
    backgroundColor: colors.white,
    borderRadius: radii.sm,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.coralBorder,
    gap: 3,
  },
  indicatorTitle: { fontSize: 13, fontWeight: "700", color: colors.coral },
  scamDarkContainer: {
    backgroundColor: colors.scamDark,
    borderRadius: radii.xl,
    padding: spacing.md,
    gap: 12,
    borderWidth: 1,
    borderColor: "#4C0519",
  },
  scamDarkTitle: { fontSize: 18, fontWeight: "900", color: colors.white },
  highRiskBadge: {
    backgroundColor: colors.scamRed,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  highRiskBadgeText: { color: colors.white, fontSize: 10, fontWeight: "900" },
  scamHeroAlert: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: "#3B0A14",
    borderRadius: radii.md,
    padding: 12,
    borderWidth: 1,
    borderColor: "#7F1D1D",
  },
  scamHeroHeading: { fontSize: 16, fontWeight: "900", color: "#FECACA", flex: 1 },
  scamQuoteBox: {
    backgroundColor: "#2D0E16",
    borderRadius: radii.md,
    padding: 14,
    borderWidth: 1,
    borderColor: "#6B1D2E",
  },
  scamQuoteText: { fontSize: 14, fontWeight: "700", color: colors.white, lineHeight: 20, textAlign: "center" },
  scamPresetChip: {
    backgroundColor: "#3A131E",
    borderWidth: 1,
    borderColor: "#7F1D1D",
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  scamPresetText: { color: "#FECDD3", fontSize: 11, fontWeight: "700" },
  dontPayBtn: {
    backgroundColor: colors.scamRed,
    borderRadius: radii.pill,
    paddingVertical: 13,
    alignItems: "center",
  },
  dontPayText: { color: colors.white, fontSize: 14, fontWeight: "900" },
  scamReasonsCard: {
    backgroundColor: "#260B12",
    borderRadius: radii.md,
    padding: 12,
    gap: 9,
  },
  scamReasonsHeader: { fontSize: 13, fontWeight: "800", color: colors.white },
  scamBulletRow: { flexDirection: "row", alignItems: "flex-start", gap: 8 },
  scamExclaim: {
    width: 20,
    height: 20,
    borderRadius: 99,
    backgroundColor: colors.scamRed,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 1,
  },
  scamExclaimText: { color: colors.white, fontSize: 12, fontWeight: "900" },
  scamBulletTitle: { fontSize: 13, fontWeight: "800", color: "#FFE4E6" },
  scamBulletSub: { fontSize: 12, color: "#FCA5A5", lineHeight: 17 },
});
