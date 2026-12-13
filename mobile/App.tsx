import React, { useEffect, useState, useRef } from "react";
import {
  View,
  Text,
  Pressable,
  ScrollView,
  SafeAreaView,
  useWindowDimensions,
  ActivityIndicator,
} from "react-native";
import Feather from "@expo/vector-icons/Feather";
import { api, remember, session } from "./api";
import {
  Button,
  Card,
  Row,
  Review,
  Note,
  green,
  ink,
  mint,
  muted,
  styles as s,
} from "./ui";
import { Welcome, Editor, Ledger, Planner } from "./Forms";
import { Home } from "./Dashboard";
import { Partner, Scan } from "./Safety";
import { Briefings } from "./Briefings";
import { Timeline } from "./Timeline";
import { FeedCard } from "./Feed";
import { Identity } from "./Identity";
import { Ask } from "./Ask";
const tabs = ["Home", "Income", "Plan", "Ask AI", "Profile"];
const icons = ["grid", "layers", "calendar", "message-circle", "user"] as const;
export default function App() {
  const [data, D] = useState<any>(),
    [tab, T] = useState("Home"),
    [draft, E] = useState<any>(),
    [busy, B] = useState(false),
    [msg, M] = useState("");
  const scroll = useRef<ScrollView>(null),
    lock = useRef(false);
  const wide = useWindowDimensions().width > 800;
  const state = data?.state;
  function edit(entry: any) {
    E(entry);
    T("Entry");
    M("");
    scroll.current?.scrollTo({ y: 0 });
  }
  function go(t: string) {
    if (!tabs.includes(t)) return edit({ kind: t });
    T(t);
    M("");
    scroll.current?.scrollTo({ y: 0, animated: false });
  }
  async function run(fn: () => Promise<any>) {
    if (lock.current) return;
    lock.current = true;
    B(true);
    M("");
    try {
      await fn();
    } catch (e: any) {
      M(e.message);
    } finally {
      B(false);
      lock.current = false;
    }
  }
  async function reload() {
    D(await api("overview"));
  }
  useEffect(() => {
    if (session()) run(reload);
  }, []);
  function start(body: any) {
    run(async () => {
      remember(
        (
          await api("code" in body ? "recover" : "signup", {
            ...body,
            confirm: true,
          })
        ).token,
      );
      await reload();
      go("Home");
    });
  }
  function save(path: string, body: any) {
    run(async () => {
      const r = await api(path, { ...body, confirm: true });
      if (path === "delete" || path === "logout") {
        remember("");
        D(null);
        go("Home");
        return;
      }
      await reload();
      if (path === "entry") go(body.entry.kind === "bill" ? "Plan" : "Home");
      M(r.message || "Import complete");
    });
  }
  const common = { data, state, go, save, run, edit };
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: "#f4f8f6" }}>
      <View
        style={{ alignSelf: "center", width: "100%", maxWidth: 1030, flex: 1 }}
      >
        <View style={[s.row, { padding: 18, paddingTop: 26 }]}>
          <View
            style={{ padding: 9, backgroundColor: green, borderRadius: 13 }}
          >
            <Feather name="shield" color="white" size={21} />
          </View>
          <Text style={[s.title, { flex: 1 }]}>ShiftShield</Text>
          {busy && <ActivityIndicator color={green} />}
          <Text
            style={{
              color: green,
              fontWeight: "600",
              fontSize: 12,
              backgroundColor: mint,
              padding: 8,
              borderRadius: 10,
            }}
          >
            Demo data
          </Text>
        </View>
        {msg !== "" && (
          <Pressable
            accessibilityLiveRegion="polite"
            onPress={() => M("")}
            style={{ backgroundColor: "#fff1d5", padding: 13 }}
          >
            <Text style={s.text}>{msg} ×</Text>
          </Pressable>
        )}
        <ScrollView
          ref={scroll}
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={{
            paddingHorizontal: 16,
            paddingBottom: 32,
            gap: 16,
            maxWidth: state && tab === "Home" ? 1030 : 650,
            width: "100%",
            alignSelf: "center",
          }}
        >
          <Text
            style={{
              fontSize: 27,
              fontWeight: "700",
              color: ink,
              letterSpacing: -0.7,
            }}
          >
            {!state
              ? "Know what you keep."
              : tab === "Home"
                ? "Hello, " + state.profile.name
                : tab}
          </Text>
          {!state ? (
            <Welcome start={start} />
          ) : tab === "Home" ? (
            <>
              <Home {...common} wide={wide} />
              <Briefings run={run} />
            </>
          ) : tab === "Income" ? (
            <Ledger {...common} />
          ) : tab === "Entry" ? (
            <Editor {...common} initial={draft} />
          ) : tab === "Plan" ? (
            <>
              <Planner {...common} />
              <Timeline run={run} />
            </>
          ) : tab === "Ask AI" ? (
            <>
              <Ask {...common} />
              <Scan run={run} />
            </>
          ) : (
            <>
              <Card title={state.profile.name}>
                <Note>
                  {state.profile.categories.join(" · ")} ·{" "}
                  {state.profile.language}
                </Note>
                <Note>
                  CSV earnings access is {state.consent ? "on" : "off"}. Grant
                  to preview and save imported shifts. Revoking blocks future
                  imports and keeps earlier entries.
                </Note>
                <Review
                  label={
                    state.consent ? "Revoke CSV access" : "Allow CSV access"
                  }
                  summary={
                    state.consent
                      ? "Disable future CSV imports?"
                      : "Allow earnings CSV imports for this profile?"
                  }
                  save={() => save("consent", { allowed: !state.consent })}
                />
              </Card>
              <Briefings settings run={run} />
              <FeedCard run={run} refresh={reload} />
              <Partner run={run} />
              <Card title="Recent activity">
                {state.audit.map((a: any, i: number) => (
                  <Note key={i}>
                    {a.created_at.slice(0, 10)} · {a.action}
                  </Note>
                ))}
              </Card>
              <Identity run={run} save={save} />
              <Card title="End demo">
                <Note>
                  This session is local to this device or browser tab. Delete
                  the demo to erase its records and return to profile selection.
                </Note>
                <Review
                  label="Delete demo profile"
                  summary="Permanently remove this demo and its history?"
                  save={() => save("delete", {})}
                />
              </Card>
            </>
          )}
        </ScrollView>
        {state && (
          <View
            style={{
              flexDirection: "row",
              backgroundColor: "white",
              borderRadius: 18,
              paddingVertical: 9,
              borderColor: "#dce6e3",
              borderWidth: 1,
            }}
          >
            {tabs.map((x, i) => (
              <Pressable
                key={x}
                accessibilityRole="tab"
                accessibilityLabel={x}
                accessibilityState={{ selected: tab === x }}
                style={{
                  flex: 1,
                  alignItems: "center",
                  gap: 4,
                  paddingVertical: 7,
                  backgroundColor: tab === x ? mint : "white",
                  borderRadius: 14,
                }}
                onPress={() => go(x)}
              >
                <Feather
                  name={icons[i]}
                  color={tab === x ? green : muted}
                  size={20}
                />
                <Text
                  style={{
                    fontWeight: "600",
                    fontSize: 12,
                    color: tab === x ? green : muted,
                  }}
                >
                  {x}
                </Text>
              </Pressable>
            ))}
          </View>
        )}
      </View>
    </SafeAreaView>
  );
}
