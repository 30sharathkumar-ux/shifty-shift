import React, { useState } from "react";
import {
  Modal,
  View,
  Text,
  SafeAreaView,
  ScrollView,
  useWindowDimensions,
} from "react-native";
import { Button, Row, mint, ink } from "./ui";

const slides = [
  [
    "ShiftShield",
    "What can Ravi spend if his income falls again?",
    "A seven-day budget for a driver who also delivers food.",
    "Synthetic worker demo",
  ],
  [
    "How the app calculates earnings",
    "Ravi records shifts in React Native. FastAPI checks each entry and stores it in his PostgreSQL ledger.",
    "Python subtracts ₹450 in work costs from ₹4,550 in gross earnings. The LangGraph copilot uses the same calculation to explain the ₹4,100 result.",
    "ShiftShield architecture and Ravi’s sample ledger",
  ],
  [
    "Where ShiftShield fits",
    "The team’s review highlights gig worker credit at GigCash and irregular income budgeting at Finviro.",
    "ShiftShield connects the two questions Ravi faces after a slow week. How much did I keep after work costs? What happens to my budget if earnings fall again?",
    "ShiftShield product blueprint, section 6.2. Competitor descriptions need independent verification.",
  ],
  [
    "A second 35% drop leaves ₹250",
    "Ravi has ₹4,500 and expects ₹3,000. After ₹5,200 in commitments and a ₹1,000 reserve, he expects ₹1,300 left.",
    "If he earns ₹1,950 instead, the same bills and reserve leave ₹250. The result depends on when the money arrives.",
    "Ravi’s hypothetical seven-day plan",
  ],
  [
    "What remains to test",
    "The radar needs 21 days with recorded income. Workers who skip shifts may never get an alert. The next trial should distinguish days off from missing records.",
    "The copilot understands a limited set of phrases. Test Kannada speech on workers’ devices and review data protection before using real records.",
    "The Paytm demo simulates every status. Live payouts require partner approval.",
  ],
];
export function Briefing() {
  const [i, set] = useState(-1),
    big = useWindowDimensions().width > 700;
  const slide = slides[i];
  return (
    <>
      <Button soft label="View demo slides" icon="monitor" on={() => set(0)} />
      <Modal visible={!!slide} onRequestClose={() => set(-1)}>
        {slide && (
          <SafeAreaView style={{ flex: 1, backgroundColor: "#053e3d" }}>
            <ScrollView
              contentContainerStyle={{
                flexGrow: 1,
                justifyContent: "center",
                alignSelf: "center",
                width: "100%",
                maxWidth: 1140,
                padding: big ? 60 : 25,
                gap: big ? 30 : 20,
              }}
            >
              <Text
                style={{
                  fontSize: big ? 46 : 31,
                  fontWeight: "700",
                  color: mint,
                }}
              >
                {slide[0]}
              </Text>
              {slide.slice(1, 3).map((t) => (
                <Text
                  key={t}
                  style={{
                    fontSize: big ? 26 : 19,
                    lineHeight: big ? 38 : 29,
                    color: "white",
                  }}
                >
                  {t}
                </Text>
              ))}
              <Text style={{ color: "#a6d6c7", fontSize: 14 }}>{slide[3]}</Text>
              <Row>
                {i > 0 && <Button label="Back" on={() => set(i - 1)} />}
                <Text style={{ color: "white" }}>
                  {i + 1} / {slides.length}
                </Text>
                {i < slides.length - 1 && (
                  <Button soft label="Next" on={() => set(i + 1)} />
                )}
                <Button label="Close" on={() => set(-1)} />
              </Row>
            </ScrollView>
          </SafeAreaView>
        )}
      </Modal>
    </>
  );
}
