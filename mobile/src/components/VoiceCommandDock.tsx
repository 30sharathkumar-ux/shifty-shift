import React, { useEffect, useRef, useState } from "react";
import { Animated, ScrollView, StyleSheet, Text, View } from "react-native";

import { getStrings } from "../i18n/translations";
import { colors, radii, spacing } from "../theme/tokens";
import { CopilotQueryResponse } from "../types/api";
import { normalizeRecordedAudioForStt } from "../utils/wavRecorder";
import {
  AnimatedEntrance,
  AnimatedVoiceWave,
  PulseDot,
  SpringPressable,
} from "./MotionPrimitives";
import { MicVectorIcon, PaytmShiftShieldMark } from "./PaytmBrandLogo";

interface Props {
  overlayOpen: boolean;
  onCloseOverlay: () => void;
  onOpenOverlay: () => void;
  autoListenTrigger: number;
  activeLang: string;
  onChangeLang: (lang: string) => void;
  lastTranscript: string | null;
  lastResponse: CopilotQueryResponse | null;
  ttsAudioBase64: string | null;
  pendingProposalLabel: string | null;
  onSendVoiceTranscript: (transcript: string, languageHint?: string) => Promise<void>;
  onSendVoiceAudio: (payload: {
    fileUri?: string;
    fileName?: string;
    mimeType?: string;
    webFile?: Blob;
    languageHint?: string;
  }) => Promise<void>;
  onConfirmPending: () => Promise<void>;
  onCancelPending: () => void;
  onListeningChange?: (listening: boolean, processing: boolean) => void;
}

const LANG_ORDER = ["en", "kn", "hi", "ml"];
const LANG_LABEL: Record<string, string> = {
  en: "English ⌄",
  kn: "ಕನ್ನಡ ⌄",
  hi: "हिन्दी ⌄",
  ml: "മലയാളം ⌄",
};
const LANG_TO_BCP47: Record<string, string> = {
  en: "en-IN",
  kn: "kn-IN",
  hi: "hi-IN",
  ml: "ml-IN",
};

const QUICK_VOICE_COMMANDS = [
  { label: "🎙️ Log ₹900 Swiggy", text: "I earned 900 from delivery today and spent 180 on petrol" },
  { label: "🧩 BFSI Bundle", text: "Show my BFSI bundle" },
  { label: "☀️ Daily Briefing", text: "Give me my daily briefing" },
  { label: "🔮 30d Digital Twin", text: "Open digital twin" },
  { label: "🚨 File Grievance", text: "File grievance delayed payout 900" },
  { label: "🏠 Add ₹6000 Rent", text: "Add rent bill 6000 due in 5 days" },
  { label: "🛡️ Scam Check", text: "Check scam: URGENT your payout wallet is suspended pay 10 at bit.ly/verify" },
];

