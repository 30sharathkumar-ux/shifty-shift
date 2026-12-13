import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";
const web = Platform.OS === "web";
const base =
  process.env.EXPO_PUBLIC_API_URL ||
  (web
    ? location.port === "8081"
      ? "http://127.0.0.1:8000"
      : ""
    : "http://10.0.2.2:8000");
export const session = () =>
  web ? sessionStorage.getItem("shield") : SecureStore.getItem("shield");
export function remember(token: string) {
  if (web) sessionStorage.setItem("shield", token);
  else SecureStore.setItem("shield", token);
}
export async function api(path: string, data?: object) {
  const r = await fetch(base + "/api/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + (session() || "none"),
      "Content-Type": "application/json",
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  const result = await r.json();
  if (!r.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : result.detail
            ?.map((x: any) => x.loc.slice(1).join(" ") + " " + x.msg)
            .join(", ") || "Check your entries",
    );
  return result;
}
