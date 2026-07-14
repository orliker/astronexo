// Verifica REALMENTE que numeros tienen WhatsApp, usando getNumberId.
// Lee un JSON con [{telefono, nombre, ...}] y devuelve cuales estan en WhatsApp.
// Usa el perfil de Brave del usuario (sesion ya logueada), como send_batch.js.
const { Client } = require("whatsapp-web.js");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const LOG = path.join(__dirname, "bot_estado.log");
function log(...p) {
  const line = p.join(" ");
  console.log(line);
  try { fs.appendFileSync(LOG, `${new Date().toISOString()} [verify] ${line}\n`, "utf8"); } catch (_) {}
}

function arg(name) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : null;
}
function digits(v) { return String(v || "").replace(/\D/g, ""); }

const inFile = arg("--in");
const outFile = arg("--out");
if (!inFile || !outFile) { console.error("Falta --in y --out"); process.exit(2); }
const candidatos = JSON.parse(fs.readFileSync(inFile, "utf8"));
const resultados = [];

let listo = false;
process.on("unhandledRejection", (e) => { log("rejection(ignorado arranque):", e && e.message); if (listo) { volcar(); process.exit(1); } });
process.on("uncaughtException", (e) => { log("excepcion(ignorada arranque):", e && e.message); if (listo) { volcar(); process.exit(1); } });

function volcar() {
  try { fs.writeFileSync(outFile, JSON.stringify(resultados, null, 2), "utf8"); } catch (_) {}
}

function rutaBrave() {
  const rutas = [
    "C:\\Program Files\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
    "C:\\Program Files (x86)\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
    path.join(process.env.LOCALAPPDATA || "", "BraveSoftware\\Brave-Browser\\Application\\brave.exe"),
  ];
  for (const r of rutas) { try { if (fs.existsSync(r)) return r; } catch (_) {} }
  return undefined;
}

try { execFileSync("taskkill", ["/F", "/IM", "brave.exe"], { stdio: "ignore" }); } catch (_) {}

const client = new Client({
  puppeteer: {
    headless: false,
    executablePath: rutaBrave(),
    userDataDir: path.join(process.env.LOCALAPPDATA || "", "BraveSoftware\\Brave-Browser\\User Data"),
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--profile-directory=Default"],
  },
});

client.on("ready", async () => {
  listo = true;
  log(`Conectado. Verificando ${candidatos.length} numeros...`);
  let ok = 0;
  for (const c of candidatos) {
    const num = digits(c.telefono);
    if (num.length < 8 || num.length > 15) {
      resultados.push({ ...c, tiene_whatsapp: false, motivo: "formato" });
      continue;
    }
    try {
      const id = await client.getNumberId(num);
      const tiene = !!id;
      if (tiene) ok++;
      resultados.push({ ...c, tiene_whatsapp: tiene, chatId: tiene ? id._serialized : null });
      log(`${tiene ? "SI" : "no"}  ${c.nombre || num} (${num})`);
    } catch (e) {
      resultados.push({ ...c, tiene_whatsapp: false, motivo: "error:" + (e && e.message) });
      log(`err ${num}: ${e && e.message}`);
    }
    // micro-pausa para no saturar (verificar no es enviar, riesgo bajo)
    await new Promise((r) => setTimeout(r, 800 + Math.random() * 700));
    volcar(); // guardado incremental
  }
  log(`Verificacion terminada. Con WhatsApp: ${ok}/${candidatos.length}`);
  volcar();
  await client.destroy().catch(() => {});
  process.exit(0);
});

setTimeout(() => { if (!listo) { log("No conecto en 120s. Salgo."); volcar(); process.exit(1); } }, 120000);
client.initialize().catch((e) => log("initialize lanzo (puede recuperarse):", e && e.message));
