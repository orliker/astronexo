const { Client, LocalAuth } = require("whatsapp-web.js");
const qrcode = require("qrcode-terminal");
const QRImg = require("qrcode");
const fs = require("fs");
const path = require("path");
const { execFile, execFileSync } = require("child_process");

const QR_PNG = path.join(__dirname, "QR_whatsapp.png");
const LOG = path.join(__dirname, "bot_estado.log");

// Cerrar Brave antes de empezar: puppeteer no puede abrir el perfil si Brave ya
// lo tiene bloqueado. El usuario no usa el PC mientras el bot trabaja.
try {
  execFileSync("taskkill", ["/F", "/IM", "brave.exe"], { stdio: "ignore" });
} catch (_) { /* Brave ya estaba cerrado, perfecto */ }

function log(...parts) {
  const line = parts.join(" ");
  console.log(line);
  try {
    fs.appendFileSync(LOG, `${new Date().toISOString()} ${line}\n`, "utf8");
  } catch (_) {}
}

function argValue(name, fallback = null) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function digits(value) {
  return String(value || "").replace(/\D/g, "");
}

function readJson(file, fallback) {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (_) {
    return fallback;
  }
}

const payloadPath = argValue("--payload");
if (!payloadPath) {
  console.error("Falta --payload <archivo.json>");
  process.exit(2);
}

const pauseMin = Number(argValue("--pause-min", "55000"));
const pauseMax = Number(argValue("--pause-max", "75000"));
const ackTimeout = Number(argValue("--ack-timeout", "12000"));
const payload = readJson(payloadPath, []);
const results = [];
let qrOpened = false;
const pendingAcks = new Map();

// IMPORTANTE: durante el ARRANQUE, whatsapp-web.js lanza rejections transitorios
// (p.ej. "Execution context was destroyed" mientras WhatsApp Web navega) de los que
// se RECUPERA solo. Si matamos el proceso al primer rejection, nunca conecta (ese
// era el bug). Por eso aqui solo LOGUEAMOS y dejamos que el cliente siga; solo
// salimos de verdad si ya estabamos conectados y enviando (ready=true).
let listo = false;

process.on("unhandledRejection", (err) => {
  const msg = err && err.message ? err.message : String(err);
  log("Rejection transitorio (ignorado durante arranque):", msg);
  if (listo) {
    console.log("ASTRONEXO_WHATSAPP_RESULTS=" + JSON.stringify(results));
    process.exit(1);
  }
});

process.on("uncaughtException", (err) => {
  const msg = err && err.message ? err.message : String(err);
  log("Excepcion (ignorada durante arranque):", msg);
  if (listo) {
    console.log("ASTRONEXO_WHATSAPP_RESULTS=" + JSON.stringify(results));
    process.exit(1);
  }
});

// Usar el BRAVE PERSONAL del usuario CON SU PERFIL ya logueado en WhatsApp Web.
// Asi NO pide QR ni abre una segunda ventana vacia: entra directo con su sesion.
// IMPORTANTE: Brave debe estar CERRADO antes de lanzar (el perfil se bloquea si
// esta abierto). El usuario no usa el PC mientras el bot trabaja.
function rutaBrave() {
  const rutas = [
    "C:\\Program Files\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
    "C:\\Program Files (x86)\\BraveSoftware\\Brave-Browser\\Application\\brave.exe",
    path.join(process.env.LOCALAPPDATA || "", "BraveSoftware\\Brave-Browser\\Application\\brave.exe"),
  ];
  for (const r of rutas) {
    try { if (fs.existsSync(r)) return r; } catch (_) {}
  }
  return undefined;
}

const PERFIL_BRAVE = path.join(
  process.env.LOCALAPPDATA || "",
  "BraveSoftware\\Brave-Browser\\User Data"
);

const client = new Client({
  // NO usamos LocalAuth: la sesion vive en el perfil real de Brave del usuario.
  puppeteer: {
    headless: false,                 // visible: usa la sesion del perfil tal cual
    executablePath: rutaBrave(),
    userDataDir: PERFIL_BRAVE,        // <-- TU perfil, ya logueado en WhatsApp Web
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--profile-directory=Default",
    ],
  },
});

client.on("qr", (qr) => {
  qrcode.generate(qr, { small: true });
  QRImg.toFile(QR_PNG, qr, { width: 480, margin: 2 })
    .then(() => {
      log("QR guardado:", QR_PNG);
      if (!qrOpened) {
        qrOpened = true;
        execFile("cmd", ["/c", "start", "", QR_PNG]);
      }
    })
    .catch((e) => log("No pude guardar QR:", e.message));
  log("Escanea el QR con WhatsApp > Dispositivos vinculados.");
});

