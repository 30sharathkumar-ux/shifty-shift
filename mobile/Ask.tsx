import React, { useState } from "react";
import { Text, Platform } from "react-native";
import { api } from "./api";
import { Button, Options, Note, Field, Card, Row, styles as s } from "./ui";
import { Budget } from "./Dashboard";
export function Ask({ state, go, run, edit }: any) {
  const [q, Q] = useState(""),
    [lang, L] = useState(state.profile.language),
    [answer, A] = useState<any>(),
    [status, S] = useState("");
  const browser: any = Platform.OS === "web" ? window : {};
  const Speech = browser.SpeechRecognition || browser.webkitSpeechRecognition;
  const locale = lang === "English" ? "en-IN" : "kn-IN";
  function listen() {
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
    const u = new browser.SpeechSynthesisUtterance(answer.reply);
    u.lang = locale;
    browser.speechSynthesis.speak(u);
  }
  return (
    <Card title="Ask ShiftShield">
      <Note>
        Rule-based copilot · Uses your recorded figures. Try one question at a
        time.
      </Note>
      <Options
        items={["English", "Kannada"]}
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
        {Speech
          ? "Your browser may send speech to its recognition service. Use fictional data only."
          : "Speech input unavailable here. Type instead."}{" "}
        {status}
      </Note>
      <Row>
        {Speech && <Button label="Speak" icon="mic" soft on={listen} />}
        <Button
          label="Ask"
          on={() =>
            run(async () => A(await api("ask", { text: q, language: lang })))
          }
        />
      </Row>
      {answer && (
        <>
          <Note>Tool · {answer.tool}</Note>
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
            {browser.speechSynthesis && (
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
