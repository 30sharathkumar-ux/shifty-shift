import React, { useState } from "react";
import { Text, Platform } from "react-native";
import { api } from "./api";
import { Button, Options, Note, Field, Card, Row, styles as s } from "./ui";
import * as Audio from "expo-speech";
import { requireOptionalNativeModule } from "expo";
import { Budget } from "./Dashboard";
export function Ask({ state, go, run, edit }: any) {
  const [mode, setMode] = useState("Local rules");
  const [q, Q] = useState(""),
    [lang, L] = useState(state.profile.language),
    [answer, A] = useState<any>(),
    [status, S] = useState("");
  const browser: any = Platform.OS === "web" ? window : {};
  const Speech = browser.SpeechRecognition || browser.webkitSpeechRecognition;
  const locale =
    lang === "English" ? "en-IN" : lang === "Hindi" ? "hi-IN" : "kn-IN";
  const native =
    Platform.OS !== "web" &&
    requireOptionalNativeModule("ExpoSpeechRecognition")
      ? (
          require("expo-speech-recognition") as typeof import("expo-speech-recognition")
        ).ExpoSpeechRecognitionModule
      : null;
  React.useEffect(() => {
    if (!native) return;
    const listeners = [
      native.addListener("result", (event) => {
        if (event.isFinal && event.results.length) {
          Q(event.results[0].transcript);
          A(null);
          S("Review the transcript before asking.");
        }
      }),
      native.addListener("error", () => S("Speech unavailable. Try typing.")),
    ];
    return () => {
      listeners.forEach((x) => x.remove());
      native.abort();
      void Audio.stop();
    };
  }, [native]);
  function listen() {
    if (native)
      return run(async () => {
        if (!(await native.requestPermissionsAsync()).granted)
          throw Error("Microphone disabled. Type instead.");
        native.start({ lang: locale, interimResults: false });
        S("Listening…");
      });
    const mic = new Speech();
    mic.lang = locale;
    mic.onresult = (e: any) => {
      Q(e.results[0][0].transcript);
      S("Review the transcript before asking.");
      A(null);
    };
    mic.onerror = () => S("Speech unavailable. Type your question instead.");
    mic.onend = () =>
      S((x) => (x === "Listening…" ? "No transcript. Try typing." : x));
    mic.start();
    S("Listening…");
  }
  function speak() {
    if (Platform.OS !== "web")
      return Audio.speak(answer.reply, { language: locale });
    const u = new browser.SpeechSynthesisUtterance(answer.reply);
    u.lang = locale;
    browser.speechSynthesis.speak(u);
  }
  return (
    <Card title="Ask ShiftShield">
      <Note>
        One question at a time. Optional model routing sends only your question
        to the configured provider. Use fictional details.
      </Note>
      <Options
        items={["Local rules", "Use model"]}
        value={mode}
        set={setMode}
      />
      <Options
        items={["English", "Kannada", "Hindi"]}
        value={lang}
        set={(x) => {
          L(x);
          A(null);
        }}
      />
      {[
        "What are my net earnings?",
        "What if income falls 35%?",
        "Spent 180 on petrol yesterday",
        "मेरी कमाई कितनी है?",
        "ಈ ತಿಂಗಳು ಬಾಡಿಗೆ ಕೊಡಬಹುದೇ?",
      ].map((x) => (
        <Button
          key={x}
          label={x}
          soft
          on={() => {
            Q(x);
            A(null);
            if (x.startsWith("ಈ")) L("Kannada");
            if (x.startsWith("मे")) L("Hindi");
          }}
        />
      ))}
      <Field
        label="Your question"
        value={q}
        multi
        set={(x) => {
          Q(x);
          A(null);
        }}
      />
      <Note>
        {Speech || native
          ? "Your device may send speech to its recognition service. Use fictional data only."
          : "Speech input unavailable here. Type instead."}{" "}
        {status}
      </Note>
      <Row>
        {(Speech || native) && (
          <Button label="Speak" icon="mic" soft on={listen} />
        )}
        <Button
          label="Ask"
          on={() =>
            run(async () =>
              A(
                await api("ask", {
                  text: q,
                  language: lang,
                  use_model: mode === "Use model",
                }),
              ),
            )
          }
        />
      </Row>
      {answer && (
        <>
          <Note>
            Tool · {answer.tool} ·{" "}
            {answer.engine === "fallback"
              ? "Model unavailable, used rules"
              : answer.engine}
          </Note>
          <Text style={s.text}>{answer.reply}</Text>
          {answer.scenario && (
            <Budget
              p={answer.scenario.hypothetical}
              cash={state.plan.cash}
              reserve={answer.scenario.reserve}
            />
          )}
          {answer.draft && (
            <Button
              label="Review draft"
              on={() => edit({ ...answer.draft, fromAssistant: true })}
            />
          )}
          <Row>
            {(browser.speechSynthesis || Platform.OS !== "web") && (
              <Button soft label="Read aloud" on={speak} />
            )}
            <Button soft label="View records" on={() => go("Income")} />
            <Button soft label="Plan details" on={() => go("Plan")} />
          </Row>
        </>
      )}
    </Card>
  );
}