client.on("auth_failure", (message) => {
  log("Fallo de autenticacion:", message);
});

client.on("message_ack", (message, ack) => {
  const id = message && message.id && message.id._serialized;
  const pending = id ? pendingAcks.get(id) : null;
  if (pending && ack >= 1) {
    clearTimeout(pending.timer);
    pendingAcks.delete(id);
    pending.resolve(ack);
  }
});

function waitForAck(message) {
  const id = message && message.id && message.id._serialized;
  if (!id) return Promise.resolve(null);
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      pendingAcks.delete(id);
      resolve(null);
    }, ackTimeout);
    pendingAcks.set(id, { resolve, timer });
  });
}

// Registro inmediato de enviados (anti-reenvio aunque se corte el proceso).
const SENTFILE = path.join(__dirname, "whatsapp_enviados.json");
function registrarEnviado(num, nombre) {
  let sent = {};
  try { sent = JSON.parse(fs.readFileSync(SENTFILE, "utf8")); } catch (_) {}
  const hoy = new Date().toISOString().slice(0, 10);
  sent[num] = { nombre: nombre || "", dia: hoy, ts: Date.now() };
  try { fs.writeFileSync(SENTFILE, JSON.stringify(sent, null, 2), "utf8"); } catch (_) {}
}

async function sendAll() {
  log(`WhatsApp conectado. Candidatos recibidos: ${payload.length}`);

  for (const item of payload) {
    const num = digits(item.telefono);
    if (!num || num.length < 8 || num.length > 15) {
      results.push({ index: item.index, telefono: item.telefono, status: "invalid_number" });
      log("Numero invalido:", item.nombre || item.telefono);
      continue;
    }

    try {
      const registered = await client.getNumberId(num);
      if (!registered) {
        results.push({ index: item.index, telefono: item.telefono, status: "no_whatsapp", digits: num });
        log("Sin WhatsApp:", item.nombre || num);
        continue;
      }

      log("Enviando a", item.nombre || num, `(${num})...`);
      const message = await client.sendMessage(registered._serialized, item.mensaje || "");
      const ack = await waitForAck(message);
      results.push({
        index: item.index,
        telefono: item.telefono,
        status: ack ? "sent" : "sent_unconfirmed",
        digits: num,
        chatId: registered._serialized,
        messageId: message && message.id && message.id._serialized,
        ack,
      });
      log(ack ? "Enviado confirmado:" : "Enviado sin ack inmediato:", item.nombre || num);
      // ANTI-REENVIO: registrar el numero como enviado INMEDIATAMENTE, no al final.
      // Asi, aunque el proceso se corte, este numero NO se reenvia la proxima vez.
      registrarEnviado(num, item.nombre);

      if (pauseMax > 0 && item !== payload[payload.length - 1]) {
        const wait = pauseMin + Math.random() * Math.max(0, pauseMax - pauseMin);
        log(`Pausa humana ${Math.round(wait / 1000)}s...`);
        await sleep(wait);
      }
    } catch (e) {
      results.push({ index: item.index, telefono: item.telefono, status: "error", error: e.message, digits: num });
      log("Fallo con", item.nombre || num, "-", e.message);
    }
  }

  console.log("ASTRONEXO_WHATSAPP_RESULTS=" + JSON.stringify(results));
  await client.destroy();
}

client.on("ready", () => {
  listo = true;   // a partir de aqui, un error si es fatal
  sendAll()
    .then(() => process.exit(0))
    .catch(async (e) => {
      log("Error general:", e.message);
      console.log("ASTRONEXO_WHATSAPP_RESULTS=" + JSON.stringify(results));
      try { await client.destroy(); } catch (_) {}
      process.exit(1);
    });
});

// Red de seguridad: si en 120s no llego a 'ready' ni 'qr', salimos para no
// quedarnos colgados (el .bat puede reintentar).
setTimeout(() => {
  if (!listo) {
    log("No se conecto en 120s. Salgo (reintenta o re-vincula con --ver-qr).");
    console.log("ASTRONEXO_WHATSAPP_RESULTS=" + JSON.stringify(results));
    process.exit(1);
  }
}, 120000);

// initialize() puede lanzar un rejection transitorio del que whatsapp-web.js se
// recupera por eventos; por eso NO matamos el proceso aqui (lo hace el handler
// global solo si ya estabamos 'listo', o el timeout de arriba).
client.initialize().catch((e) => {
  log("initialize() lanzo (puede recuperarse):", e && e.message ? e.message : String(e));
});