export function VoiceCommandDock({
  overlayOpen,
  onCloseOverlay,
  onOpenOverlay,
  autoListenTrigger,
  activeLang,
  onChangeLang,
  lastTranscript,
  lastResponse,
  ttsAudioBase64,
  pendingProposalLabel,
  onSendVoiceTranscript,
  onSendVoiceAudio,
  onConfirmPending,
  onCancelPending,
  onListeningChange,
}: Props) {
  const [isRecording, setIsRecording] = useState(false);
  const t = getStrings(activeLang).voice;
  const [isProcessing, setIsProcessing] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [speechDetected, setSpeechDetected] = useState(false);
  const [handsFree, setHandsFree] = useState(true);
  const [voiceStatusMsg, setVoiceStatusMsg] = useState<string | null>(null);
  const [isSpeaking, setIsSpeaking] = useState(false);

  const mediaRecorderRef = useRef<any>(null);
  const mediaStreamRef = useRef<any>(null);
  const audioContextRef = useRef<any>(null);
  const vadIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const followUpTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const navCloseTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recognitionRef = useRef<any>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const audioPlayerRef = useRef<any>(null);
  const lastSpokenReplyKeyRef = useRef<string | null>(null);
  const prevTriggerRef = useRef<number>(autoListenTrigger);
  const prevOverlayOpenRef = useRef<boolean>(overlayOpen);
  const discardNextStopRef = useRef<boolean>(false);
  const speechDetectedRef = useRef<boolean>(false);
  const overlayOpenRef = useRef<boolean>(overlayOpen);
  const handsFreeRef = useRef<boolean>(handsFree);
  const isRecordingRef = useRef<boolean>(isRecording);
  const isProcessingRef = useRef<boolean>(isProcessing);
  const activeLangRef = useRef<string>(activeLang);
  const onSendVoiceAudioRef = useRef(onSendVoiceAudio);
  const onSendVoiceTranscriptRef = useRef(onSendVoiceTranscript);
  const ringPulse = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    onSendVoiceAudioRef.current = onSendVoiceAudio;
  }, [onSendVoiceAudio]);

  useEffect(() => {
    onSendVoiceTranscriptRef.current = onSendVoiceTranscript;
  }, [onSendVoiceTranscript]);

  useEffect(() => {
    activeLangRef.current = activeLang;
  }, [activeLang]);

  useEffect(() => {
    overlayOpenRef.current = overlayOpen;
  }, [overlayOpen]);

  useEffect(() => {
    handsFreeRef.current = handsFree;
  }, [handsFree]);

  useEffect(() => {
    isRecordingRef.current = isRecording;
  }, [isRecording]);

  useEffect(() => {
    isProcessingRef.current = isProcessing;
  }, [isProcessing]);

  useEffect(() => {
    if (!(isRecording || isSpeaking || isProcessing)) {
      ringPulse.setValue(1);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(ringPulse, {
          toValue: 1.09,
          duration: 750,
          useNativeDriver: false,
        }),
        Animated.timing(ringPulse, {
          toValue: 0.97,
          duration: 750,
          useNativeDriver: false,
        }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [isRecording, isSpeaking, isProcessing, ringPulse]);

  const g = globalThis as Record<string, any>;
  const nav = g.navigator as any;
  const SpeechRecognitionCtor = g.SpeechRecognition || g.webkitSpeechRecognition;
  const speechSynth = g.speechSynthesis;

  useEffect(() => {
    onListeningChange?.(isRecording, isProcessing);
  }, [isRecording, isProcessing, onListeningChange]);

  const clearFollowUpTimer = () => {
    if (followUpTimeoutRef.current) {
      clearTimeout(followUpTimeoutRef.current);
      followUpTimeoutRef.current = null;
    }
    if (navCloseTimeoutRef.current) {
      clearTimeout(navCloseTimeoutRef.current);
      navCloseTimeoutRef.current = null;
    }
  };

  const stopPlayback = () => {
    clearFollowUpTimer();
    if (audioPlayerRef.current && typeof audioPlayerRef.current.pause === "function") {
      audioPlayerRef.current.pause();
      audioPlayerRef.current = null;
    }
    if (speechSynth && typeof speechSynth.cancel === "function") {
      speechSynth.cancel();
    }
    setIsSpeaking(false);
  };

  const cleanupRecording = () => {
    if (vadIntervalRef.current) {
      clearInterval(vadIntervalRef.current);
      vadIntervalRef.current = null;
    }
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close?.().catch?.(() => {});
      audioContextRef.current = null;
    }
    if (mediaStreamRef.current?.getTracks) {
      mediaStreamRef.current.getTracks().forEach((t: any) => t.stop?.());
      mediaStreamRef.current = null;
    }
    mediaRecorderRef.current = null;
    recognitionRef.current = null;
    speechDetectedRef.current = false;
    setSpeechDetected(false);
    setIsRecording(false);
    setRecordSeconds(0);
  };

  useEffect(() => {
    return () => {
      discardNextStopRef.current = true;
      cleanupRecording();
      stopPlayback();
    };
  }, []);

  const scheduleAutoFollowUpListen = () => {
    clearFollowUpTimer();
    followUpTimeoutRef.current = setTimeout(() => {
      if (overlayOpenRef.current && handsFreeRef.current && !isRecordingRef.current && !isProcessingRef.current) {
        void startListening();
      }
    }, 450);
  };

  const playReplyAudio = (
    replyText: string,
    langCode: string,
    shouldFollowUpListen = false,
    onDone?: () => void
  ) => {
    stopPlayback();
    let doneCalled = false;
    const afterDone = () => {
      if (doneCalled) return;
      doneCalled = true;
      setIsSpeaking(false);
      onDone?.();
      if (!onDone && shouldFollowUpListen && overlayOpenRef.current && handsFreeRef.current) {
        scheduleAutoFollowUpListen();
      }
    };

    const AudioCtor = g.Audio;
    if (ttsAudioBase64 && AudioCtor) {
      try {
        const audio = new AudioCtor(`data:audio/wav;base64,${ttsAudioBase64}`);
        audio.onended = afterDone;
        audio.onerror = afterDone;
        audioPlayerRef.current = audio;
        setIsSpeaking(true);
        const playPromise = audio.play?.();
        if (playPromise && typeof playPromise.catch === "function") {
          playPromise.catch(() => afterDone());
        }
        return;
      } catch {
        afterDone();
        return;
      }
    }

    const UtteranceCtor = g.SpeechSynthesisUtterance;
    if (speechSynth && UtteranceCtor) {
      const spokenClean = replyText
        .replace(/•/g, "")
        .replace(/·/g, ",")
        .replace(/\s*\n+\s*/g, ". ");
      const utt = new UtteranceCtor(spokenClean);
      utt.lang = LANG_TO_BCP47[langCode] || "en-IN";
      utt.onend = afterDone;
      utt.onerror = afterDone;
      setIsSpeaking(true);
      speechSynth.speak(utt);
      return;
    }

    afterDone();
  };

  useEffect(() => {
    if (!lastResponse?.reply_text) return;
    const replyKey = `${lastResponse.intent}|${lastResponse.reply_text}|${Boolean(ttsAudioBase64)}`;
    if (lastSpokenReplyKeyRef.current === replyKey) return;
    lastSpokenReplyKeyRef.current = replyKey;

    const actType = (lastResponse.ui_action as Record<string, unknown> | null | undefined)?.type;
    const isVoiceNavigate =
      lastResponse.intent === "voice_action" && actType === "navigate" && overlayOpen;

    const finishNavigationOverlay = () => {
      if (navCloseTimeoutRef.current) {
        clearTimeout(navCloseTimeoutRef.current);
        navCloseTimeoutRef.current = null;
      }
      if (overlayOpenRef.current) {
        onCloseOverlay();
      }
    };

    if (handsFree) {
      const targetLang = activeLang !== "en" ? activeLang : (lastResponse.detected_language || activeLang);
      playReplyAudio(
        lastResponse.reply_text,
        targetLang,
        overlayOpen && !isVoiceNavigate,
        isVoiceNavigate ? () => {
          navCloseTimeoutRef.current = setTimeout(finishNavigationOverlay, 250);
        } : undefined
      );
    }

    if (isVoiceNavigate && !navCloseTimeoutRef.current) {
      // Safety cap so the requested screen always opens promptly even if audio playback stalls
      navCloseTimeoutRef.current = setTimeout(finishNavigationOverlay, handsFree ? 2400 : 750);
    }
  }, [lastResponse?.reply_text, ttsAudioBase64, overlayOpen]);

  const startWebSpeechFallback = () => {
    if (!SpeechRecognitionCtor) {
      setVoiceStatusMsg(
        "Microphone access is unavailable here. Tap any quick voice command chip below."
      );
      setIsRecording(false);
      return;
    }
    try {
      const rec = new SpeechRecognitionCtor();
      rec.lang = LANG_TO_BCP47[activeLang] || "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = async (event: any) => {
        const transcript = String(event?.results?.[0]?.[0]?.transcript || "").trim();
        cleanupRecording();
        if (!transcript) {
          setVoiceStatusMsg("Didn't catch anything — tap the mic orb to try again.");
          return;
        }
        setIsProcessing(true);
        try {
          await onSendVoiceTranscriptRef.current(transcript, activeLangRef.current);
        } catch (err) {
          setVoiceStatusMsg(err instanceof Error ? err.message : "Voice query failed");
        } finally {
          setIsProcessing(false);
        }
      };
      rec.onerror = (event: any) => {
        cleanupRecording();
        setVoiceStatusMsg(`Mic error: ${event?.error || "permission denied"}`);
      };
      rec.onend = () => setIsRecording(false);
      recognitionRef.current = rec;
      setIsRecording(true);
      rec.start();
    } catch (err) {
      cleanupRecording();
      setVoiceStatusMsg(err instanceof Error ? err.message : "Unable to start speech recognition");
    }
  };

  const stopListening = (discard = false) => {
    if (discard) {
      discardNextStopRef.current = true;
    }
    clearFollowUpTimer();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
      return;
    }
    if (recognitionRef.current) {
      if (discard) {
        recognitionRef.current.abort?.();
      } else {
        recognitionRef.current.stop?.();
      }
      cleanupRecording();
    }
  };

  const startListening = async () => {
    if (isRecordingRef.current || isProcessingRef.current) return;
    stopPlayback();
    setVoiceStatusMsg(null);
    discardNextStopRef.current = false;

    const MediaRecorderCtor = g.MediaRecorder;
    if (nav?.mediaDevices?.getUserMedia && MediaRecorderCtor) {
      try {
        let stream: any;
        try {
          stream = await nav.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
        } catch {
          stream = await nav.mediaDevices.getUserMedia({ audio: true });
        }
        if (!overlayOpenRef.current) {
          stream?.getTracks?.().forEach((t: any) => t.stop?.());
          return;
        }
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
          const wasDiscarded = discardNextStopRef.current;
          discardNextStopRef.current = false;
          const finalMime = recorder.mimeType || preferredMime || "audio/webm";
          const chunksCopy = [...audioChunksRef.current];
          cleanupRecording();

          if (wasDiscarded) {
            return;
          }

          const totalBytes = chunksCopy.reduce((acc, c) => acc + c.size, 0);
          if (totalBytes < 250) {
            setVoiceStatusMsg("Didn't hear much — tap the mic orb anytime to speak.");
            return;
          }
          setIsProcessing(true);
          try {
            const normalized = await normalizeRecordedAudioForStt(chunksCopy, finalMime);
            if (normalized.isSilent) {
              setVoiceStatusMsg("Didn't catch clear speech — tap the mic orb and speak closer.");
              return;
            }
            await onSendVoiceAudioRef.current({
              webFile: normalized.blob,
              fileName: normalized.fileName,
              mimeType: normalized.mimeType,
              languageHint: activeLangRef.current,
            });
          } catch (err) {
            setVoiceStatusMsg(err instanceof Error ? err.message : "Could not process voice recording");
          } finally {
            setIsProcessing(false);
          }
        };

        mediaRecorderRef.current = recorder;
        speechDetectedRef.current = false;
        setSpeechDetected(false);
        setRecordSeconds(0);
        setIsRecording(true);
        recorder.start(250);
        timerRef.current = setInterval(() => setRecordSeconds((s) => s + 1), 1000);

        const AudioCtxCtor = g.AudioContext || g.webkitAudioContext;
        const recordStartAt = Date.now();
        let lastSpeechAt = recordStartAt;
        let maxRmsSeen = 0;
        let noiseFloor = 0.008;
        let speechFrames = 0;

        if (AudioCtxCtor) {
          try {
            const audioCtx = new AudioCtxCtor();
            audioContextRef.current = audioCtx;
            if (audioCtx.state === "suspended") {
              void audioCtx.resume?.();
            }
            const source = audioCtx.createMediaStreamSource(stream);
            const analyser = audioCtx.createAnalyser();
            analyser.fftSize = 1024;
            source.connect(analyser);
            const timeDomain = new Uint8Array(analyser.fftSize);

            vadIntervalRef.current = setInterval(() => {
              if (!mediaRecorderRef.current || mediaRecorderRef.current.state !== "recording") {
                return;
              }
              analyser.getByteTimeDomainData(timeDomain);
              let sumSq = 0;
              for (let i = 0; i < timeDomain.length; i += 1) {
                const sample = (timeDomain[i] - 128) / 128;
                sumSq += sample * sample;
              }
              const rms = Math.sqrt(sumSq / timeDomain.length);
              if (rms > maxRmsSeen) maxRmsSeen = rms;

              const now = Date.now();
              const elapsed = now - recordStartAt;

              // Let the first 300ms calibrate ambient mic baseline without false triggers
              if (elapsed < 300) {
                noiseFloor = Math.min(0.05, Math.max(noiseFloor, rms));
                return;
              }

              const speechThreshold = Math.max(0.024, Math.min(0.075, noiseFloor * 1.8 + 0.012));
              if (rms >= speechThreshold) {
                speechFrames += 1;
                lastSpeechAt = now;
                if (!speechDetectedRef.current && speechFrames >= 3) {
                  speechDetectedRef.current = true;
                  setSpeechDetected(true);
                }
              } else if (speechDetectedRef.current && elapsed >= 1200 && now - lastSpeechAt >= 1350) {
                stopListening(false);
              } else if (!speechDetectedRef.current && maxRmsSeen > 0.0005 && elapsed >= 8000) {
                stopListening(true);
                setVoiceStatusMsg("Hands-free paused — tap the mic orb whenever you're ready.");
              } else if (elapsed >= 15000) {
                stopListening(false);
              }
            }, 80);
          } catch {
            // Fallback safety cap if AudioContext initialisation is blocked
            vadIntervalRef.current = setInterval(() => {
              if (Date.now() - recordStartAt >= 6000) {
                stopListening(false);
              }
            }, 500);
          }
        } else {
          vadIntervalRef.current = setInterval(() => {
            if (Date.now() - recordStartAt >= 6000) {
              stopListening(false);
            }
          }, 500);
        }
        return;
      } catch {
        cleanupRecording();
        startWebSpeechFallback();
        return;
      }
    }
    startWebSpeechFallback();
  };

  useEffect(() => {
    const justOpened = overlayOpen && !prevOverlayOpenRef.current;
    prevOverlayOpenRef.current = overlayOpen;

    if (!overlayOpen) {
      if (isRecordingRef.current) {
        stopListening(true);
      }
      stopPlayback();
      return;
    }

    if ((justOpened || autoListenTrigger !== prevTriggerRef.current) && !isRecording && !isProcessing) {
      prevTriggerRef.current = autoListenTrigger;
      void startListening();
    } else {
      prevTriggerRef.current = autoListenTrigger;
    }
  }, [autoListenTrigger, overlayOpen]);

  const cycleLanguage = () => {
    const idx = LANG_ORDER.indexOf(activeLang);
    const next = LANG_ORDER[(idx + 1) % LANG_ORDER.length];
    onChangeLang(next);
    setVoiceStatusMsg(getStrings(next).voice.switchedLangMsg);
  };

  const handleQuickCommand = async (cmdText: string) => {
    setVoiceStatusMsg(null);
    setIsProcessing(true);
    try {
      await onSendVoiceTranscript(cmdText, activeLang);
    } catch (err) {
      setVoiceStatusMsg(err instanceof Error ? err.message : "Command failed");
    } finally {
      setIsProcessing(false);
    }
  };

  if (!overlayOpen) {
    if (!(pendingProposalLabel || lastResponse?.requires_confirmation)) {
      return null;
    }
    return (
      <View style={styles.miniConfirmStrip}>
        <PulseDot color={colors.paytmCyan} />
        <Text style={styles.miniConfirmText} numberOfLines={1}>
          {pendingProposalLabel || t.awaitingConfirm}
        </Text>
        <SpringPressable style={styles.miniYesBtn} onPress={onConfirmPending}>
          <Text style={styles.miniYesText}>{t.yesSave}</Text>
        </SpringPressable>
        <SpringPressable style={styles.miniVoiceBtn} onPress={onOpenOverlay}>
          <Text style={styles.miniVoiceText}>🎙️</Text>
        </SpringPressable>
        <SpringPressable style={styles.miniNoBtn} onPress={onCancelPending}>
          <Text style={styles.miniNoText}>✕</Text>
        </SpringPressable>
      </View>
    );
  }

  return (
    <View style={styles.overlayBackdrop}>
      <AnimatedEntrance delay={0} distance={24} style={styles.overlaySheet}>
        {/* Top Bar matching Mockup Screen 3 */}
        <View style={styles.overlayHeader}>
          <PaytmShiftShieldMark dark size="sm" />
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <SpringPressable style={styles.darkLangBtn} onPress={cycleLanguage}>
              <Text style={styles.darkLangText}>{LANG_LABEL[activeLang] || "English ⌄"}</Text>
            </SpringPressable>
            <SpringPressable
              style={[styles.darkLangBtn, handsFree && styles.darkAutoOn]}
              onPress={() => {
                const next = !handsFree;
                setHandsFree(next);
                if (!next) {
                  stopPlayback();
                } else if (!isRecording && !isProcessing && !isSpeaking) {
                  void startListening();
                }
              }}
            >
              <Text style={styles.darkLangText}>{handsFree ? t.autoBadge : t.mutedBadge}</Text>
            </SpringPressable>
            <SpringPressable
              style={styles.closeCircle}
              onPress={() => {
                stopListening(true);
                stopPlayback();
                onCloseOverlay();
              }}
            >
              <Text style={styles.closeText}>✕</Text>
            </SpringPressable>
          </View>
        </View>

        {/* Center Concentric Glowing Halo + Mic */}
        <View style={styles.haloCenterWrap}>
          <SpringPressable
            onPress={() => (isRecording ? stopListening(false) : startListening())}
            disabled={isProcessing}
            style={styles.haloPressable}
          >
            <Animated.View
              style={[
                styles.haloOuter,
                isRecording && styles.haloOuterActive,
                { transform: [{ scale: ringPulse }] },
              ]}
            >
              <View style={[styles.haloMid, isRecording && styles.haloMidActive]}>
                <View style={[styles.haloCore, isRecording && styles.haloCoreActive]}>
                  <MicVectorIcon size={34} color="#FFFFFF" />
                </View>
              </View>
            </Animated.View>
          </SpringPressable>

          <Text style={styles.listeningTitle}>
            {isProcessing
              ? t.runningTask
              : isSpeaking
                ? t.speakingToYou
                : isRecording
                  ? speechDetected
                    ? `${t.hearingYou} (${recordSeconds}s)`
                    : `${t.imListening} (${recordSeconds}s)`
                  : t.tapOrb}
          </Text>

          <AnimatedVoiceWave active={isRecording || isSpeaking || isProcessing} />
        </View>

        {/* Transcript & Reply Bubble */}
        <View style={styles.transcriptCard}>
          {lastTranscript ? (
            <Text style={styles.spokenQuote}>“{lastTranscript}”</Text>
          ) : (
            <Text style={styles.spokenHint}>{t.hintTrySaying}</Text>
          )}
          {lastResponse?.reply_text && (
            <View style={styles.aiReplyBox}>
              <View style={styles.aiReplyLines}>
                {(() => {
                  const rawLines = lastResponse.reply_text
                    .split(/\r?\n+/)
                    .map((l) => l.trim())
                    .filter(Boolean);
                  const displayLines =
                    rawLines.length > 1
                      ? rawLines
                      : lastResponse.reply_text
                          .split(/(?<=[.!?])\s+(?=[A-Z₹0-9])/)
                          .map((l) => l.trim())
                          .filter(Boolean);

                  return displayLines.map((line, idx) => {
                    const isBullet = /^[•\-*]\s+/.test(line);
                    const cleanLine = line.replace(/^[•\-*]\s+/, "");
                    if (isBullet) {
                      return (
                        <View key={`${idx}-${cleanLine}`} style={styles.aiBulletRow}>
                          <View style={styles.aiBulletDot} />
                          <Text style={styles.aiBulletText}>{cleanLine}</Text>
                        </View>
                      );
                    }
                    return (
                      <Text
                        key={`${idx}-${cleanLine}`}
                        style={idx === 0 ? styles.aiReplyHeadline : styles.aiReplySubline}
                      >
                        {cleanLine}
                      </Text>
                    );
                  });
                })()}
              </View>
              <SpringPressable
                onPress={() =>
                  isSpeaking
                    ? stopPlayback()
                    : playReplyAudio(
                        lastResponse.reply_text,
                        lastResponse.detected_language || activeLang,
                        false
                      )
                }
              >
                <Text style={styles.replayLink}>
                  {isSpeaking ? t.stopAudio : t.replaySarvam}
                </Text>
              </SpringPressable>
            </View>
          )}
          {voiceStatusMsg && <Text style={styles.darkWarnText}>{voiceStatusMsg}</Text>}

          {(pendingProposalLabel || lastResponse?.requires_confirmation) && (
            <View style={styles.confirmDarkRow}>
              <Text style={styles.confirmDarkNote} numberOfLines={1}>
                {pendingProposalLabel || t.awaitingConfirm}
              </Text>
              <SpringPressable style={styles.miniYesBtn} onPress={onConfirmPending}>
                <Text style={styles.miniYesText}>{t.yesSave}</Text>
              </SpringPressable>
              <SpringPressable style={styles.miniNoBtn} onPress={onCancelPending}>
                <Text style={styles.miniNoText}>{t.cancel}</Text>
              </SpringPressable>
            </View>
          )}
        </View>

        {/* Quick 1-Tap Voice Actions */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.darkChipRow}
        >
          {[
            { label: t.chipLogSwiggy, text: QUICK_VOICE_COMMANDS[0].text },
            { label: t.chipBfsi, text: QUICK_VOICE_COMMANDS[1].text },
            { label: t.chipBriefing, text: QUICK_VOICE_COMMANDS[2].text },
            { label: t.chipTwin, text: QUICK_VOICE_COMMANDS[3].text },
            { label: t.chipGrievance, text: QUICK_VOICE_COMMANDS[4].text },
            { label: t.chipRent, text: QUICK_VOICE_COMMANDS[5].text },
            { label: t.chipScam, text: QUICK_VOICE_COMMANDS[6].text },
          ].map((cmd) => (
            <SpringPressable
              key={cmd.label}
              style={styles.darkCmdChip}
              onPress={() => handleQuickCommand(cmd.text)}
            >
              <Text style={styles.darkCmdText}>{cmd.label}</Text>
            </SpringPressable>
          ))}
        </ScrollView>

        {/* Ambient Hands-Free Status Pill (No manual stop/send button required) */}
        <View style={[styles.autoStatusPill, isRecording && styles.autoStatusPillLive]}>
          <PulseDot
            color={
              isProcessing
                ? colors.amber
                : isRecording
                  ? speechDetected
                    ? colors.emerald
                    : colors.paytmCyan
                  : "#64748B"
            }
          />
          <Text style={styles.autoStatusText}>
            {isProcessing
              ? t.statusSending
              : isSpeaking
                ? t.statusResumes
                : isRecording
                  ? speechDetected
                    ? t.statusAutoSend
                    : t.statusSpeakNaturally
                  : t.statusPaused}
          </Text>
        </View>
      </AnimatedEntrance>
    </View>
  );
}

