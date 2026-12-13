import React from "react";
import { Text, View } from "react-native";
import { LinearGradient } from "expo-linear-gradient";
import Feather from "@expo/vector-icons/Feather";
import {
  Button,
  Pair,
  Note,
  Card,
  Row,
  money,
  dateLabel,
  styles as s,
  green,
  mint,
  rust,
  ink,
} from "./ui";
export function Budget({
  p,
  cash,
  reserve,
}: {
  p: any;
  cash: string;
  reserve: string;
}) {
  return (
    <>
      <Note>
        {dateLabel(p.start)} – {dateLabel(p.end)} · 7 days including today
      </Note>
      <Pair label="Available now · entered" value={money(cash)} />
      <Pair label="+ Income · estimated" value={money(p.income)} />
      <Pair label="− Essentials due" value={money(p.essentials)} />
      <Pair label="Estimated closing funds" value={money(p.closing)} />
      <Pair label="− Chosen reserve" value={money(reserve)} />
      <Pair
        label={p.safe < 0 ? "Estimated shortfall" : "Estimated safe to spend"}
        value={money(p.safe)}
      />
      <Note>
        {p.safe == null ? "Set cash and expected income in Plan. " : " "}
        Includes only listed commitments. Enter current cash after past costs.
        Future earnings can change.
      </Note>
    </>
  );
}
export function Home({ data, go, wide }: any) {
  const { state, radar: r, plan: p } = data,
    t = r.recent;
  const daily = Object.entries(t.daily),
    max = Math.max(1, ...daily.map(([, x]) => Number(x)));
  return (
    <View
      style={{
        flexDirection: wide ? "row" : "column",
        gap: 16,
        alignItems: "stretch",
      }}
    >
      <View style={[s.stack, wide && { flex: 1.2 }]}>
        <LinearGradient
          colors={["#063f40", "#006354"]}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={{ borderRadius: 24, padding: 23, gap: 10, overflow: "hidden" }}
        >
          {[150, 200, 250].map((n) => (
            <View
              key={n}
              style={{
                position: "absolute",
                width: n,
                height: n,
                borderRadius: n,
                borderWidth: 1,
                borderColor: "#ffffff24",
                top: 55 - n / 2,
                right: -n / 2 + 13,
              }}
            />
          ))}
          <Row>
            <Feather name="briefcase" color="#a8eed6" size={18} />
            <Text style={{ color: "#d6fff0", fontSize: 15, fontWeight: "600" }}>
              Net work earnings
            </Text>
          </Row>
          <Text style={s.hero}>{money(t.net)}</Text>
          <Text style={{ color: "#d6fff0" }}>
            {dateLabel(t.start)} – {dateLabel(t.end)} · After recorded costs
          </Text>
          <View
            style={{
              height: 1,
              backgroundColor: "#ffffff40",
              marginVertical: 7,
            }}
          />
          <Row>
            {[
              ["Gross", t.gross],
              ["Deductions", t.deductions],
              ["Work costs", t.work],
            ].map(([k, v]) => (
              <View key={k} style={{ flex: 1, gap: 5 }}>
                <Text style={{ color: "#cbf8e3", fontSize: 13 }}>{k}</Text>
                <Text
                  style={{ fontWeight: "600", color: "white", fontSize: 18 }}
                >
                  {money(v)}
                </Text>
              </View>
            ))}
          </Row>
        </LinearGradient>
        <Row>
          <Button label="Add income" icon="plus" on={() => go("income")} />
          <Button label="Add expense" soft icon="minus" on={() => go("work")} />
          <Button
            label="Ask ShiftShield"
            icon="message-circle"
            soft
            on={() => go("Ask AI")}
          />
        </Row>
        <Card title="Daily gross income">
          <View
            style={{ flexDirection: "row", gap: 4, alignItems: "flex-end" }}
          >
            {daily.map(([day, v], i) => (
              <View key={day} style={{ flex: 1, alignItems: "center", gap: 6 }}>
                <Text
                  numberOfLines={1}
                  adjustsFontSizeToFit
                  style={{ fontSize: 11, color: ink }}
                >
                  {money(v)}
                </Text>
                <View
                  style={{
                    width: "65%",
                    height: Math.max(2, (Number(v) / max) * 88),
                    backgroundColor: i === 6 ? green : "#80d9b9",
                    borderRadius: 6,
                  }}
                />
                <Note>{day.slice(-2)}</Note>
              </View>
            ))}
          </View>
          <Note>Day of month · Missing entries appear as zero.</Note>
          {Object.entries(t.sources).map(([k, v]) => (
            <Pair key={k} label={k} value={money(v)} />
          ))}
          <Pair label="Household costs · separate" value={money(t.household)} />
        </Card>
      </View>
      <View style={[s.stack, wide && { flex: 1 }]}>
        <View
          style={[
            s.card,
            r.alert && { backgroundColor: "#fff4e4", borderColor: "#f4d8b1" },
          ]}
        >
          <Row>
            <Feather name="activity" color={r.alert ? rust : green} size={21} />
            <Text style={s.title}>Income Shock Radar</Text>
          </Row>
          <Text
            style={{
              fontWeight: "700",
              fontSize: 19,
              color: r.alert ? rust : green,
            }}
          >
            {r.change == null
              ? "More history needed"
              : (r.alert ? "Drop detected" : "Below alert threshold") +
                " · " +
                Number(r.change).toFixed(1) +
                "%"}
          </Text>
          <Note>
            {dateLabel(r.previous.start)} – {dateLabel(r.previous.end)} vs{" "}
            {dateLabel(t.start)} – {dateLabel(t.end)}. Requires 21 days with
            income ({r.observed} recorded). Flags a drop of {r.threshold}% or
            more in daily gross.
          </Note>
          {r.change != null && (
            <>
              <Pair
                label="Daily average · 14 days → 7 days"
                value={money(r.baseline) + " → " + money(r.average)}
              />
              <Note>
                Daily change {money(r.difference)} divided by the earlier
                average.{" "}
                {r.alert ? "Review upcoming bills if this continues. " : ""}Past
                shifts may not repeat.
              </Note>
            </>
          )}
          <Button
            label="Test a scenario"
            icon="sliders"
            on={() => go("Plan")}
          />
        </View>
        <Card title="Next 7 days · gross forecast">
          {data.forecast.estimate == null ? (
            <Note>
              Needs three consecutive weeks with recorded income every day.
            </Note>
          ) : (
            <>
              <Pair
                label="Experimental estimate"
                value={money(data.forecast.estimate)}
              />
              <Pair
                label="Illustrative range"
                value={
                  money(data.forecast.low) + " – " + money(data.forecast.high)
                }
              />
              <Note>
                Weekly gross, oldest first ·{" "}
                {data.forecast.weeks.map(money).join(", ")}. Each new week gets
                50% weight. Range adds and subtracts the largest historical
                forecast error, floored at zero.
              </Note>
              <Note>
                Mean absolute error {money(data.forecast.mean_error)} over{" "}
                {data.forecast.holdouts} held-out week(s). Limited data. Future
                earnings can fall outside this range. Your saved plan stays
                separate.
              </Note>
            </>
          )}
        </Card>
        <Card title="Spending plan">
          <Budget p={p} {...state.plan} />
          {p.due.map((b: any, i: number) => (
            <Pair
              key={i}
              label={b.label + " · " + dateLabel(b.day)}
              value={money(b.amount)}
            />
          ))}
          <Button label="Manage plan" soft on={() => go("Plan")} />
        </Card>
      </View>
    </View>
  );
}
