import Postgres from "embedded-postgres";
import { existsSync, readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { join } from "node:path";
import { homedir } from "node:os";
const root = join(process.env.LOCALAPPDATA || homedir(), "ShiftShieldDemo");
mkdirSync(root, { recursive: true });
const file = join(root, "password"),
  databaseDir = join(root, "pg17");
if (!existsSync(file))
  writeFileSync(file, randomBytes(32).toString("hex"), { mode: 0o600 });
const pg = new Postgres({
  databaseDir,
  user: "shield",
  password: readFileSync(file, "utf8"),
  port: 55439,
  persistent: true,
  authMethod: "scram-sha-256",
  initdbFlags: ["--encoding=UTF8", "--locale=C"],
});
if (!existsSync(join(databaseDir, "PG_VERSION"))) await pg.initialise();
await pg.start();
console.log("ShiftShield database ready");
process.on("SIGINT", async () => {
  await pg.stop();
  process.exit();
});
