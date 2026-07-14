/**
 * BOT DE WHATSAPP - AstroNexo
 * 1) Al conectar, envia el mensaje personalizado a los leads del canal whatsapp
 *    (con pausas humanas y un tope diario).
 * 2) Escucha respuestas y contesta solo con IA (via responder_wpp.py), filtrando
 *    y escalando los interesados a la bandeja caliente.
 *
 * AVISO: automatizar WhatsApp va contra sus terminos. Usa un numero SECUNDARIO.
 *
 * Instalar:  npm install        (dentro de la carpeta whatsapp_bot)
 * Arrancar:  node bot.js        (escanea el QR la primera vez)
 */
const { Client, LocalAuth } = require("whatsapp-web.js");
const qrcode = require("qrcode-terminal");
const QRImg = require("qrcode");
const fs = require("fs");
const path = require("path");
const { execFileSync, execFile } = require("child_process");

const QR_PNG = path.join(__dirname, "QR_whatsapp.png");
let qrAbierto = false;

// Tee de console.log a un archivo, para poder diagnosticar las ejecuciones.
const LOG = path.join(__dirname, "bot_estado.log");
const _clog = console.log;
console.log = (...a) => {
  _clog(...a);
  try { fs.appendFileSync(LOG, new Date().toISOString() + " " + a.join(" ") + "\n"); } catch (e) {}
};

const DIR = path.join(__dirname, "..");
const LEADS = path.join(DIR, "leads.json");
const SENTFILE = path.join(__dirname, "whatsapp_enviados.json");

const MAX_ENVIOS_DIA = 15;            // tope seguro para numero personal
const PAUSA_MIN = 55000, PAUSA_MAX = 75000; // ~1 minuto entre envios (humano, anti-bloqueo)

function leerJSON(f, def) {
  try { return JSON.parse(fs.readFileSync(f, "utf8")); } catch (e) { return def; }
}
function soloDigitos(s) { return (s || "").replace(/\D/g, ""); }

let sent = leerJSON(SENTFILE, {});
function guardarSent() { fs.writeFileSync(SENTFILE, JSON.stringify(sent, null, 2)); }

const client = new Client({
  authStrategy: new LocalAuth({ clientId: "astronexo" }),
  puppeteer: { args: ["--no-sandbox", "--disable-setuid-sandbox"] },
});

client.on("qr", (q) => {
  qrcode.generate(q, { small: true });
  // Guarda el QR como imagen PNG (se escanea mejor) y la abre la primera vez.
  QRImg.toFile(QR_PNG, q, { width: 480, margin: 2 })
    .then(() => {
      console.log("QR guardado como imagen: " + QR_PNG);
      if (!qrAbierto) { qrAbierto = true; execFile("cmd", ["/c", "start", "", QR_PNG]); }
    })
    .catch((e) => console.log("No pude guardar PNG:", e.message));
  console.log("\nEscanea el QR (imagen QR_whatsapp.png) con WhatsApp > Dispositivos vinculados.\n");
});

client.on("auth_failure", (m) => console.log("Fallo de autenticacion:", m));
client.on("disconnected", (r) => console.log("Desconectado:", r));

client.on("ready", async () => {
  console.log("WhatsApp CONECTADO correctamente.");
  if (fs.existsSync(path.join(__dirname, "PAUSA_ENVIOS"))) {
    console.log("Envios EN PAUSA (archivo PAUSA_ENVIOS). Solo escuchando respuestas. No se enviara nada.");
    return;
  }
  console.log("Empezando envios de hoy...");
  const leads = leerJSON(LEADS, []);
  const hoy = new Date().toISOString().slice(0, 10);
  // Solo cuentan los envios REALES (no los numeros sin WhatsApp que se saltan).
  const enviadosHoy = Object.values(sent).filter((s) => s.dia === hoy && s.estado !== "sin_wa").length;
  let cupo = Math.max(0, MAX_ENVIOS_DIA - enviadosHoy);

  // Moviles primero (son los que tienen WhatsApp; los fijos casi nunca).
  const esMovil = (t) => {
    t = soloDigitos(t);
    if (t.startsWith("351")) return t[3] === "9";
    if (t.startsWith("34")) return t[2] === "6" || t[2] === "7";
    return true;
  };
  // Candidatos (mobiles primero). NO cortamos a cupo: iteramos saltando los
  // numeros sin WhatsApp y paramos al lograr 'cupo' ENVIOS REALES.
  const candidatos = leads
    .filter((l) => l.canal === "whatsapp" && l.telefono && !sent[soloDigitos(l.telefono)])
    .sort((a, b) => (esMovil(b.telefono) ? 1 : 0) - (esMovil(a.telefono) ? 1 : 0));

  console.log(`Candidatos: ${candidatos.length} (a enviar hoy: ${cupo})`);
  let enviadosAhora = 0;
  for (const l of candidatos) {
    if (enviadosAhora >= cupo) break;
    const num = soloDigitos(l.telefono);
    const chatId = num + "@c.us";
    try {
      const reg = await client.getNumberId(num);
      if (!reg) { console.log("Sin WhatsApp:", l.nombre); sent[num] = { nombre: l.nombre, dia: hoy, estado: "sin_wa" }; guardarSent(); continue; }
      await client.sendMessage(reg._serialized, l.mensaje);
      enviadosAhora++;
      sent[num] = { nombre: l.nombre, dia: hoy, oferta: l.oferta, nicho: l.nicho, ciudad: l.ciudad, ts: Date.now() };
      guardarSent();
      console.log("Enviado a", l.nombre);
      await new Promise((r) => setTimeout(r, PAUSA_MIN + Math.random() * (PAUSA_MAX - PAUSA_MIN)));
    } catch (e) {
      console.log("Fallo con", l.nombre, "-", e.message);
    }
  }
  console.log("Envios de hoy terminados. Escuchando respuestas (deja esta ventana abierta)...");
});

client.on("message", async (msg) => {
  if (msg.fromMe || msg.isStatus) return;
  const num = soloDigitos(msg.from);
  if (!sent[num]) return; // solo respondemos a quien contactamos
  try {
    const out = execFileSync("python", [path.join(DIR, "responder_wpp.py"), num, msg.body || ""], {
      encoding: "utf8", timeout: 60000,
    });
    const r = JSON.parse(out.trim().split("\n").pop());
    if (r.respuesta) await msg.reply(r.respuesta);
    console.log(`Respondido a ${sent[num].nombre} | intent: ${r.intent} | caliente: ${r.escalar}`);
    if (r.escalar) console.log("  -> NUEVO CLIENTE CALIENTE en bandeja.html");
  } catch (e) {
    console.log("Error al responder:", e.message);
  }
});

client.initialize();