const styles = StyleSheet.create({
  miniConfirmStrip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: colors.darkSpace,
    paddingHorizontal: spacing.md,
    paddingVertical: 8,
    borderTopWidth: 1,
    borderTopColor: "#1E3A5F",
  },
  miniConfirmText: { flex: 1, color: "#E0F2FE", fontSize: 12, fontWeight: "700" },
  miniYesBtn: {
    backgroundColor: colors.emerald,
    borderRadius: radii.pill,
    paddingHorizontal: 11,
    paddingVertical: 5,
  },
  miniYesText: { color: colors.white, fontSize: 11, fontWeight: "800" },
  miniVoiceBtn: {
    backgroundColor: colors.paytmCyan,
    borderRadius: radii.pill,
    paddingHorizontal: 9,
    paddingVertical: 5,
  },
  miniVoiceText: { fontSize: 12 },
  miniNoBtn: {
    backgroundColor: "#3B1219",
    borderWidth: 1,
    borderColor: "#F43F5E",
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  miniNoText: { color: "#FDA4AF", fontSize: 11, fontWeight: "800" },
  overlayBackdrop: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: "rgba(4, 15, 34, 0.96)",
    zIndex: 40,
    justifyContent: "space-between",
  },
  overlaySheet: {
    flex: 1,
    backgroundColor: colors.darkSpace,
    padding: spacing.md,
    paddingTop: 18,
    paddingBottom: 22,
    justifyContent: "space-between",
    gap: 12,
  },
  overlayHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  overlayBrandRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  overlayBrandBlue: { fontSize: 16, fontWeight: "900", color: colors.white },
  overlayBrandCyan: { fontSize: 14, fontWeight: "800", color: colors.paytmCyan },
  darkLangBtn: {
    backgroundColor: "#0D2448",
    borderWidth: 1,
    borderColor: "#1E4B85",
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  darkAutoOn: { borderColor: colors.paytmCyan, backgroundColor: "#0A335C" },
  darkLangText: { color: colors.white, fontSize: 11, fontWeight: "700" },
  closeCircle: {
    width: 30,
    height: 30,
    borderRadius: 99,
    backgroundColor: "#0D2448",
    alignItems: "center",
    justifyContent: "center",
  },
  closeText: { color: "#CBD5E1", fontSize: 14, fontWeight: "800" },
  haloCenterWrap: {
    alignItems: "center",
    gap: 14,
    paddingVertical: 6,
  },
  haloPressable: { alignItems: "center", justifyContent: "center" },
  haloOuter: {
    width: 158,
    height: 158,
    borderRadius: 99,
    backgroundColor: "rgba(0, 186, 242, 0.10)",
    borderWidth: 1,
    borderColor: "rgba(0, 186, 242, 0.25)",
    alignItems: "center",
    justifyContent: "center",
  },
  haloOuterActive: {
    backgroundColor: "rgba(0, 186, 242, 0.20)",
    borderColor: "#38BDF8",
  },
  haloMid: {
    width: 122,
    height: 122,
    borderRadius: 99,
    backgroundColor: "rgba(0, 186, 242, 0.22)",
    borderWidth: 1.5,
    borderColor: "rgba(56, 189, 248, 0.5)",
    alignItems: "center",
    justifyContent: "center",
  },
  haloMidActive: {
    backgroundColor: "rgba(0, 186, 242, 0.34)",
  },
  haloCore: {
    width: 86,
    height: 86,
    borderRadius: 99,
    backgroundColor: "#0EA5E9",
    alignItems: "center",
    justifyContent: "center",
    shadowColor: "#00BAF2",
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.7,
    shadowRadius: 20,
  },
  haloCoreActive: {
    backgroundColor: "#00BAF2",
  },
  haloMicIcon: { fontSize: 34 },
  listeningTitle: {
    fontSize: 20,
    fontWeight: "800",
    color: colors.white,
    letterSpacing: -0.2,
  },
  transcriptCard: {
    backgroundColor: colors.darkSpaceCard,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: "#1D4273",
    padding: 12,
    gap: 8,
  },
  spokenQuote: {
    fontSize: 15,
    fontWeight: "700",
    color: "#E0F2FE",
    textAlign: "center",
  },
  spokenHint: {
    fontSize: 12,
    color: "#94A3B8",
    textAlign: "center",
    lineHeight: 18,
  },
  aiReplyBox: {
    backgroundColor: "#071A36",
    borderRadius: radii.md,
    padding: 12,
    gap: 8,
    borderLeftWidth: 3,
    borderLeftColor: colors.paytmCyan,
  },
  aiReplyLines: { gap: 6 },
  aiReplyHeadline: {
    fontSize: 14,
    fontWeight: "700",
    color: colors.white,
    lineHeight: 20,
  },
  aiReplySubline: {
    fontSize: 13,
    fontWeight: "500",
    color: "#CBD5E1",
    lineHeight: 19,
  },
  aiBulletRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
    paddingLeft: 2,
  },
  aiBulletDot: {
    width: 6,
    height: 6,
    borderRadius: 99,
    backgroundColor: colors.paytmCyan,
    marginTop: 7,
  },
  aiBulletText: {
    flex: 1,
    fontSize: 13,
    fontWeight: "600",
    color: "#E2E8F0",
    lineHeight: 19,
  },
  replayLink: { fontSize: 11, fontWeight: "800", color: colors.paytmCyan },
  darkWarnText: { fontSize: 11, color: "#FCA5A5", textAlign: "center", fontWeight: "600" },
  confirmDarkRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingTop: 4,
  },
  confirmDarkNote: { flex: 1, fontSize: 12, fontWeight: "700", color: "#FDE68A" },
  darkChipRow: {
    flexDirection: "row",
    gap: 8,
    alignItems: "center",
    maxHeight: 38,
  },
  darkCmdChip: {
    backgroundColor: "#0E2952",
    borderWidth: 1,
    borderColor: "#1E4B85",
    borderRadius: radii.pill,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  darkCmdText: { color: "#BAE6FD", fontSize: 11, fontWeight: "700" },
  autoStatusPill: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: "#081C38",
    borderWidth: 1,
    borderColor: "#163863",
    borderRadius: radii.pill,
    paddingVertical: 11,
    paddingHorizontal: 14,
  },
  autoStatusPillLive: {
    borderColor: "#0284C7",
    backgroundColor: "#0B2549",
  },
  autoStatusText: { color: "#BAE6FD", fontSize: 12, fontWeight: "700" },
});
